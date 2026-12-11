import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


CC = os.environ.get("CC") or shutil.which("cc") or shutil.which("gcc")
SOURCE = r"""
#include "wp1-dsp-ring.h"
#include <assert.h>

int main(void)
{
    uint8_t ram[80] = {0};
    uint8_t descriptor[28] = {0};
    WP1DspRing ring;
    WP1DspCommand command;
    uint8_t bytes[16];
    uint32_t base = 0x01068000;
    wp1_dsp_store32(descriptor, 28);
    wp1_dsp_store32(descriptor + 4, 44);
    wp1_dsp_store32(descriptor + 8, 32);
    wp1_dsp_store32(descriptor + 12, 31);
    wp1_dsp_store32(descriptor + 16, base + 16);
    wp1_dsp_store32(descriptor + 24, 0xdeadbeef);
    wp1_dsp_store32(ram + 44, 0x00090120);
    wp1_dsp_store32(ram + 16, 0x0106a81c);
    wp1_dsp_store32(ram + 20, 4);
    wp1_dsp_store32(ram + 24, 0xaabbccdd);
    assert(wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    assert(wp1_dsp_ring_command(&ring, &command));
    assert(command.id == 0x120 && command.sequence == 9);
    assert(command.size == 4 && command.fence == 0x0106a81c);
    assert(wp1_dsp_ring_peek(&ring, 12, bytes, 4));
    assert(wp1_dsp_load32(bytes) == 0xaabbccdd);
    assert(!wp1_dsp_ring_consume(&ring, 17));
    assert(wp1_dsp_ring_consume(&ring, 16));
    assert(wp1_dsp_load32(descriptor) == 44 && ring.length == 0);
    assert(wp1_dsp_load32(descriptor + 24) == 0xdeadbeef);

    wp1_dsp_store32(descriptor, UINT32_MAX - 3);
    wp1_dsp_store32(descriptor + 4, 12);
    assert(wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    assert(wp1_dsp_ring_command(&ring, &command));
    assert(wp1_dsp_ring_consume(&ring, 16));
    assert(wp1_dsp_load32(descriptor) == 12);

    wp1_dsp_store32(descriptor, 28);
    wp1_dsp_store32(descriptor + 4, 40);
    assert(wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    assert(!wp1_dsp_ring_command(&ring, &command));
    wp1_dsp_store32(descriptor + 4, 61);
    assert(!wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    wp1_dsp_store32(descriptor + 4, 44);
    wp1_dsp_store32(descriptor + 16, base + 64);
    assert(!wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    wp1_dsp_store32(descriptor + 16, base + 16);
    wp1_dsp_store32(descriptor + 12, 15);
    assert(!wp1_dsp_ring_open(&ring, descriptor, 24, ram, base, sizeof(ram)));
    return 0;
}
"""


class WP1DspRingTest(unittest.TestCase):
    @unittest.skipUnless(CC, "set CC or add a GCC-compatible host compiler to PATH")
    def test_bounded_stock_ring(self):
        include = Path(__file__).resolve().parents[1] / "emulator" / "wp1"
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "ring.c"
            executable = Path(directory) / ("ring.exe" if os.name == "nt" else "ring")
            source.write_text(SOURCE, encoding="utf-8")
            subprocess.run(
                [CC, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(include),
                 str(source), "-o", str(executable)], check=True,
            )
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
