#include "app_flash_journal.h"
#include "app_log.h"
#include <string.h>

enum {
    PAGE_COUNT = BSP_FLASH_SIZE_BYTES / BSP_FLASH_PAGE_BYTES,
    MARKER_FIRST_PAGE =
        PAGE_COUNT - BSP_FLASH_SECTOR_BYTES / BSP_FLASH_PAGE_BYTES,
    MARKER_CRC_OFFSET = 16,
    FORMAT_VERSION = 2,
    CRC_OFFSET = 16,
    END_BYTES = 12,
    POWER_UP_MS = 6,
    PROBE_RETRY_MS = 10,
    PROBE_BUSY_LIMIT_MS = BSP_FLASH_SECTOR_ERASE_TIMEOUT_MS + 50U,
    PAGE_FLUSH_MS = 100,
    FRAME_OVERHEAD = 12,
};

static const uint8_t page_magic[] = {'D', 'R', 'J', '!'};

static const uint8_t marker_magic[] = {'D', 'R', 'M', '1'};

static struct {
    app_flash_journal_status_t status;
    bool transfer_pending;
    bool close_requested;
    bool fast_scan;
    bool marker_enabled;
    bool marker_unknown;
    bool legacy_tail;
    bool marker_saved;
    uint32_t scan_index;
    uint32_t data_limit;
    uint32_t marker_slot;
    uint32_t marker_end;
    uint32_t marker_ignored;
    uint32_t marker_interrupted;
    uint32_t verify_index;
    enum { SCAN_MARKERS, SCAN_END, SCAN_DATA } scan_step;
    enum { SAVE_NONE, SAVE_ERASE, SAVE_VERIFY, SAVE_PROGRAM } save_step;
    uint32_t powered_ms;
    uint32_t last_probe_ms;
    uint32_t jedec_id;
    uint32_t session_id;
    uint32_t page_ms;
    uint32_t close_ms;
    uint32_t written_frames;
    uint32_t dropped_frames;
    uint16_t used;
    uint16_t frames;
    uint8_t first_record;
    uint8_t continuation_size;
    uint8_t scan_version;
    uint32_t continuation_ms;
    uint8_t continuation[APP_FLASH_JOURNAL_PAYLOAD_BYTES];
    app_flash_journal_end_reason_t end_reason;
    uint8_t page[BSP_FLASH_PAGE_BYTES];
} journal;

static uint16_t get_u16(const uint8_t *bytes) {
    return (uint16_t)((uint16_t)bytes[0] | ((uint16_t)bytes[1] << 8U));
}

static uint32_t get_u32(const uint8_t *bytes) {
    return (uint32_t)get_u16(bytes) | ((uint32_t)get_u16(bytes + 2) << 16U);
}

static void put_u16(uint8_t *bytes, uint16_t value) {
    bytes[0] = (uint8_t)value;
    bytes[1] = (uint8_t)(value >> 8U);
}

static void put_u32(uint8_t *bytes, uint32_t value) {
    for (unsigned i = 0; i < 4U; ++i) {
        bytes[i] = (uint8_t)(value >> (i * 8U));
    }
}

static uint32_t crc_update(uint32_t crc, const uint8_t *bytes, size_t size) {
    for (size_t i = 0; i < size; ++i) {
        crc ^= bytes[i];
        for (unsigned bit = 0; bit < 8U; ++bit) {
            crc = (crc >> 1U) ^ ((crc & 1U) ? 0xEDB88320U : 0U);
        }
    }
    return crc;
}

static uint32_t page_crc(const uint8_t *page, uint16_t size, size_t header) {
    return crc_update(crc_update(UINT32_MAX, page, header - 4U), page + header,
                      size) ^
           UINT32_MAX;
}

static size_t frame_size(const uint8_t *frame, size_t available) {
    if (available < FRAME_OVERHEAD || memcmp(frame, "DRT!", 4) != 0) {
        return 0;
    }
    const size_t size = FRAME_OVERHEAD + (size_t)get_u16(frame + 6);
    return size <= available ? size : 0;
}

static bool valid_data(const uint8_t *data, size_t size) {
    if (size == 0U) {
        return false;
    }
    while (size != 0U) {
        const size_t length = frame_size(data, size);
        if (length == 0U) {
            return false;
        }
        data += length;
        size -= length;
    }
    return true;
}

bool app_flash_journal_decode(const uint8_t *page, uint32_t index,
                              app_flash_journal_page_t *out) {
    if (page == NULL || out == NULL || index >= PAGE_COUNT ||
        memcmp(page, page_magic, sizeof(page_magic)) != 0) {
        return false;
    }

    app_flash_journal_page_t info = {
        .version = page[4],
        .type = (app_flash_journal_page_type_t)page[5],
        .first_record = APP_FLASH_JOURNAL_NO_RECORD,
    };
    size_t header;
    if (info.version == 1U) {
        header = APP_FLASH_JOURNAL_V1_HEADER_BYTES;
        if (get_u32(page + 8) != index)
            return false;
        info.payload_size = get_u16(page + 6);
        info.session_id = get_u32(page + 12);
        info.uptime_ms = get_u32(page + 16);
    } else if (info.version == FORMAT_VERSION) {
        header = APP_FLASH_JOURNAL_HEADER_BYTES;
        if (get_u16(page + 8) != index)
            return false;
        info.payload_size = page[6];
        info.first_record = page[7];
        info.session_id = get_u16(page + 10);
        info.uptime_ms = get_u32(page + 12);
        if (info.first_record != APP_FLASH_JOURNAL_NO_RECORD &&
            (info.type != APP_FLASH_JOURNAL_DATA ||
             info.first_record >= info.payload_size))
            return false;
    } else {
        return false;
    }
    if (info.payload_size > BSP_FLASH_PAGE_BYTES - header ||
        get_u32(page + header - 4U) !=
            page_crc(page, info.payload_size, header)) {
        return false;
    }

    const uint8_t *payload = page + header;
    switch (info.type) {
    case APP_FLASH_JOURNAL_BEGIN:
        if (info.session_id != index || info.payload_size != 0U) {
            return false;
        }
        break;
    case APP_FLASH_JOURNAL_DATA:
        if (info.session_id >= index || info.payload_size == 0U ||
            (info.version == 1U && !valid_data(payload, info.payload_size))) {
            return false;
        }
        break;
    case APP_FLASH_JOURNAL_END:
        if (info.session_id >= index || info.payload_size != END_BYTES) {
            return false;
        }
        info.end_reason = (app_flash_journal_end_reason_t)get_u32(payload);
        if (info.end_reason != APP_FLASH_JOURNAL_STOPPED &&
            info.end_reason != APP_FLASH_JOURNAL_FILLED) {
            return false;
        }
        info.written_frames = get_u32(payload + 4);
        info.dropped_frames = get_u32(payload + 8);
        break;
    default:
        return false;
    }
    *out = info;
    return true;
}

static bool page_is_erased(const uint8_t *page) {
    for (size_t i = 0; i < BSP_FLASH_PAGE_BYTES; ++i) {
        if (page[i] != 0xFFU) {
            return false;
        }
    }
    return true;
}

static void mark_interrupted(void) {
    if (journal.session_id != UINT32_MAX) {
        ++journal.status.interrupted_sessions;
        journal.session_id = UINT32_MAX;
    }
}

static void idle_after_session(void) {
    journal.status.state = journal.data_limit - journal.status.next_page < 4U
                               ? APP_FLASH_JOURNAL_FULL
                               : APP_FLASH_JOURNAL_READY;
    if (journal.status.state == APP_FLASH_JOURNAL_FULL) {
        APP_LOG_WARN(
            "flash", "state=full next_page=%lu free_pages=%lu",
            (unsigned long)journal.status.next_page,
            (unsigned long)(journal.data_limit - journal.status.next_page));
    }
}

static void finish_scan(uint32_t now_ms) {
    (void)now_ms;
    mark_interrupted();
    APP_LOG_INFO("telemetry",
                 "scan_done jedec=0x%06lx elapsed_ms=%lu next_page=%lu "
                 "ignored_pages=%lu interrupted_sessions=%lu",
                 (unsigned long)journal.jedec_id,
                 (unsigned long)(now_ms - journal.powered_ms),
                 (unsigned long)journal.status.next_page,
                 (unsigned long)journal.status.ignored_pages,
                 (unsigned long)journal.status.interrupted_sessions);
    idle_after_session();
}

static void scan_page(uint32_t now_ms) {
    const uint32_t index = journal.scan_index++;
    if (page_is_erased(journal.page)) {
        /* A verified END anchors this scan. The writer advances only after a
         * successful program and faults on a failed write. */
        if (journal.fast_scan) {
            finish_scan(now_ms);
            return;
        }
    } else {
        journal.status.next_page = index + 1U;

        app_flash_journal_page_t info;
        if (!app_flash_journal_decode(journal.page, index, &info)) {
            ++journal.status.ignored_pages;
        } else if (info.type == APP_FLASH_JOURNAL_BEGIN) {
            mark_interrupted();
            journal.session_id = info.session_id;
            journal.scan_version = info.version;
        } else if (info.session_id != journal.session_id ||
                   info.version != journal.scan_version) {
            ++journal.status.ignored_pages;
        } else if (info.type == APP_FLASH_JOURNAL_END) {
            journal.session_id = UINT32_MAX;
        }
    }
    if (journal.scan_index == journal.data_limit) {
        finish_scan(now_ms);
    }
}

static uint32_t marker_crc(const uint8_t *page) {
    return crc_update(UINT32_MAX, page, MARKER_CRC_OFFSET) ^ UINT32_MAX;
}

static void encode_marker(uint8_t *page, uint32_t end, uint32_t ignored,
                          uint32_t interrupted) {
    memset(page, 0xFF, BSP_FLASH_PAGE_BYTES);
    memcpy(page, marker_magic, sizeof(marker_magic));
    put_u32(page + 4, end);
    put_u32(page + 8, ignored);
    put_u32(page + 12, interrupted);
    put_u32(page + MARKER_CRC_OFFSET, marker_crc(page));
}

uint32_t app_flash_journal_encode_empty_marker(uint8_t *page) {
    encode_marker(page, UINT32_MAX, 0U, 0U);
    return MARKER_FIRST_PAGE * BSP_FLASH_PAGE_BYTES;
}

bool app_flash_journal_is_marker(const uint8_t *page, uint32_t index) {
    if (page == NULL || index < MARKER_FIRST_PAGE || index >= PAGE_COUNT ||
        memcmp(page, marker_magic, sizeof(marker_magic)) != 0 ||
        get_u32(page + MARKER_CRC_OFFSET) != marker_crc(page)) {
        return false;
    }
    const uint32_t end = get_u32(page + 4);
    return end < MARKER_FIRST_PAGE ||
           (end == UINT32_MAX && index == MARKER_FIRST_PAGE &&
            get_u32(page + 8) == 0U && get_u32(page + 12) == 0U);
}

static void seal_page(app_flash_journal_page_type_t type, uint32_t now_ms) {
    memcpy(journal.page, page_magic, sizeof(page_magic));
    journal.page[4] = FORMAT_VERSION;
    journal.page[5] = (uint8_t)type;
    journal.page[6] = (uint8_t)journal.used;
    journal.page[7] = type == APP_FLASH_JOURNAL_DATA
                          ? journal.first_record
                          : APP_FLASH_JOURNAL_NO_RECORD;
    put_u16(journal.page + 8, (uint16_t)journal.status.next_page);
    put_u16(journal.page + 10, (uint16_t)journal.session_id);
    put_u32(journal.page + 12, now_ms);
    put_u32(
        journal.page + CRC_OFFSET,
        page_crc(journal.page, journal.used, APP_FLASH_JOURNAL_HEADER_BYTES));
    const size_t used_bytes = APP_FLASH_JOURNAL_HEADER_BYTES + journal.used;
    memset(journal.page + used_bytes, 0xFF, sizeof(journal.page) - used_bytes);
}

#if APP_LOG_ENABLED(APP_LOG_LEVEL_ERROR)
static const char *flash_error_name(bsp_flash_result_t result) {
    switch (result) {
    case BSP_FLASH_WRONG_DEVICE:
        return "wrong_device";
    case BSP_FLASH_DEVICE_BUSY:
        return "device_busy";
    case BSP_FLASH_WRITE_PROTECTED:
        return "write_protected";
    case BSP_FLASH_NOT_ERASED:
        return "not_erased";
    case BSP_FLASH_VERIFY_FAILED:
        return "verify_failed";
    case BSP_FLASH_SPI_ERROR:
        return "spi_error";
    case BSP_FLASH_TIMEOUT:
        return "timeout";
    default:
        return "unexpected_result";
    }
}

static void log_transfer_error(bsp_flash_result_t result) {
    const char *error = flash_error_name(result);
    if (journal.status.state == APP_FLASH_JOURNAL_SCANNING &&
        journal.status.scanned_pages == 0U &&
        journal.jedec_id != BSP_FLASH_JEDEC_ID) {
        APP_LOG_ERROR(
            "flash", "op=probe error=%s code=%u jedec=0x%06lx expected=0x%06lx",
            error, (unsigned)result, (unsigned long)journal.jedec_id,
            (unsigned long)BSP_FLASH_JEDEC_ID);
    } else if (journal.status.state == APP_FLASH_JOURNAL_SCANNING) {
        const uint32_t index = journal.scan_step == SCAN_END
                                   ? journal.marker_end
                                   : journal.scan_index;
        APP_LOG_ERROR("flash", "op=read error=%s code=%u page=%lu addr=0x%06lx",
                      error, (unsigned)result, (unsigned long)index,
                      (unsigned long)(index * BSP_FLASH_PAGE_BYTES));
    } else {
        APP_LOG_ERROR(
            "flash",
            "op=program error=%s code=%u page=%lu addr=0x%06lx session=%lu",
            error, (unsigned)result, (unsigned long)journal.status.next_page,
            (unsigned long)(journal.status.next_page * BSP_FLASH_PAGE_BYTES),
            (unsigned long)journal.session_id);
    }
}
#endif

static bool check_transfer(bsp_flash_result_t result) {
    journal.transfer_pending = result == BSP_FLASH_PENDING;
    if (result != BSP_FLASH_OK && !journal.transfer_pending) {
#if APP_LOG_ENABLED(APP_LOG_LEVEL_ERROR)
        log_transfer_error(result);
#endif
        journal.status.flash_error = result;
        journal.status.state = APP_FLASH_JOURNAL_FAULT;
    }
    return result == BSP_FLASH_OK;
}

static bool read_page(uint32_t index) {
    return check_transfer(
        journal.transfer_pending
            ? bsp_flash_poll()
            : bsp_flash_read_start(index * BSP_FLASH_PAGE_BYTES, journal.page,
                                   sizeof(journal.page)));
}

static void start_data_scan(uint32_t now_ms) {
    journal.marker_enabled = !journal.legacy_tail &&
                             (!journal.marker_unknown || journal.marker_saved);
    if (!journal.marker_enabled) {
        journal.fast_scan = false;
        journal.status.next_page = 0U;
        journal.status.ignored_pages = 0U;
        journal.status.interrupted_sessions = 0U;
    }
    journal.data_limit =
        journal.marker_enabled ? MARKER_FIRST_PAGE : PAGE_COUNT;
    journal.scan_step = SCAN_DATA;
    journal.scan_index = journal.fast_scan && journal.marker_end != UINT32_MAX
                             ? journal.marker_end + 1U
                             : 0U;
    if (journal.scan_index == journal.data_limit) {
        finish_scan(now_ms);
    }
}

static void advance_marker_scan(uint32_t now_ms) {
    if (journal.scan_index == MARKER_FIRST_PAGE) {
        start_data_scan(now_ms);
    } else {
        --journal.scan_index;
    }
}

static void scan_marker(uint32_t now_ms) {
    const uint32_t index = journal.scan_index;
    const uint8_t *page = journal.page;
    if (!page_is_erased(page)) {
        if (journal.marker_slot <= index) {
            journal.marker_slot = index + 1U;
        }
        if (!app_flash_journal_is_marker(page, index)) {
            app_flash_journal_page_t info;
            if (memcmp(page, marker_magic, sizeof(marker_magic)) != 0) {
                journal.marker_unknown = true;
            }
            if (app_flash_journal_decode(page, index, &info)) {
                journal.legacy_tail = true;
            }
        } else if (!journal.fast_scan) {
            journal.marker_saved = true;
            journal.marker_end = get_u32(page + 4);
            journal.marker_ignored = get_u32(page + 8);
            journal.marker_interrupted = get_u32(page + 12);
            if (journal.marker_end != UINT32_MAX) {
                journal.scan_step = SCAN_END;
                return;
            }
            journal.fast_scan = true;
        }
    }
    advance_marker_scan(now_ms);
}

static void process_scan(uint32_t now_ms) {
    if (journal.jedec_id != BSP_FLASH_JEDEC_ID) {
        if (journal.transfer_pending) {
            const bsp_flash_result_t result = bsp_flash_poll();
            /* The MCU can reset while an external sector erase is still busy.
             */
            if (result == BSP_FLASH_DEVICE_BUSY &&
                now_ms - journal.powered_ms < PROBE_BUSY_LIMIT_MS) {
                journal.transfer_pending = false;
                journal.last_probe_ms = now_ms;
            } else {
                (void)check_transfer(result);
            }
        } else if (now_ms - journal.last_probe_ms >= PROBE_RETRY_MS) {
            (void)check_transfer(bsp_flash_probe_start(&journal.jedec_id));
        }
        return;
    }

    const uint32_t index =
        journal.scan_step == SCAN_END ? journal.marker_end : journal.scan_index;
    if (!read_page(index)) {
        return;
    }
    ++journal.status.scanned_pages;
    switch (journal.scan_step) {
    case SCAN_MARKERS:
        scan_marker(now_ms);
        break;
    case SCAN_END: {
        app_flash_journal_page_t info;
        if (app_flash_journal_decode(journal.page, index, &info) &&
            info.type == APP_FLASH_JOURNAL_END) {
            journal.fast_scan = true;
            journal.status.next_page = index + 1U;
            journal.status.ignored_pages = journal.marker_ignored;
            journal.status.interrupted_sessions = journal.marker_interrupted;
        }
        journal.scan_step = SCAN_MARKERS;
        advance_marker_scan(now_ms);
        break;
    }
    case SCAN_DATA:
        scan_page(now_ms);
        break;
    }
}

static void save_marker(void) {
    switch (journal.save_step) {
    case SAVE_ERASE:
        if (check_transfer(
                journal.transfer_pending
                    ? bsp_flash_poll()
                    : bsp_flash_sector_erase_start(MARKER_FIRST_PAGE *
                                                   BSP_FLASH_PAGE_BYTES))) {
            journal.verify_index = MARKER_FIRST_PAGE;
            journal.save_step = SAVE_VERIFY;
        }
        break;
    case SAVE_VERIFY:
        if (read_page(journal.verify_index)) {
            if (!page_is_erased(journal.page)) {
                (void)check_transfer(BSP_FLASH_VERIFY_FAILED);
            } else if (++journal.verify_index == PAGE_COUNT) {
                journal.marker_slot = MARKER_FIRST_PAGE;
                journal.save_step = SAVE_PROGRAM;
            }
        }
        break;
    case SAVE_PROGRAM:
        if (!journal.transfer_pending) {
            encode_marker(journal.page, journal.status.next_page - 1U,
                          journal.status.ignored_pages,
                          journal.status.interrupted_sessions);
        }
        if (check_transfer(journal.transfer_pending
                               ? bsp_flash_poll()
                               : bsp_flash_program_start(
                                     journal.marker_slot * BSP_FLASH_PAGE_BYTES,
                                     journal.page, sizeof(journal.page)))) {
            ++journal.marker_slot;
            journal.save_step = SAVE_NONE;
            idle_after_session();
        }
        break;
    case SAVE_NONE:
        break;
    }
}

static void prepare_end(app_flash_journal_end_reason_t reason,
                        uint32_t now_ms) {
    journal.status.state = APP_FLASH_JOURNAL_CLOSING;
    journal.end_reason = reason;
    journal.close_ms = now_ms;
    APP_LOG_INFO("telemetry", "session_closing id=%lu reason=%s",
                 (unsigned long)journal.session_id,
                 reason == APP_FLASH_JOURNAL_FILLED ? "full" : "stopped");
}

static void process_write(app_flash_journal_page_type_t type, uint32_t now_ms) {
    const uint32_t address = journal.status.next_page * BSP_FLASH_PAGE_BYTES;
    if (!journal.transfer_pending) {
        uint32_t timestamp_ms = journal.page_ms;
        if (type == APP_FLASH_JOURNAL_END) {
            uint8_t *payload = journal.page + APP_FLASH_JOURNAL_HEADER_BYTES;
            put_u32(payload, journal.end_reason);
            put_u32(payload + 4, journal.written_frames);
            put_u32(payload + 8, journal.dropped_frames);
            journal.used = END_BYTES;
            timestamp_ms = journal.close_ms;
        }
        seal_page(type, timestamp_ms);
        (void)check_transfer(bsp_flash_program_start(address, journal.page,
                                                     sizeof(journal.page)));
        return;
    }

    if (!check_transfer(bsp_flash_poll())) {
        return;
    }
    ++journal.status.next_page;
    journal.written_frames += journal.frames;
    journal.used = 0;
    journal.frames = 0;
    journal.first_record = APP_FLASH_JOURNAL_NO_RECORD;

    if (journal.continuation_size != 0U) {
        /* The preceding page is now durable. Finish the accepted record in
         * the new page before allowing additional records to append. */
        memcpy(journal.page + APP_FLASH_JOURNAL_HEADER_BYTES,
               journal.continuation, journal.continuation_size);
        journal.used = journal.continuation_size;
        journal.continuation_size = 0U;
        journal.frames = 1U;
        journal.page_ms = journal.continuation_ms;
        journal.status.state = journal.close_requested
                                   ? APP_FLASH_JOURNAL_WRITING
                                   : APP_FLASH_JOURNAL_OPEN;
        return;
    }

    if (type == APP_FLASH_JOURNAL_BEGIN) {
        APP_LOG_INFO("telemetry", "session_open id=%lu addr=0x%06lx",
                     (unsigned long)journal.session_id, (unsigned long)address);
    }
    if (type == APP_FLASH_JOURNAL_END) {
        APP_LOG_INFO("telemetry",
                     "session_close id=%lu reason=%s written_frames=%lu "
                     "dropped_frames=%lu",
                     (unsigned long)journal.session_id,
                     journal.end_reason == APP_FLASH_JOURNAL_FILLED ? "full"
                                                                    : "stopped",
                     (unsigned long)journal.written_frames,
                     (unsigned long)journal.dropped_frames);
        if (journal.marker_enabled) {
            journal.save_step =
                journal.marker_slot == PAGE_COUNT ? SAVE_ERASE : SAVE_PROGRAM;
        } else {
            idle_after_session();
        }
    } else if (journal.data_limit - journal.status.next_page == 1U) {
        prepare_end(APP_FLASH_JOURNAL_FILLED, now_ms);
    } else if (journal.close_requested) {
        prepare_end(APP_FLASH_JOURNAL_STOPPED, journal.close_ms);
    } else {
        journal.status.state = APP_FLASH_JOURNAL_OPEN;
    }
}

void app_flash_journal_init(uint32_t now_ms) {
    memset(&journal, 0, sizeof(journal));
    journal.powered_ms = now_ms;
    journal.last_probe_ms = now_ms + POWER_UP_MS - PROBE_RETRY_MS;
    journal.scan_index = PAGE_COUNT - 1U;
    journal.marker_slot = MARKER_FIRST_PAGE;
    journal.session_id = UINT32_MAX;
    APP_LOG_INFO("telemetry", "scan_start pages=%lu",
                 (unsigned long)PAGE_COUNT);
}

void app_flash_journal_process(uint32_t now_ms) {
    switch (journal.status.state) {
    case APP_FLASH_JOURNAL_SCANNING:
        process_scan(now_ms);
        break;
    case APP_FLASH_JOURNAL_OPENING:
        process_write(APP_FLASH_JOURNAL_BEGIN, now_ms);
        break;
    case APP_FLASH_JOURNAL_OPEN:
        if (journal.used != 0U &&
            (uint32_t)(now_ms - journal.page_ms) >= PAGE_FLUSH_MS) {
            journal.status.state = APP_FLASH_JOURNAL_WRITING;
        }
        break;
    case APP_FLASH_JOURNAL_WRITING:
        process_write(APP_FLASH_JOURNAL_DATA, now_ms);
        break;
    case APP_FLASH_JOURNAL_CLOSING:
        if (journal.save_step == SAVE_NONE) {
            process_write(APP_FLASH_JOURNAL_END, now_ms);
        } else {
            save_marker();
        }
        break;
    default:
        break;
    }
}

bool app_flash_journal_abort_scan(void) {
    if (journal.transfer_pending) {
        journal.transfer_pending = bsp_flash_poll() == BSP_FLASH_PENDING;
    }
    return !journal.transfer_pending;
}

app_flash_journal_status_t app_flash_journal_status(void) {
    return journal.status;
}

uint8_t app_flash_journal_used_percent(void) {
    switch (journal.status.state) {
    case APP_FLASH_JOURNAL_SCANNING:
    case APP_FLASH_JOURNAL_FAULT:
        return 0U;
    case APP_FLASH_JOURNAL_FULL:
        return 100U;
    default:
        return (uint8_t)(100U * journal.status.next_page / journal.data_limit);
    }
}

bool app_flash_journal_begin(uint32_t now_ms) {
    if (journal.status.state != APP_FLASH_JOURNAL_READY) {
        return false;
    }
    journal.session_id = journal.status.next_page;
    journal.page_ms = now_ms;
    journal.written_frames = 0;
    journal.dropped_frames = 0;
    journal.close_requested = false;
    journal.first_record = APP_FLASH_JOURNAL_NO_RECORD;
    journal.continuation_size = 0U;
    journal.status.state = APP_FLASH_JOURNAL_OPENING;
    return true;
}

bool app_flash_journal_append(const void *record, size_t size,
                              uint32_t now_ms) {
    const uint8_t *bytes = record;
    if (journal.status.state != APP_FLASH_JOURNAL_OPEN || bytes == NULL ||
        size < 2U || size > APP_FLASH_JOURNAL_PAYLOAD_BYTES ||
        size != 2U + bytes[1]) {
        return false;
    }
    const size_t room = APP_FLASH_JOURNAL_PAYLOAD_BYTES - journal.used;
    if (size > room && journal.data_limit - journal.status.next_page == 2U) {
        /* There is only this DATA page and the reserved END left. */
        journal.status.state = APP_FLASH_JOURNAL_WRITING;
        return false;
    }
    if (journal.used == 0U)
        journal.page_ms = now_ms;
    if (journal.first_record == APP_FLASH_JOURNAL_NO_RECORD)
        journal.first_record = (uint8_t)journal.used;
    const size_t copied = size < room ? size : room;
    memcpy(journal.page + APP_FLASH_JOURNAL_HEADER_BYTES + journal.used, bytes,
           copied);
    journal.used += (uint16_t)copied;
    if (copied < size) {
        journal.continuation_size = (uint8_t)(size - copied);
        journal.continuation_ms = now_ms;
        memcpy(journal.continuation, bytes + copied, size - copied);
    } else {
        ++journal.frames;
    }
    if (journal.used == APP_FLASH_JOURNAL_PAYLOAD_BYTES)
        journal.status.state = APP_FLASH_JOURNAL_WRITING;
    return true;
}

static bool accepting(void) {
    return !journal.close_requested &&
           (journal.status.state == APP_FLASH_JOURNAL_OPENING ||
            journal.status.state == APP_FLASH_JOURNAL_OPEN ||
            journal.status.state == APP_FLASH_JOURNAL_WRITING);
}

void app_flash_journal_note_drops(uint32_t count) {
    if (accepting() || (journal.status.state == APP_FLASH_JOURNAL_CLOSING &&
                        journal.end_reason == APP_FLASH_JOURNAL_FILLED &&
                        !journal.transfer_pending)) {
        const uint32_t room = UINT32_MAX - journal.dropped_frames;
        journal.dropped_frames += count < room ? count : room;
    }
}

bool app_flash_journal_close(uint32_t now_ms) {
    if (!accepting()) {
        return false;
    }
    journal.close_requested = true;
    journal.close_ms = now_ms;
    if (journal.status.state == APP_FLASH_JOURNAL_OPEN) {
        if (journal.used == 0U) {
            prepare_end(APP_FLASH_JOURNAL_STOPPED, now_ms);
        } else {
            journal.status.state = APP_FLASH_JOURNAL_WRITING;
        }
    }
    return true;
}
