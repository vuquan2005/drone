#include "crsf.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

/* Known CRSF frame: 16 packed channels, each at raw center 992. */
static const uint8_t frame[] = {0xc8, 0x18, 0x16, 0xe0, 0x03, 0x1f, 0xf8,
                                0xc0, 0x07, 0x3e, 0xf0, 0x81, 0x0f, 0x7c,
                                0xe0, 0x03, 0x1f, 0xf8, 0xc0, 0x07, 0x3e,
                                0xf0, 0x81, 0x0f, 0x7c, 0xad};

static void test_flight_mode(void) {
    static const uint8_t armed[] = {0xc8, 0x08, 0x21, 'A',  'R',
                                    'M',  'E',  'D',  0x00, 0xeb};
    static const uint8_t longest[] = {0xc8, 0x10, 0x21, 'F', 'L',  'I',
                                      'G',  'H',  'T',  ' ', 'D',  'I',
                                      'S',  'A',  'R',  'M', 0x00, 0x5d};
    uint8_t tx[CRSF_FLIGHT_MODE_FRAME_MAX];
    assert(crsf_encode_flight_mode("ARMED", tx, sizeof(armed)) ==
           sizeof(armed));
    assert(memcmp(tx, armed, sizeof(armed)) == 0);
    assert(crsf_encode_flight_mode("FLIGHT DISARM", tx, sizeof(tx)) ==
           sizeof(tx));
    assert(memcmp(tx, longest, sizeof(longest)) == 0);
    assert(crsf_encode_flight_mode("ARMED", tx, sizeof(armed) - 1U) == 0U);
    assert(crsf_encode_flight_mode("FLIGHT DISARMS", tx, sizeof(tx)) == 0U);
    assert(crsf_encode_flight_mode("ARMED\n", tx, sizeof(tx)) == 0U);
    assert(crsf_encode_flight_mode("", tx, sizeof(tx)) == 0U);
    assert(crsf_encode_flight_mode(NULL, tx, sizeof(tx)) == 0U);
    assert(crsf_encode_flight_mode("ARMED", NULL, sizeof(tx)) == 0U);
    assert(memcmp(tx, longest, sizeof(longest)) == 0);
}

static void test_battery_voltage(void) {
    const uint8_t battery[] = {0xc8, 0x0a, 0x08, 0x00, 0x7e, 0x00,
                               0x00, 0x00, 0x00, 0x00, 0x00, 0x7f};
    uint8_t tx[CRSF_BATTERY_FRAME_SIZE];
    assert(crsf_encode_battery_voltage(12550U, 0U, tx, sizeof(tx)) ==
           sizeof(tx));
    assert(memcmp(tx, battery, sizeof(tx)) == 0);
    assert(crsf_encode_battery_voltage(12600U, 0U, tx, sizeof(tx) - 1U) == 0U);
    assert(crsf_encode_battery_voltage(12600U, 0U, NULL, sizeof(tx)) == 0U);
    assert(memcmp(tx, battery, sizeof(tx)) == 0);
    assert(crsf_encode_battery_voltage(12549U, 0U, tx, sizeof(tx)) ==
           sizeof(tx));
    assert(tx[3] == 0U && tx[4] == 125U);
    assert(crsf_encode_battery_voltage(65535U, 0U, tx, sizeof(tx)) ==
           sizeof(tx));
    assert(tx[3] == 0x02U && tx[4] == 0x8fU);
    assert(crsf_encode_battery_voltage(12600U, 0x012345U, tx, sizeof(tx)) ==
           sizeof(tx));
    assert(tx[4] == 126U && tx[7] == 1U && tx[8] == 0x23U && tx[9] == 0x45U);
}

static void test_attitude(void) {
    /* ZYX angles in radians: roll +0.4, pitch -0.3, yaw +1.1. */
    const float q[4] = {0.8106307378f, 0.2440210441f, -0.0221842719f,
                        0.5318264708f};
    const uint8_t mixed[] = {0xc8, 0x08, 0x1e, 0xf4, 0x48,
                             0x0f, 0xa0, 0x2a, 0xf8, 0x8c};
    uint8_t tx[CRSF_ATTITUDE_FRAME_SIZE];
    assert(crsf_encode_attitude(q, tx, sizeof(tx)) == sizeof(mixed));
    assert(memcmp(tx, mixed, sizeof(mixed)) == 0);
    const float opposite[4] = {-q[0], -q[1], -q[2], -q[3]};
    assert(crsf_encode_attitude(opposite, tx, sizeof(tx)) == sizeof(mixed));
    assert(memcmp(tx, mixed, sizeof(mixed)) == 0);

    /* Vertical pitch with +90 degrees yaw and zero roll. */
    const float vertical[4] = {0.5f, -0.5f, 0.5f, 0.5f};
    const uint8_t at_vertical[] = {0xc8, 0x08, 0x1e, 0x3d, 0x5c,
                                   0x00, 0x00, 0x3d, 0x5c, 0x96};
    assert(crsf_encode_attitude(vertical, tx, sizeof(tx)) == sizeof(tx));
    assert(memcmp(tx, at_vertical, sizeof(tx)) == 0);

    const float invalid[4] = {1.0f, NAN, 0.0f, 0.0f};
    const float zero[4] = {0};
    assert(crsf_encode_attitude(invalid, tx, sizeof(tx)) == 0U);
    assert(crsf_encode_attitude(zero, tx, sizeof(tx)) == 0U);
    assert(crsf_encode_attitude(q, tx, sizeof(tx) - 1U) == 0U);
    assert(crsf_encode_attitude(NULL, tx, sizeof(tx)) == 0U);
    assert(crsf_encode_attitude(q, NULL, sizeof(tx)) == 0U);
    assert(memcmp(tx, at_vertical, sizeof(tx)) == 0);
}

int main(void) {
    test_flight_mode();
    test_attitude();
    test_battery_voltage();
    crsf_t decoder;
    crsf_init(&decoder);
    for (unsigned i = 0; i < sizeof(frame); i++) {
        bool received = crsf_feed(&decoder, frame[i], 10);
        assert(received == (i == sizeof(frame) - 1));
    }
    assert(decoder.valid && decoder.last_frame_ms == 10);
    for (unsigned i = 0; i < CRSF_CHANNEL_COUNT; i++)
        assert(decoder.channels[i] == 992);
    // TODO: Snapshot and assert channels/valid as well as freshness after
    // corrupt frames; modifying a stored channel during resynchronization still
    // passes.
    for (unsigned i = 0; i < sizeof(frame); i++) {
        assert(!crsf_feed(&decoder, i == 4 ? frame[i] ^ 1 : frame[i], 11));
    }
    assert(decoder.last_frame_ms == 10);
    crsf_feed(&decoder, 0xc8, 20);
    crsf_feed(&decoder, 0x18, 20);
    for (unsigned i = 0; i < sizeof(frame); i++) {
        bool received = crsf_feed(&decoder, frame[i], 25);
        assert(received == (i == sizeof(frame) - 1));
    }
    assert(decoder.last_frame_ms == 25);
    static const uint8_t varied[] = {0xc8, 0x18, 0x16, 0xdf, 0xf5, 0x6e, 0x77,
                                     0xb9, 0x5b, 0x5e, 0xf2, 0x8e, 0x57, 0xbc,
                                     0xe1, 0x05, 0xef, 0x77, 0xbd, 0xdb, 0x5d,
                                     0xee, 0xa2, 0x94, 0xf2, 0x28};
    static const uint16_t expected[] = {1503, 1502, 1501, 1500, 1509, 1508,
                                        1507, 1506, 1505, 1504, 1503, 1502,
                                        1501, 1500, 1320, 1940};
    for (unsigned i = 0; i < sizeof(varied); i++)
        crsf_feed(&decoder, varied[i], 30);
    assert(decoder.last_frame_ms == 30);
    for (unsigned i = 0; i < CRSF_CHANNEL_COUNT; i++)
        assert(decoder.channels[i] == expected[i]);
    // A corrupt outer frame can contain a complete good frame plus trailing
    // bytes. Recovery must consume only the inner frame, retaining its suffix.
    crsf_init(&decoder);
    crsf_feed(&decoder, 0xc8, 50);
    crsf_feed(&decoder, 30, 50);
    for (unsigned i = 0; i < sizeof(frame); i++)
        crsf_feed(&decoder, frame[i], 50);
    crsf_feed(&decoder, 0xc8, 50);
    crsf_feed(&decoder, 0x18, 50);
    crsf_feed(&decoder, 0x16, 50);
    assert(crsf_feed(&decoder, frame[3], 50));
    assert(decoder.length == 4 && decoder.last_frame_ms == 50);
    for (unsigned i = 4; i < sizeof(frame); i++)
        crsf_feed(&decoder, frame[i], 50);
    assert(decoder.valid && decoder.length == 0);
    // Reject slow trickles even though individual inter-byte gaps are small.
    // TODO: Check complete frames spanning exactly 3 ms (accepted) and 4 ms
    // (rejected); changing the timeout comparison from > to >= still passes.
    crsf_init(&decoder);
    for (unsigned i = 0; i < sizeof(frame); i++)
        assert(!crsf_feed(&decoder, frame[i], i));
    assert(!decoder.valid);
    // Modulo arithmetic at the timestamp wrap.
    crsf_init(&decoder);
    for (unsigned i = 0; i < sizeof(frame); i++)
        crsf_feed(&decoder, frame[i], i < 13 ? UINT32_MAX : 0);
    assert(decoder.valid && decoder.last_frame_ms == 0);
    // Invalid lengths, noise, truncated frames and explicit transport reset.
    crsf_init(&decoder);
    const uint8_t noise[] = {0, 0xff, 0xc8, 0, 0xc8, 1, 0xc8, 63, 0xc8, 255};
    for (unsigned i = 0; i < sizeof(noise); i++)
        assert(!crsf_feed(&decoder, noise[i], 10));
    crsf_reset_stream(&decoder);
    for (unsigned i = 0; i < 5; i++)
        crsf_feed(&decoder, frame[i], 10);
    for (unsigned i = 0; i < sizeof(frame); i++)
        crsf_feed(&decoder, frame[i], 14);
    assert(decoder.valid && decoder.last_frame_ms == 14);
    // Deterministic noise stresses length handling and resynchronization.
    uint32_t random = 1;
    for (unsigned i = 0; i < 100000; i++) {
        random = random * 1664525U + 1013904223U;
        crsf_feed(&decoder, (uint8_t)(random >> 24), i / 32);
        assert(decoder.length < CRSF_MAX_FRAME_SIZE);
    }
    for (unsigned i = 0; i < sizeof(frame); i++)
        crsf_feed(&decoder, frame[i], 4000);
    assert(decoder.last_frame_ms == 4000);
    // CRC-valid non-RC and undersized RC frames never renew RC freshness.
    // TODO: Add a CRC-valid oversized RC frame; accepting lengths >= 24 instead
    // of exactly 24 currently passes. Assert stored channels remain unchanged.
    const uint8_t ignored[] = {0xc8, 2, 0, 0, 0xc8, 3, 0x16, 0, 138};
    uint32_t last_rc = decoder.last_frame_ms;
    for (unsigned i = 0; i < sizeof(ignored); i++)
        assert(!crsf_feed(&decoder, ignored[i], 4001));
    assert(decoder.last_frame_ms == last_rc);
    static const uint8_t zero[] = {
        0xc8, 0x18, 0x16, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0,
        0x0,  0x0,  0x0,  0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0xef};
    for (unsigned i = 0; i < sizeof(zero); i++)
        crsf_feed(&decoder, zero[i], 4010);
    for (unsigned i = 0; i < CRSF_CHANNEL_COUNT; i++)
        assert(decoder.channels[i] == 0);
    static const uint8_t full[] = {0xc8, 0x18, 0x16, 0xff, 0xff, 0xff, 0xff,
                                   0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                   0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                   0xff, 0xff, 0xff, 0xff, 0x8f};
    for (unsigned i = 0; i < sizeof(full); i++)
        crsf_feed(&decoder, full[i], 4010);
    for (unsigned i = 0; i < CRSF_CHANNEL_COUNT; i++)
        assert(decoder.channels[i] == 2047);
    puts("CRSF tests passed");
}
