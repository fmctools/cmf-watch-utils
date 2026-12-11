#ifndef WP1_GPS_H
#define WP1_GPS_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define WP1_GPS_BASE 0x40040000u
#define WP1_GPS_IRQ 24
#define WP1_GPS_CTL_RX_IE (1u << 18)
#define WP1_GPS_CTL_RX_FIFO_EN (1u << 28)
#define WP1_GPS_CTL_RX_EN (1u << 31)
#define WP1_GPS_RX_MASK (WP1_GPS_CTL_RX_IE | WP1_GPS_CTL_RX_FIFO_EN | WP1_GPS_CTL_RX_EN)
#define WP1_GPS_STA_RIP (1u << 0)
#define WP1_GPS_STA_RFEM (1u << 5)
#define WP1_GPS_STA_TFES (1u << 10)

typedef struct WP1Gps {
    uint32_t control, baud;
    bool powered, next_gsv, configured, fix;
    int32_t latitude_e7, longitude_e7, altitude_m;
    int64_t next_sentence_ns;
    unsigned pos, length, available, tx_length;
    unsigned cadence_ms;
    char rx[96], tx[128];
} WP1Gps;

static inline bool wp1_gps_set_location(WP1Gps *gps, int32_t latitude_e7,
                                        int32_t longitude_e7, int32_t altitude_m,
                                        bool fix)
{
    if (latitude_e7 < -900000000 || latitude_e7 > 900000000 ||
        longitude_e7 < -1800000000 || longitude_e7 > 1800000000 ||
        altitude_m < -1000 || altitude_m > 100000) {
        return false;
    }
    gps->latitude_e7 = latitude_e7;
    gps->longitude_e7 = longitude_e7;
    gps->altitude_m = altitude_m;
    gps->fix = fix;
    gps->configured = true;
    return true;
}

static inline bool wp1_gps_rx_enabled(uint32_t control)
{
    return (control & WP1_GPS_RX_MASK) == WP1_GPS_RX_MASK;
}

static inline void wp1_gps_clear_stream(WP1Gps *gps)
{
    gps->pos = gps->length = gps->available = 0;
    gps->next_sentence_ns = 0;
    gps->next_gsv = false;
}

static inline void wp1_gps_reset_uart(WP1Gps *gps)
{
    gps->control = gps->baud = 0;
    gps->tx_length = 0;
    wp1_gps_clear_stream(gps);
}

static inline void wp1_gps_power(WP1Gps *gps, bool powered)
{
    if (gps->powered != powered) {
        gps->powered = powered;
        gps->cadence_ms = gps->tx_length = 0;
        wp1_gps_clear_stream(gps);
    }
}

static inline bool wp1_gps_pending(const WP1Gps *gps)
{
    return gps->available && wp1_gps_rx_enabled(gps->control);
}

static inline void wp1_gps_gga(const WP1Gps *gps, char *payload, size_t size)
{
    int32_t latitude = gps->configured ? gps->latitude_e7 : 125666667;
    int32_t longitude = gps->configured ? gps->longitude_e7 : 452000000;
    int altitude = gps->configured ? gps->altitude_m : 12;
    bool fix = !gps->configured || gps->fix;
    unsigned lat = latitude < 0 ? -latitude : latitude;
    unsigned lon = longitude < 0 ? -longitude : longitude;
    unsigned lat_minutes = (lat % 10000000u) * 60 / 1000;
    unsigned lon_minutes = (lon % 10000000u) * 60 / 1000;
    snprintf(payload, size,
             "GPGGA,120000.00,%02u%02u.%04u,%c,%03u%02u.%04u,%c,%u,%02u,1.0,%d.0,M,0.0,M,,",
             lat / 10000000u, lat_minutes / 10000, lat_minutes % 10000,
             latitude < 0 ? 'S' : 'N',
             lon / 10000000u, lon_minutes / 10000, lon_minutes % 10000,
             longitude < 0 ? 'W' : 'E', fix ? 1u : 0u, fix ? 4u : 0u, altitude);
}

static inline void wp1_gps_tick(WP1Gps *gps, int64_t now_ns)
{
    if (!gps->powered || !wp1_gps_rx_enabled(gps->control) || gps->available) {
        return;
    }

    if (gps->pos == gps->length) {
        if (now_ns < gps->next_sentence_ns) {
            return;
        }

        char gga[80];
        if (!gps->next_gsv) {
            wp1_gps_gga(gps, gga, sizeof(gga));
        }
        const char *payload = gps->next_gsv
            ? "GPGSV,1,1,04,01,45,000,32,02,30,090,29,03,55,180,36,04,20,270,25"
            : gga;
        unsigned checksum = 0;
        for (const char *byte = payload; *byte; ++byte) {
            checksum ^= (unsigned char)*byte;
        }
        gps->length = snprintf(gps->rx, sizeof(gps->rx), "$%s*%02X\r\n",
                               payload, checksum);
        gps->pos = 0;
        gps->next_sentence_ns = now_ns + 1000000LL * (gps->next_gsv
            ? (gps->cadence_ms ? gps->cadence_ms : 1000) - 100 : 100);
        gps->next_gsv = !gps->next_gsv;
    }

    unsigned remaining = gps->length - gps->pos;
    gps->available = remaining < 12 ? remaining : 12;
}

static inline uint32_t wp1_gps_read(WP1Gps *gps, unsigned offset)
{
    switch (offset) {
    case 0x00:
        return gps->control;
    case 0x04:
        if (gps->available) {
            gps->available--;
            return (uint8_t)gps->rx[gps->pos++];
        }
        return 0;
    case 0x0c:
        return WP1_GPS_STA_TFES | (gps->available
            ? WP1_GPS_STA_RIP | (gps->available << 11) : WP1_GPS_STA_RFEM);
    case 0x10:
        return gps->baud;
    default:
        return 0;
    }
}

static inline void wp1_gps_tx(WP1Gps *gps, uint8_t byte)
{
    if (!gps->powered) {
        return;
    }
    if (byte == '$') {
        gps->tx_length = 0;
    } else if (!gps->tx_length) {
        return;
    }
    if (gps->tx_length >= sizeof(gps->tx) - 1) {
        gps->tx_length = 0;
        return;
    }

    gps->tx[gps->tx_length++] = byte;
    if (byte == '\n') {
        gps->tx[gps->tx_length] = '\0';
        if (!strcmp(gps->tx, "$PAIR064,200*26\r\n")) {
            gps->cadence_ms = 200;
        }
        gps->tx_length = 0;
    }
}

static inline void wp1_gps_write(WP1Gps *gps, unsigned offset, uint32_t value)
{
    switch (offset) {
    case 0x00:
        if (wp1_gps_rx_enabled(gps->control) && !wp1_gps_rx_enabled(value)) {
            wp1_gps_clear_stream(gps);
        }
        gps->control = value;
        break;
    case 0x08:
        wp1_gps_tx(gps, value);
        break;
    case 0x10:
        gps->baud = value;
        break;
    }
}

#endif
