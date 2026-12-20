#include "app_crc32.h"
#include "app_flash_journal.h"
#include "app_log.h"
#include "app_telemetry.h"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

enum { PAGE_COUNT = BSP_FLASH_SIZE_BYTES / BSP_FLASH_PAGE_BYTES };

static uint8_t storage[PAGE_COUNT][BSP_FLASH_PAGE_BYTES];
static uint8_t pending_page[BSP_FLASH_PAGE_BYTES];
static enum { IDLE, PROBING, READING, PROGRAMMING, ERASING } operation;
static uint32_t *probe_out;
static uint32_t jedec_id;
static void *read_out;
static uint32_t index_pending;
static uint32_t now_ms;
static uint32_t programs;
static bsp_flash_result_t next_error;
static const uint8_t imu_frame[44] = {4, 42};
static const uint8_t large_frame[236] = {9, 234};

bsp_flash_result_t bsp_flash_probe_start(uint32_t *id) {
    assert(operation == IDLE);
    operation = PROBING;
    probe_out = id;
    return BSP_FLASH_PENDING;
}

static void check_address(uint32_t address, size_t size) {
    assert(operation == IDLE);
    assert(address < BSP_FLASH_SIZE_BYTES);
    assert(address % BSP_FLASH_PAGE_BYTES == 0);
    assert(size == BSP_FLASH_PAGE_BYTES);
    index_pending = address / BSP_FLASH_PAGE_BYTES;
}

bsp_flash_result_t bsp_flash_read_start(uint32_t address, void *out,
                                        size_t size) {
    check_address(address, size);
    operation = READING;
    read_out = out;
    return BSP_FLASH_PENDING;
}

bsp_flash_result_t bsp_flash_program_start(uint32_t address, const void *data,
                                           size_t size) {
    check_address(address, size);
    for (size_t i = 0; i < size; ++i) {
        assert(storage[index_pending][i] == 0xFFU);
    }
    operation = PROGRAMMING;
    memcpy(pending_page, data, size);
    return BSP_FLASH_PENDING;
}

bsp_flash_result_t bsp_flash_sector_erase_start(uint32_t address) {
    assert(operation == IDLE);
    assert(address == BSP_FLASH_SIZE_BYTES - BSP_FLASH_SECTOR_BYTES);
    operation = ERASING;
    return BSP_FLASH_PENDING;
}

bsp_flash_result_t bsp_flash_poll(void) {
    if (next_error != BSP_FLASH_OK) {
        const bsp_flash_result_t error = next_error;
        next_error = BSP_FLASH_OK;
        operation = IDLE;
        return error;
    }
    switch (operation) {
    case PROBING:
        *probe_out = jedec_id;
        if (jedec_id != BSP_FLASH_JEDEC_ID) {
            operation = IDLE;
            return BSP_FLASH_WRONG_DEVICE;
        }
        break;
    case READING:
        memcpy(read_out, storage[index_pending], BSP_FLASH_PAGE_BYTES);
        break;
    case ERASING:
        memset(
            storage[PAGE_COUNT - BSP_FLASH_SECTOR_BYTES / BSP_FLASH_PAGE_BYTES],
            0xFF, BSP_FLASH_SECTOR_BYTES);
        break;
    case PROGRAMMING:
        memcpy(storage[index_pending], pending_page, BSP_FLASH_PAGE_BYTES);
        ++programs;
        break;
    default:
        assert(false);
    }
    operation = IDLE;
    return BSP_FLASH_OK;
}

static app_flash_journal_state_t state(void) {
    return app_flash_journal_status().state;
}

static void process(void) {
    app_flash_journal_process(now_ms);
}

static void until(app_flash_journal_state_t target) {
    uint32_t budget = 2 * PAGE_COUNT + 100;
    while (state() != target) {
        assert(budget-- != 0U);
        process();
    }
}

static void reboot(void) {
    operation = IDLE;
    app_flash_journal_init(now_ms);
    process();
    assert(operation == IDLE);
    now_ms += 6;
}

static void clean_chip(void) {
    memset(storage, 0xFF, sizeof(storage));
    programs = 0;
    jedec_id = BSP_FLASH_JEDEC_ID;
    next_error = BSP_FLASH_OK;
    now_ms = 0;
}

static app_flash_journal_page_t decode(uint32_t index,
                                       app_flash_journal_page_type_t type) {
    app_flash_journal_page_t page;
    assert(app_flash_journal_decode(storage[index], index, &page));
    assert(page.type == type);
    return page;
}

static void test_append_and_flush(void) {
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().scanned_pages == PAGE_COUNT);
    assert(app_flash_journal_begin(100));
    assert(!app_flash_journal_append(imu_frame, sizeof(imu_frame), 100));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(decode(0, APP_FLASH_JOURNAL_BEGIN).uptime_ms == 100);
    assert(storage[0][4] == 2U && storage[0][7] == 0xFFU);

    for (unsigned i = 0; i < 6; ++i) {
        assert(app_flash_journal_append(imu_frame, sizeof(imu_frame), 110 + i));
    }
    assert(state() == APP_FLASH_JOURNAL_WRITING);
    until(APP_FLASH_JOURNAL_OPEN);
    const app_flash_journal_page_t data = decode(1, APP_FLASH_JOURNAL_DATA);
    assert(data.payload_size == 236 && data.uptime_ms == 110 &&
           data.first_record == 0 && data.version == 2);
    for (unsigned i = 0; i < 5; ++i) {
        const size_t offset =
            APP_FLASH_JOURNAL_HEADER_BYTES + i * sizeof(imu_frame);
        assert(memcmp(storage[1] + offset, imu_frame, sizeof(imu_frame)) == 0);
    }
    assert(memcmp(storage[1] + 240, imu_frame, 16) == 0);
    assert(!app_flash_journal_append(imu_frame, sizeof(imu_frame) - 1, 115));

    /* Flush the continuation; the next record starts at offset 28. */
    now_ms = 215;
    process();
    until(APP_FLASH_JOURNAL_OPEN);
    assert(decode(2, APP_FLASH_JOURNAL_DATA).first_record == 0xFFU);
    assert(decode(2, APP_FLASH_JOURNAL_DATA).payload_size == 28U);
    assert(memcmp(storage[2] + 20, imu_frame + 16, 28) == 0);

    now_ms = UINT32_MAX - 40;
    assert(app_flash_journal_append(imu_frame, sizeof(imu_frame), now_ms));
    now_ms += 99;
    process();
    assert(state() == APP_FLASH_JOURNAL_OPEN);
    ++now_ms;
    process();
    assert(state() == APP_FLASH_JOURNAL_WRITING);
    app_flash_journal_note_drops(1U);
    assert(app_flash_journal_close(now_ms));
    assert(!app_flash_journal_close(now_ms));
    until(APP_FLASH_JOURNAL_READY);
    const app_flash_journal_page_t end = decode(4, APP_FLASH_JOURNAL_END);
    assert(end.uptime_ms == now_ms && end.written_frames == 7);
    assert(end.dropped_frames == 1 &&
           end.end_reason == APP_FLASH_JOURNAL_STOPPED);

    reboot();
    until(APP_FLASH_JOURNAL_READY);
    const app_flash_journal_status_t status = app_flash_journal_status();
    assert(status.next_page == 5 && status.interrupted_sessions == 0);
}

static void test_split_header_and_close(void) {
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    const uint8_t first[235] = {9, 233};
    const uint8_t battery[] = {13, 6, 100, 0, 0, 0, 0xb8, 0x30};
    assert(app_flash_journal_begin(100));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(first, sizeof(first), 110));
    assert(app_flash_journal_append(battery, sizeof(battery), 120));
    assert(state() == APP_FLASH_JOURNAL_WRITING);
    /* Close while the first page containing the split record is pending. */
    assert(app_flash_journal_close(130));
    until(APP_FLASH_JOURNAL_READY);
    assert(decode(3, APP_FLASH_JOURNAL_END).written_frames == 2);
    FILE *fixture = fopen(JOURNAL_V2_FIXTURE, "r");
    assert(fixture);
    unsigned byte;
    for (unsigned page = 0; page < 4U; ++page) {
        for (unsigned offset = 0; offset < BSP_FLASH_PAGE_BYTES; ++offset) {
            assert(fscanf(fixture, "%2x", &byte) == 1);
            assert(byte == storage[page][offset]);
        }
    }
    assert(fscanf(fixture, "%x", &byte) == EOF);
    fclose(fixture);
}

static void test_reset_between_record_pages(void) {
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    const uint8_t first[235] = {9, 233};
    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(first, sizeof(first), now_ms));
    assert(app_flash_journal_append(imu_frame, sizeof(imu_frame), now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(decode(1, APP_FLASH_JOURNAL_DATA).payload_size == 236U);
    /* Only the first DATA page is durable; the continuation is in RAM. */
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 2U);
    assert(app_flash_journal_status().interrupted_sessions == 1U);
    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(decode(2, APP_FLASH_JOURNAL_BEGIN).session_id == 2U);
    assert(app_flash_journal_append(imu_frame, sizeof(imu_frame), now_ms));
    assert(app_flash_journal_close(now_ms));
    until(APP_FLASH_JOURNAL_READY);
    assert(decode(3, APP_FLASH_JOURNAL_DATA).first_record == 0U);
    assert(decode(4, APP_FLASH_JOURNAL_END).written_frames == 1U);
}

static void cut_power(size_t programmed_bytes) {
    assert(operation == PROGRAMMING);
    memcpy(storage[index_pending], pending_page, programmed_bytes);
    reboot();
    until(APP_FLASH_JOURNAL_READY);
}

static void test_recovery(void) {
    clean_chip();
    /* An unrelated chip may have a hole and a torn page with only payload bits.
     */
    storage[0][0] = 0;
    storage[3][120] = 0;
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 4);
    assert(app_flash_journal_status().ignored_pages == 2);

    assert(app_flash_journal_begin(now_ms));
    process();
    cut_power(8); /* BEGIN CRC never landed. */
    assert(app_flash_journal_status().next_page == 5);
    assert(app_flash_journal_status().ignored_pages == 3);
    assert(app_flash_journal_status().interrupted_sessions == 0);

    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(large_frame, sizeof(large_frame), now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(large_frame, sizeof(large_frame), now_ms));
    process();
    cut_power(80); /* A valid earlier DATA page remains readable. */
    assert(decode(6, APP_FLASH_JOURNAL_DATA).session_id == 5);
    assert(app_flash_journal_status().next_page == 8);
    assert(app_flash_journal_status().ignored_pages == 4);
    assert(app_flash_journal_status().interrupted_sessions == 1);

    assert(app_flash_journal_begin(now_ms));
    assert(app_flash_journal_close(now_ms));
    until(APP_FLASH_JOURNAL_CLOSING);
    process();
    cut_power(APP_FLASH_JOURNAL_HEADER_BYTES + 1);
    assert(app_flash_journal_status().next_page == 10);
    assert(app_flash_journal_status().ignored_pages == 5);
    assert(app_flash_journal_status().interrupted_sessions == 2);
    assert(storage[0][0] == 0 && storage[3][120] == 0);

    storage[5][16] ^= 1U; /* BEGIN damaged, its DATA must count as orphaned. */
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().ignored_pages == 7);
    assert(app_flash_journal_status().interrupted_sessions == 1);
}

static void close_empty_session(void) {
    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_close(now_ms));
    until(APP_FLASH_JOURNAL_READY);
}

static void test_empty_checkpoint(void) {
    const uint32_t slots = BSP_FLASH_SECTOR_BYTES / BSP_FLASH_PAGE_BYTES;
    const uint32_t index = PAGE_COUNT - slots;
    clean_chip();
    assert(app_flash_journal_encode_empty_marker(storage[index]) ==
           index * BSP_FLASH_PAGE_BYTES);
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 0U);
    assert(app_flash_journal_status().scanned_pages == slots + 1U);

    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 1U);
    assert(app_flash_journal_status().interrupted_sessions == 1U);
    assert(app_flash_journal_status().scanned_pages == slots + 2U);

    storage[index][16] ^= 1U;
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 1U);
    assert(app_flash_journal_status().scanned_pages == PAGE_COUNT);
}

static void test_checkpoint_recovery(void) {
    const uint32_t marker =
        PAGE_COUNT - BSP_FLASH_SECTOR_BYTES / BSP_FLASH_PAGE_BYTES;
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    close_empty_session();
    close_empty_session();
    assert(app_flash_journal_is_marker(storage[marker + 1U], marker + 1U));

    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 4U);
    assert(app_flash_journal_status().scanned_pages == 18U);

    /* Fall back to the older marker and recover a torn page after the tail. */
    storage[marker + 1U][16] ^= 1U;
    storage[4][0] = 0;
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 5U);
    assert(app_flash_journal_status().ignored_pages == 1U);
    assert(app_flash_journal_status().scanned_pages < 24U);

    /* A marker with a valid CRC is unusable if its END no longer validates. */
    storage[marker + 1U][0] ^= 1U; /* A marker can also lose its magic. */
    storage[1][20] ^= 1U;
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 5U);
    assert(app_flash_journal_status().scanned_pages >= PAGE_COUNT);
}

static void test_busy_after_reset(void) {
    clean_chip();
    reboot();
    process();
    next_error = BSP_FLASH_DEVICE_BUSY;
    process();
    assert(state() == APP_FLASH_JOURNAL_SCANNING && operation == IDLE);
    now_ms += 9U;
    process();
    assert(operation == IDLE);
    ++now_ms;
    until(APP_FLASH_JOURNAL_READY);
}

static void test_checkpoint_rotation(void) {
    const uint32_t slots = BSP_FLASH_SECTOR_BYTES / BSP_FLASH_PAGE_BYTES;
    const uint32_t marker = PAGE_COUNT - slots;
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    for (uint32_t i = 0; i <= slots; ++i) {
        close_empty_session();
    }
    assert(app_flash_journal_is_marker(storage[marker], marker));
    assert(storage[marker + 1U][0] == 0xFFU);
    assert(decode(1, APP_FLASH_JOURNAL_END).session_id == 0U);
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_status().next_page == 2U * (slots + 1U));
    assert(app_flash_journal_status().scanned_pages == slots + 2U);
}

static void seed_legacy_tail(void) {
    const uint32_t index = PAGE_COUNT - 5U;
    uint8_t *page = storage[index];
    memset(page, 0, APP_FLASH_JOURNAL_V1_HEADER_BYTES);
    memcpy(page, "DRJ!", 4);
    page[4] = 1U;
    page[5] = APP_FLASH_JOURNAL_BEGIN;
    page[8] = page[12] = (uint8_t)index;
    page[9] = page[13] = (uint8_t)(index >> 8U);
    const uint32_t crc = app_crc32(page, 20U);
    for (unsigned i = 0; i < 4U; ++i)
        page[20U + i] = (uint8_t)(crc >> (8U * i));
}

static void test_full(void) {
    clean_chip();
    seed_legacy_tail();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_used_percent() == 99U);
    assert(app_flash_journal_begin(now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(large_frame, sizeof(large_frame), now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(app_flash_journal_append(large_frame, sizeof(large_frame), now_ms));
    until(APP_FLASH_JOURNAL_FULL);
    assert(app_flash_journal_used_percent() == 100U);
    assert(programs == 4 && !app_flash_journal_begin(now_ms));
    const app_flash_journal_page_t end =
        decode(PAGE_COUNT - 1, APP_FLASH_JOURNAL_END);
    assert(end.end_reason == APP_FLASH_JOURNAL_FILLED &&
           end.written_frames == 2);
    reboot();
    until(APP_FLASH_JOURNAL_FULL);
    assert(app_flash_journal_used_percent() == 100U);
    assert(app_flash_journal_status().next_page == PAGE_COUNT);
    assert(app_flash_journal_status().interrupted_sessions == 1);
}

static void test_fault(void) {
    clean_chip();
    reboot();
    until(APP_FLASH_JOURNAL_READY);
    assert(app_flash_journal_begin(now_ms));
    process();
    next_error = BSP_FLASH_VERIFY_FAILED;
    process();
    const app_flash_journal_status_t status = app_flash_journal_status();
    assert(status.state == APP_FLASH_JOURNAL_FAULT && status.next_page == 0);
    assert(status.flash_error == BSP_FLASH_VERIFY_FAILED);
    assert(!app_flash_journal_begin(now_ms));
    process();
    assert(programs == 0);
}

#if DRONE_RTT
static bool rtt_full;
static uint8_t rtt_frame[228];
static unsigned rtt_writes;

bsp_rtt_result_t bsp_rtt_prepare_write(bsp_rtt_channel_t channel, size_t size) {
    assert(channel == BSP_RTT_DATA && size <= sizeof(rtt_frame));
    return rtt_full ? BSP_RTT_FULL : BSP_RTT_OK;
}

bsp_rtt_result_t bsp_rtt_write(bsp_rtt_channel_t channel, const void *data,
                               size_t size) {
    assert(channel == BSP_RTT_DATA && size <= sizeof(rtt_frame));
    assert(!rtt_full);
    memcpy(rtt_frame, data, size);
    ++rtt_writes;
    return BSP_RTT_OK;
}

uint32_t bsp_rtt_get_dropped_full(bsp_rtt_channel_t channel) {
    (void)channel;
    return 0;
}

size_t bsp_rtt_read_control(void *data, size_t size) {
    (void)data;
    (void)size;
    return 0;
}
#endif

uint32_t bsp_time_now_us(void) {
    return now_ms * 1000U;
}

static app_config_t flight_config(void) {
    return (app_config_t){.mode = APP_CONFIG_FLIGHT, .mahony_hz = 200U};
}

static void recorder_until(app_flash_journal_state_t target) {
    uint32_t budget = 2 * PAGE_COUNT + 200;
    while (state() != target) {
        assert(budget-- != 0U);
        app_flash_recorder_process(now_ms, flight_config);
    }
}

static void recorder_start(void) {
    app_telemetry_init();
    app_flash_recorder_init(now_ms);
    app_flash_recorder_update(true, true, now_ms);
    now_ms += 6;
    recorder_until(APP_FLASH_JOURNAL_OPEN);
}

static void queue_samples(uint32_t first, uint32_t count) {
    for (uint32_t sequence = first; sequence < first + count; ++sequence) {
        const app_imu_sample_t sample = {
            .t_read_us = sequence * 1250U,
            .sensor_time_ticks = sequence * 32U,
            .accel_raw = {(int16_t)sequence},
        };
        app_telemetry_queue_imu(&sample, sequence);
    }
}

/* Reconstruct the byte stream independently of the recorder. */
static uint8_t stream[4096];
static uint32_t read_stream(uint32_t begin, size_t expected) {
    size_t used = 0;
    uint32_t index = begin + 1U;
    while (storage[index][5] == APP_FLASH_JOURNAL_DATA) {
        const app_flash_journal_page_t page =
            decode(index, APP_FLASH_JOURNAL_DATA);
        assert(page.version == 2U &&
               used + page.payload_size <= sizeof(stream));
        memcpy(stream + used, storage[index] + APP_FLASH_JOURNAL_HEADER_BYTES,
               page.payload_size);
        used += page.payload_size;
        ++index;
    }
    assert(used == expected);
    (void)decode(index, APP_FLASH_JOURNAL_END);
    return index;
}

static void test_recorder_bounded_page_fill(void) {
    clean_chip();
    recorder_start();
    uint8_t battery[18] = {'D', 'R', 'T', '!', 1U, 13U, 6U, 0U};
    for (unsigned i = 0; i < 40U; ++i) {
        battery[8] = (uint8_t)i;
        assert(app_flash_recorder_prepare(sizeof(battery)));
        app_flash_recorder_enqueue(battery, sizeof(battery));
    }

    /* CONFIG (222 bytes) and two battery records fill the first page. */
    app_flash_recorder_process(now_ms, flight_config);
    assert(state() == APP_FLASH_JOURNAL_WRITING && operation == PROGRAMMING);
    app_flash_recorder_process(now_ms, flight_config);
    assert(state() == APP_FLASH_JOURNAL_OPEN && operation == IDLE);

    /* Two continuation bytes are in the second page. Nine passes copy
     * three records each, and pass ten fills the page. */
    for (unsigned i = 0; i < 9U; ++i) {
        app_flash_recorder_process(now_ms, flight_config);
        assert(state() == APP_FLASH_JOURNAL_OPEN && operation == IDLE);
    }
    app_flash_recorder_process(now_ms, flight_config);
    assert(state() == APP_FLASH_JOURNAL_WRITING && operation == PROGRAMMING);

    app_flash_recorder_update(true, false, now_ms);
    recorder_until(APP_FLASH_JOURNAL_READY);
    const uint32_t end = read_stream(0, 222 + 40 * 8);
    assert(decode(1, APP_FLASH_JOURNAL_DATA).payload_size == 236U);
    assert(decode(2, APP_FLASH_JOURNAL_DATA).payload_size == 236U);
    assert(decode(end, APP_FLASH_JOURNAL_END).written_frames == 41U);
    assert(decode(end, APP_FLASH_JOURNAL_END).dropped_frames == 0U);
    for (unsigned i = 0; i < 40U; ++i) {
        const uint8_t *record = stream + 222 + i * 8;
        assert(record[0] == 13U && record[1] == 6U && record[2] == i);
    }
}

static void test_recorder_fifo_and_sinks(void) {
    clean_chip();
    recorder_start();
#if DRONE_RTT
    rtt_full = false;
#endif
    queue_samples(1, 8);
#if DRONE_RTT
    assert(rtt_writes == 1U);
    uint8_t first_frame[141];
    memcpy(first_frame, rtt_frame, sizeof(first_frame));
    rtt_full = true;
#endif

    app_flash_recorder_update(false, false, 90U);
    queue_samples(9, 96); /* 12 more batches, one over the FIFO budget. */
#if DRONE_RTT
    rtt_full = false;
#endif
    queue_samples(105, 8); /* Flash FIFO full, RTT still receives the batch. */
#if DRONE_RTT
    assert(rtt_writes == 2U && rtt_frame[8] == 105U);
#endif
    app_flash_recorder_update(true, false, 141U);
    now_ms = 142U;
    app_flash_recorder_update(true, true, now_ms);
    assert(!app_flash_recorder_prepare(141U));
    recorder_until(APP_FLASH_JOURNAL_READY);

    const uint32_t end_index = read_stream(0, 222 + 13 * 131);
    assert(stream[0] == 10U && stream[2] == 0U &&
           stream[7] == APP_CONFIG_FLIGHT);
    for (unsigned i = 0; i < 13; ++i) {
        const uint8_t *batch = stream + 222 + i * 131;
        assert(batch[0] == 9U && batch[2] == 1U + i * 8U && batch[13] == 8U);
    }
#if DRONE_RTT
    assert(memcmp(stream + 224, first_frame + 8, 129) == 0);
#endif
    const app_flash_journal_page_t end =
        decode(end_index, APP_FLASH_JOURNAL_END);
    assert(end.written_frames == 14 && end.dropped_frames == 1);
    assert(end.uptime_ms == 141 && end.end_reason == APP_FLASH_JOURNAL_STOPPED);

    /* A partial RTT-only batch predates the next session. */
    queue_samples(113, 2);
    recorder_until(APP_FLASH_JOURNAL_OPEN);
    const uint32_t next = end_index + 1;
    assert(decode(next, APP_FLASH_JOURNAL_BEGIN).session_id == next);
    queue_samples(115, 3);
    app_telemetry_flush_recording_imu();
    now_ms = 150U;
    app_flash_recorder_update(true, false, now_ms);
    queue_samples(118, 1);
    recorder_until(APP_FLASH_JOURNAL_READY);
    const uint32_t last_end = read_stream(next, 222 + 56);
    assert(stream[0] == 10U);
    const uint8_t *last = stream + 222;
    assert(last[0] == 9U && last[2] == 115U && last[13] == 3U);
    assert(decode(last_end, APP_FLASH_JOURNAL_END).written_frames == 2);
}

static void test_rate_batch(void) {
    clean_chip();
    recorder_start();
    app_rate_t rate = {
        .configured = true,
        .valid = true,
        .controller.integral = {0.1f, -0.1f, 0},
        .setpoint_radps = {0.25f, -0.5f, 1.0f},
        .gyro_frd_radps = {0.1f, -0.2f, 0.3f},
        .output = {0.01f, -0.02f, 0.07f},
        .mixer.motor = {8192, 16384, 24576, 32768},
        .previous_us = UINT32_MAX - 999U,
        .dt_us = 2500U,
    };
    (void)app_telemetry_write_rate(&rate);
#if DRONE_RTT
    assert(rtt_frame[5] == 11U);
    const unsigned writes = rtt_writes;
    uint8_t live[228];
#endif
    for (unsigned i = 0; i < 5U; ++i) {
        app_telemetry_queue_rate(&rate);
        rate.dt_us++;
        rate.previous_us += rate.dt_us;
    }
#if DRONE_RTT
    assert(rtt_writes == writes + 1U);
    memcpy(live, rtt_frame, sizeof(live));
    rtt_full = true; /* The next partial batch must still reach flash. */
#endif
    rate.previous_us++; /* Force a new timestamp anchor. */
    app_telemetry_queue_rate(&rate);
    rate.previous_us += rate.dt_us;
    app_telemetry_queue_rate(&rate);
    app_flash_recorder_update(true, false, now_ms);
    recorder_until(APP_FLASH_JOURNAL_READY);
#if DRONE_RTT
    assert(rtt_writes == writes + 1U);
    rtt_full = false;
#endif
    const uint32_t end = read_stream(0, 222 + 218 + 62 + 114);
    const uint8_t *frame = stream + 222;
    assert(frame[0] == 14U && frame[1] == 216U);
#if DRONE_RTT
    assert(memcmp(live + 8, frame + 2, 216) == 0);
#endif
    FILE *fixture = fopen(RATE_BATCH_FIXTURE, "r");
    assert(fixture);
    unsigned byte;
    for (unsigned i = 0; i < 228; ++i) {
        assert(fscanf(fixture, "%2x", &byte) == 1);
        if (i >= 8 && i < 224)
            assert(byte == frame[i - 6]);
    }
    assert(fscanf(fixture, "%x", &byte) == EOF);
    fclose(fixture);
    const uint8_t *tail = frame + 218;
    assert(tail[0] == 14 && tail[1] == 60 && tail[2] == 4);
    tail += 62;
    assert(tail[0] == 14 && tail[1] == 112 && tail[2] == 5);
    assert(decode(end, APP_FLASH_JOURNAL_END).written_frames == 4);
}

static void test_attitude_sinks(void) {
    clean_chip();
    recorder_start();
    app_attitude_control_sample_t sample = {.body_to_ned = {1.0f},
                                            .valid = true,
                                            .tilt_error = {0.125f, -0.0625f},
                                            .rate_radps = {0.5f, -0.25f}};
    (void)app_telemetry_write_attitude_control(&sample);
#if DRONE_RTT
    assert(rtt_frame[5] == 12 && rtt_frame[6] == 50);
    uint8_t live[62];
    memcpy(live, rtt_frame, sizeof(live));
    rtt_full = true;
#endif
    queue_samples(1, 8);
    const app_receiver_sample_t rc = {0};
    (void)app_telemetry_write_receiver(&rc, now_ms);
    sample.t_control_us = 32768U;
    (void)app_telemetry_write_attitude_control(&sample);
#if DRONE_RTT
    rtt_full = false;
#endif
    (void)app_telemetry_write_attitude(sample.body_to_ned, 0U);
#if DRONE_RTT
    assert(rtt_frame[5] == 6U);
#endif
    app_flash_recorder_update(true, false, now_ms);
    recorder_until(APP_FLASH_JOURNAL_READY);
    const uint32_t end = read_stream(0, 222 + 44 + 131 + 23 + 58);
    const uint8_t *frame = stream + 222;
    assert(frame[0] == 15U && frame[1] == 42U);
    assert(frame[44] == 9U && frame[44 + 131] == 8U);
    assert(frame[44 + 131 + 23] == 7U);
#if DRONE_RTT
    assert(memcmp(frame + 2, live + 8, 42) == 0);
    assert(memcmp(live + 50, sample.rate_radps, 8) == 0);
#endif
    assert(decode(end, APP_FLASH_JOURNAL_END).written_frames == 5U);
}

static void test_battery_flash_cadence(void) {
    clean_chip();
    recorder_start();
#if DRONE_RTT
    rtt_full = true;
#endif
    const uint32_t start_ms = now_ms;
    for (unsigned i = 0; i <= 40U; ++i) {
        const app_battery_sample_t sample = {.sample_ms = start_ms + i * 10U,
                                             .average_mv = 12472U};
        (void)app_telemetry_write_battery(&sample);
    }

    now_ms = start_ms + 410U;
    app_flash_recorder_update(true, false, now_ms);
    recorder_until(APP_FLASH_JOURNAL_READY);
    const uint32_t end = read_stream(0, 222 + 3U * 8U);
    assert(stream[0] == 10U);
    const uint8_t *frames = stream + 222;
    for (unsigned i = 0; i < 3U; ++i) {
        const uint8_t *frame = frames + i * 8U;
        assert(frame[0] == 13U && frame[1] == 6U);
        assert(frame[2] == (uint8_t)(start_ms + i * 200U));
        assert(frame[6] == (uint8_t)12472U && frame[7] == (12472U >> 8U));
    }
    assert(decode(end, APP_FLASH_JOURNAL_END).written_frames == 4U);
#if DRONE_RTT
    rtt_full = false;
#endif
}

static void test_recorder_full(void) {
    clean_chip();
    seed_legacy_tail();
    recorder_start();
    queue_samples(1, 18); /* Two batches plus one partial. */
    const app_rate_t rate = {.configured = true, .valid = true, .dt_us = 2500U};
    app_telemetry_queue_rate(&rate); /* One pending Rate batch. */
    recorder_until(APP_FLASH_JOURNAL_FULL);
    assert(read_stream(PAGE_COUNT - 4, 222 + 131) == PAGE_COUNT - 1);
    assert(stream[0] == 10U && stream[224] == 1U);
    const app_flash_journal_page_t end =
        decode(PAGE_COUNT - 1, APP_FLASH_JOURNAL_END);
    assert(end.written_frames == 2 && end.dropped_frames == 3);
    assert(end.end_reason == APP_FLASH_JOURNAL_FILLED);
}

#if APP_LOG_ENABLED(APP_LOG_LEVEL_INFO)
static char last_flash_log[192];
static unsigned flash_log_level;
static unsigned flash_log_count;

bsp_rtt_result_t app_log_write(unsigned level, const char *tag,
                               const char *format, ...) {
    assert(strcmp(tag, "flash") == 0 || strcmp(tag, "telemetry") == 0);
    va_list args;
    va_start(args, format);
    const int length =
        vsnprintf(last_flash_log, sizeof(last_flash_log), format, args);
    va_end(args);
    assert(length > 0 && (size_t)length < sizeof(last_flash_log));
    flash_log_level = level;
    ++flash_log_count;
    return BSP_RTT_OK;
}

static void test_record_request_logs(void) {
    clean_chip();
    flash_log_count = 0;
    app_flash_recorder_init(now_ms);
    assert(flash_log_count == 1U);
    app_flash_recorder_update(true, true, 1U);
    assert(flash_log_count == 2U);
    assert(strcmp(last_flash_log,
                  "record_request enabled=1 state=scanning scanned_pages=0") ==
           0);

    app_flash_recorder_update(true, true, 2U);
    app_flash_recorder_update(false, false, 3U);
    assert(flash_log_count == 2U);

    app_flash_recorder_update(true, false, 4U);
    assert(flash_log_count == 3U);
    assert(strcmp(last_flash_log,
                  "record_request enabled=0 state=scanning scanned_pages=0") ==
           0);
}

static void test_flash_logs(void) {
    clean_chip();
    flash_log_count = 0;
    storage[0][0] = 0; /* A non-journal page counts as ignored. */
    reboot();
    assert(strcmp(last_flash_log, "scan_start pages=65536") == 0);
    until(APP_FLASH_JOURNAL_READY);
    assert(flash_log_count == 2U);
    assert(strcmp(last_flash_log,
                  "scan_done jedec=0xef4018 elapsed_ms=6 next_page=1 "
                  "ignored_pages=1 interrupted_sessions=0") == 0);

    assert(app_flash_journal_begin(now_ms));
    process(); /* Write started but is not verified. */
    assert(flash_log_count == 2U);
    until(APP_FLASH_JOURNAL_OPEN);
    assert(flash_log_level == APP_LOG_LEVEL_INFO);
    assert(strcmp(last_flash_log, "session_open id=1 addr=0x000100") == 0);
    assert(app_flash_journal_append(large_frame, sizeof(large_frame), now_ms));
    until(APP_FLASH_JOURNAL_OPEN);
    assert(flash_log_count == 3U); /* Regular DATA pages are quiet. */
    app_flash_journal_note_drops(2U);
    assert(app_flash_journal_close(now_ms));
    assert(strcmp(last_flash_log, "session_closing id=1 reason=stopped") == 0);
    process();
    assert(flash_log_count == 4U);
    until(APP_FLASH_JOURNAL_READY);
    assert(flash_log_count == 5U);
    assert(strcmp(last_flash_log, "session_close id=1 reason=stopped "
                                  "written_frames=1 dropped_frames=2") == 0);

    reboot();
    process(); /* Start the probe. */
    process(); /* Complete the probe. */
    process(); /* Start reading the final marker slot. */
    next_error = BSP_FLASH_TIMEOUT;
    process();
    assert(flash_log_level == APP_LOG_LEVEL_ERROR);
    assert(strstr(last_flash_log, "op=read error=timeout") != NULL);
    assert(strstr(last_flash_log, "page=65535 addr=0xffff00") != NULL);
    const unsigned after_fault = flash_log_count;
    process();
    assert(flash_log_count == after_fault);

    jedec_id = 0x123456U;
    reboot();
    until(APP_FLASH_JOURNAL_FAULT);
    assert(strstr(last_flash_log, "op=probe error=wrong_device") != NULL);
    assert(strstr(last_flash_log, "jedec=0x123456 expected=0xef4018") != NULL);
}
#endif

int main(void) {
    test_append_and_flush();
    test_split_header_and_close();
    test_reset_between_record_pages();
    test_recovery();
    test_empty_checkpoint();
    test_checkpoint_recovery();
    test_checkpoint_rotation();
    test_busy_after_reset();
    test_full();
    test_fault();
    test_recorder_bounded_page_fill();
    test_recorder_fifo_and_sinks();
    test_recorder_full();
    test_battery_flash_cadence();
    test_attitude_sinks();
    test_rate_batch();
#if APP_LOG_ENABLED(APP_LOG_LEVEL_INFO)
    test_flash_logs();
    test_record_request_logs();
#endif
    return 0;
}
