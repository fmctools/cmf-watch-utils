import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest


CC = os.environ.get("CC") or shutil.which("cc") or shutil.which("gcc")


PROBE = r"""
#include "wp1-gps.h"
#include <assert.h>

static void receive(WP1Gps *gps, int64_t now, const char *prefix)
{
    char sentence[128];
    unsigned length = 0;
    unsigned bursts = 0;
    do {
        wp1_gps_tick(gps, now);
        assert(++bursts <= 8 && wp1_gps_pending(gps));
        unsigned count = (wp1_gps_read(gps, 0x0c) >> 11) & 31;
        assert(count && count <= 12);
        wp1_gps_write(gps, 0x0c, WP1_GPS_STA_RIP);
        while (count--) {
            assert(wp1_gps_pending(gps));
            sentence[length++] = wp1_gps_read(gps, 0x04);
        }
        assert(!wp1_gps_pending(gps));
    } while (sentence[length - 1] != '\n');
    sentence[length] = 0;
    assert(!strncmp(sentence, prefix, strlen(prefix)));
    unsigned checksum = 0, wire = 0;
    char *suffix = strchr(sentence, '*');
    assert(suffix && strlen(suffix) == 5);
    for (char *byte = sentence + 1; byte < suffix; ++byte) {
        checksum ^= (unsigned char)*byte;
    }
    assert(sscanf(suffix + 1, "%2x", &wire) == 1 && wire == checksum);
    assert(!strcmp(suffix + 3, "\r\n"));
}

static void send(WP1Gps *gps, const char *sentence)
{
    for (; *sentence; sentence++) {
        wp1_gps_write(gps, 0x08, (uint8_t)*sentence);
    }
}

int main(void)
{
    WP1Gps gps = {0};
    wp1_gps_write(&gps, 0x10, 0xab);
    assert(wp1_gps_read(&gps, 0x10) == 0xab);
    wp1_gps_write(&gps, 0x00, WP1_GPS_CTL_RX_IE);
    wp1_gps_tick(&gps, 0);
    assert(wp1_gps_read(&gps, 0x0c) == (WP1_GPS_STA_RFEM | WP1_GPS_STA_TFES));
    wp1_gps_power(&gps, true);
    wp1_gps_tick(&gps, 0);
    assert(!wp1_gps_pending(&gps));
    wp1_gps_write(&gps, 0x00, WP1_GPS_RX_MASK & ~WP1_GPS_CTL_RX_FIFO_EN);
    wp1_gps_tick(&gps, 0);
    assert(!wp1_gps_pending(&gps));
    wp1_gps_write(&gps, 0x00, WP1_GPS_RX_MASK);
    assert(wp1_gps_set_location(&gps, -123456789, -987654321, -1000, true));
    assert(!wp1_gps_set_location(&gps, -900000001, 0, 0, false));
    assert(!wp1_gps_set_location(&gps, 0, 1800000001, 0, false));
    assert(!wp1_gps_set_location(&gps, 0, 0, 100001, false));
    receive(&gps, 0, "$GPGGA,120000.00,1220.7407,S,09845.9259,W,1,04,1.0,-1000.0,");
    wp1_gps_tick(&gps, 99000000);
    assert(!wp1_gps_pending(&gps));
    send(&gps, "$PAIR064,200*00\r\n");
    assert(!gps.cadence_ms);
    send(&gps, "$PAIR064,200*26\r\n");
    assert(gps.cadence_ms == 200);
    receive(&gps, 100000000, "$GPGSV,");
    wp1_gps_tick(&gps, 199000000);
    assert(!wp1_gps_pending(&gps));
    assert(wp1_gps_set_location(&gps, 900000000, 1800000000, 100000, false));
    receive(&gps, 200000000, "$GPGGA,120000.00,9000.0000,N,18000.0000,E,0,00,1.0,100000.0,");
    wp1_gps_tick(&gps, 300000000);
    assert(wp1_gps_pending(&gps));
    wp1_gps_reset_uart(&gps);
    assert(gps.powered && !wp1_gps_pending(&gps));
    assert(wp1_gps_read(&gps, 0x10) == 0);
    wp1_gps_write(&gps, 0x00, WP1_GPS_RX_MASK);
    wp1_gps_tick(&gps, 300000000);
    assert(wp1_gps_pending(&gps));
    wp1_gps_power(&gps, false);
    assert(!wp1_gps_pending(&gps) && !gps.cadence_ms);
    return 0;
}
"""


class WP1GpsTest(unittest.TestCase):
    @unittest.skipUnless(CC, "set CC or add a GCC-compatible host compiler to PATH")
    def test_uart_stream(self):
        headers = Path(__file__).resolve().parents[1] / "emulator" / "wp1"
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "gps.c"
            executable = Path(directory) / ("gps.exe" if os.name == "nt" else "gps")
            source.write_text(PROBE, encoding="utf-8")
            subprocess.run(
                [CC, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(headers), str(source), "-o", str(executable)],
                check=True,
            )
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
