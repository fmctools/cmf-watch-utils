import os
import struct
import unittest

import test_wp1_peripherals as peripheral_module

BANK = os.environ.get("CMF_WP1_ACT_BANK")


@unittest.skipUnless(peripheral_module.BINARY and BANK, "Set CMF_WP1_QEMU and CMF_WP1_ACT_BANK for opt-in DSP service checks")
class DspService(unittest.TestCase):
 cmd = peripheral_module.Peripherals.cmd
 write = peripheral_module.Peripherals.write
 read = peripheral_module.Peripherals.read
 step = peripheral_module.Peripherals.step

 @classmethod
 def setUpClass(cls):
  previous = os.environ.get("QEMU_WP1_VERIFIED_ACT_BANK")
  os.environ["QEMU_WP1_VERIFIED_ACT_BANK"] = BANK
  try:
   peripheral_module.Peripherals.setUpClass.__func__(cls)
  finally:
   if previous is None:
    os.environ.pop("QEMU_WP1_VERIFIED_ACT_BANK", None)
   else:
    os.environ["QEMU_WP1_VERIFIED_ACT_BANK"] = previous

 @classmethod
 def tearDownClass(cls):
  peripheral_module.Peripherals.tearDownClass.__func__(cls)

 def store(self, address, data):
  self.cmd(f"write {address:#x} {len(data):#x} 0x{data.hex()}")

 def boot(self):
  self.write(0x40000004, 0)
  for address, value in [(0x40001008, 1), (0x40000080, 0x8e), (0x40000004, 1)]:
   self.write(address, value)
  self.step(1000000)
  self.assertEqual(self.read(0x0106a010), 0x10002)
  self.assertEqual(self.read(0x40003014) & 1, 1)
  self.write(0x40003014, 1)
  self.assertEqual(self.read(0x40003014) & 1, 0)
  self.write(0x0106a010, 0x3000002)
  self.step(1000000)
  self.assertEqual(self.read(0x0106a010), 0x10001)
  self.write(0x0106aa04, 0x40045510)
  self.write(0x0106aa24, 0x0106aa40)
  self.store(0x0106aa40, struct.pack("<6I", 0, 0, 256, 255, 0x0106ab00, 0x40045580))
  self.write(0x0106aa58, 0x1234abcd)
  self.write(0x0106a018, 0x40045500)
  self.write(0x0106a010, 0x7000001)
  self.step(1000000)

 def submit(self, commands):
  data = b"".join(struct.pack("<HHII", ident, seq, fence, len(payload)) + payload
                  for ident, seq, fence, payload in commands)
  self.store(0x0106ab00, data)
  self.write(0x0106aa44, len(data))
  self.step(1000000)
  return len(data)

 def test_command_fence_and_invalid_ring(self):
  self.boot()
  size = self.submit([(1, 7, 0x76543210, struct.pack("<III", 1, 99, 0x3f))])
  self.assertEqual(self.read(0x0106aa40), size)
  self.assertEqual(self.read(0x0106aa20) & 0xffff, 7)
  self.assertEqual(self.read(0x0106a010), 0x10007)
  self.assertEqual(self.read(0x0106a014), 99)
  self.assertEqual(self.read(0x0106a018), 2)
  self.assertEqual(self.read(0x0106a01c), 0x76543210)
  self.assertEqual(self.read(0x0106aa58), 0x1234abcd)
  self.write(0x0106a010, 0x3000007)
  self.write(0x0106aa44, size + 257)
  self.step(1000000)
  self.assertEqual(self.read(0x0106a024), 1)
  self.assertEqual(self.read(0x0106aa40), size)

 def test_unknown_encoded_input_is_not_consumed(self):
  self.boot()
  self.store(0x0106b000, struct.pack("<6I", 0, 32, 256, 255, 0x0106b100, 0x40045880))
  self.store(0x0106b100, bytes([255]) * 32)
  config = struct.pack("<HHHHIIIIIIII", 0, 8, 1, 16, 16000,
                       0x40045800, 0, 0x40045800, 16000, 16000, 1, 1)
  self.submit([(1, 1, 0, struct.pack("<III", 1, 1, 0x3f)),
               (32, 2, 0, struct.pack("<H", 0)),
               (288, 3, 0, struct.pack("<II", 0, 1) + config),
               (33, 4, 0, b""),
               (289, 5, 0, struct.pack("<I", 0))])
  self.assertEqual(self.read(0x0106a024), 1)
  self.assertEqual(self.read(0x0106b000), 0)
  self.assertEqual(self.read(0x4005c038) & 0xffff, 0)
