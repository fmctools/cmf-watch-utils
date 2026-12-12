from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import time
import unittest

BINARY = os.environ.get("CMF_WP1_QEMU")
ROM = os.environ.get("CMF_WP1_ROM")
PREFIX = os.environ.get("CMF_ARM_PREFIX", "arm-none-eabi-")
GUEST = (Path(__file__).parent / "fixtures/wp1-graphics-guest.c").read_text()


@unittest.skipUnless(BINARY and ROM, "Set CMF_WP1_QEMU and CMF_WP1_ROM for ARM guest tests")
class GraphicsROM(unittest.TestCase):
    def test_graphics_abi_in_arm_guest(self):
        compiler = shutil.which(PREFIX + "gcc")
        objcopy = shutil.which(PREFIX + "objcopy")
        self.assertTrue(compiler and objcopy, "ARM GCC/objcopy missing; set CMF_ARM_PREFIX or PATH")
        rom = Path(ROM).read_bytes()
        self.assertEqual(len(rom), 65536)
        with tempfile.TemporaryDirectory(prefix="cmf-wp1-rom-") as directory:
            root = Path(directory)
            (root / "probe-rom.bin").write_bytes(rom)
            (root / "nor.bin").write_bytes(bytes([255]) * 0x2000000)
            (root / "entry.S").write_text(".syntax unified\n.thumb\n.cpu cortex-m4\n.section .text\n.space 512\n.word 0x01006000\n.word test_entry\n")
            (root / "guest.c").write_text(GUEST)
            elf, binary = root / "guest.elf", root / "guest.bin"
            subprocess.run([compiler, "-nostdlib", "-Os", "-fno-builtin", "-mcpu=cortex-m4", "-mthumb",
                            "-Wl,-Ttext=0x10000000", "-Wl,-e,test_entry", str(root / "entry.S"),
                            str(root / "guest.c"), "-o", str(elf)], check=True, timeout=30)
            subprocess.run([objcopy, "-O", "binary", str(elf), str(binary)], check=True, timeout=15)
            log = root / "guest.log"
            with (root / "stderr.log").open("wb") as errors:
                process = subprocess.Popen([BINARY, "-M", "wp1-startup-probe", "-L", str(root),
                    "-bios", str(root / "nor.bin"), "-kernel", str(binary), "-display", "none",
                    "-serial", "none", "-monitor", "none", "-D", str(log)], stdout=errors, stderr=errors)
                try:
                    deadline = time.monotonic() + 10
                    text = ""
                    while time.monotonic() < deadline:
                        text = log.read_text(errors="replace") if log.exists() else ""
                        if "ROM PASS" in text or "ROM FAIL" in text or process.poll() is not None:
                            break
                        time.sleep(0.05)
                    errors.flush()
                    diagnostics = text[-2000:] + (root / "stderr.log").read_text(errors="replace")[-2000:]
                    self.assertIn("ROM PASS", text, diagnostics)
                    self.assertNotIn("ROM FAIL", text, diagnostics)
                finally:
                    if process.poll() is None:
                        process.terminate()
                    process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
