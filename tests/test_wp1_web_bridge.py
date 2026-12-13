import datetime
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import struct
import tempfile
import time
import unittest

import test_wp1_peripherals as peripherals


@unittest.skipUnless(peripherals.BINARY, "Set CMF_WP1_QEMU to a fresh WP1 QEMU executable")
class WebBridge(unittest.TestCase):
    cmd = peripherals.Peripherals.cmd
    write = peripherals.Peripherals.write
    read = peripherals.Peripherals.read

    @classmethod
    def setUpClass(cls):
        cls.bridge = tempfile.TemporaryDirectory(prefix="cmf-wp1-web-")
        cls.input = Path(cls.bridge.name) / "input.txt"
        cls.frame = Path(cls.bridge.name) / "frame.ppm"
        cls.motor = Path(cls.bridge.name) / "motor.log"
        cls.input.write_text("")
        values = {"QEMU_WP1_FRAME": str(cls.frame), "QEMU_WP1_INPUT": str(cls.input), "QEMU_WP1_MOTOR_LOG": str(cls.motor)}
        previous = {name: os.environ.get(name) for name in values}
        os.environ.update(values)
        try:
            peripherals.Peripherals.setUpClass.__func__(cls)
        finally:
            for name, value in previous.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    @classmethod
    def tearDownClass(cls):
        peripherals.Peripherals.tearDownClass.__func__(cls)
        cls.bridge.cleanup()

    def wait(self, predicate):
        end = time.monotonic() + 3
        while time.monotonic() < end:
            try:
                if predicate():
                    return
            except (FileNotFoundError, PermissionError):
                pass
            self.cmd("clock_step 20000000")
            time.sleep(.02)
        self.fail("Bridge did not reach expected state within three seconds")

    def send(self, data, complete=True):
        with self.input.open("ab") as stream:
            stream.write(data.encode())
        if complete:
            size = self.input.stat().st_size
            def acknowledged():
                try:
                    return int(Path(str(self.input) + ".ack").read_text()) == size
                except (OSError, ValueError):
                    return False
            self.wait(acknowledged)

    def prop(self, name):
        with socket.create_connection(("127.0.0.1", self.port), timeout=3) as connection:
            with connection.makefile("rwb") as stream:
                json.loads(stream.readline())
                for command in [{"execute": "qmp_capabilities"}, {"execute": "qom-get", "arguments": {"path": "/machine", "property": name}}]:
                    stream.write((json.dumps(command) + "\n").encode())
                    stream.flush()
                    while True:
                        reply = json.loads(stream.readline())
                        if "error" in reply:
                            self.fail(reply)
                        if "return" in reply:
                            break
                return reply["return"]

    def touch(self):
        self.write(0x4004801c, 6)
        for byte in [0x2a, 2, 0x2b]:
            self.write(0x40048010, byte)
        self.write(0x40048024, 5)
        self.write(0x40048018, 0x8014)
        values = [self.read(0x40048014) for _ in range(5)]
        return values[0], ((values[1] & 15) << 8) | values[2], (values[3] << 8) | values[4]

    def test_direct_display_alpha_is_clipped_to_overlap(self):
        base=0x4006c000
        header=b"P6\n410 502\n255\n"
        self.write(0x4006402c,0x10000000)
        for command,value in [(0x11,0),(0x29,0),(0x51,255),(0x2a,44<<16|45),(0x2b,1)]:
            self.write(0x40064034,command<<8);self.write(0x40064020,value)
        for off,value in [(0,0xcc104000),(0x10,0x10001),(0x100,0),(0x104,0x10001),
                          (0x108,0x18001000),(0x10c,4),(0x200,1),(0x204,0),
                          (0x208,0x18002000),(0x20c,2),(0x300,0x80000080),
                          (0x304,1),(0x308,0)]:self.write(base+off,value)
        self.write(0x18001000,0x001f001f);self.write(0x18001004,0x001f001f)
        self.write(0x18002000,0xf800)
        self.write(0x40064008,501<<16|409)
        self.write(0x4001c208,0xffffffff)
        self.write(0x4006402c,0x80000404)
        self.assertTrue(self.read(0x4006402c)&0x80000000)
        self.write(base+0x20,1)
        self.assertFalse(self.read(0x4006402c)&0x80000000)
        expected=bytes((0,0,255,131,0,123))
        self.wait(lambda:self.frame.read_bytes()[len(header):len(header)+6]==expected)
        self.assertEqual(self.frame.read_bytes()[len(header)+410*3:len(header)+410*3+6],bytes((0,0,255,0,0,255)))
        self.assertTrue(self.read(base+0x30c)&(1<<31))
        self.write(base+0x30c,1<<31)
        self.write(base+0x20,1)
        self.assertFalse(self.read(base+0x30c)&(1<<31))
        self.write(0x4006402c,0x80000404)
        self.assertFalse(self.read(0x4006402c)&0x80000000)
        self.assertTrue(self.read(base+0x30c)&(1<<31))

    def test_solid_foreground_blends_without_reading_source_memory(self):
        base = 0x4006c000
        for color, expected in [(0x00ff0000, 0x001f), (0xffff0000, 0xf800), (0x80ff0000, 0x800f)]:
            self.write(0x18001000, 0x001f001f)
            for off, value in [(0, 0x5c104200), (0xc, 0), (0x10, 0x10001),
                               (0x100, 0), (0x104, 0x10001), (0x108, 0x18001000), (0x10c, 4),
                               (0x200, 0), (0x204, 0x10001), (0x208, 0xffffffff), (0x21c, color),
                               (0x300, 0x800000ff), (0x304, 0), (0x308, 0x10001),
                               (0x31c, 0x18001000), (0x320, 4)]:
                self.write(base + off, value)
            self.write(0x18001004, 0x001f001f)
            self.write(base + 0x30c, 1 << 30)
            self.write(base + 0x20, 1)
            self.assertTrue(self.read(base + 0x30c) & (1 << 30))
            self.assertEqual(self.read(0x18001000), expected | expected << 16)
            self.assertEqual(self.read(0x18001004), expected | expected << 16)

    def test_queued_touch_down_and_up_are_separate_ticks(self):
        self.send('touch 80 120 0\n')
        self.send('touch 80 120 1\ntouch 80 120 0\n',complete=False)
        self.wait(lambda:self.touch()[0]==1)
        self.wait(lambda:self.touch()[0]==0)

    def test_queued_touch_release_waits_for_guest_time(self):
        self.send('touch 80 120 0\n')
        self.cmd('clock_step 50000000')
        self.send('touch 80 120 1\ntouch 80 120 0\n', complete=False)
        deadline = time.monotonic() + 3
        while self.touch()[0] != 1:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)
        time.sleep(.1)
        self.assertEqual(self.touch()[0], 1)
        self.cmd('clock_step 49000000')
        time.sleep(.1)
        self.assertEqual(self.touch()[0], 1)
        self.cmd('clock_step 1000000')
        self.wait(lambda: self.touch()[0] == 0)

    def test_queued_button_release_covers_stock_debounce(self):
        self.send('button 0\n')
        self.cmd('clock_step 80000000')
        self.send('button 1\nbutton 0\n', complete=False)
        deadline = time.monotonic() + 3
        while not self.read(0x40004108) & (1 << 17):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)
        self.cmd('clock_step 79000000')
        time.sleep(.1)
        self.assertTrue(self.read(0x40004108) & (1 << 17))
        self.cmd('clock_step 1000000')
        self.wait(lambda: not self.read(0x40004108) & (1 << 17))

    def test_motor_log_follows_pwm4_and_stops(self):
        self.write(0x40060400,0)
        self.write(0x40060414,255)
        self.write(0x40060418,250)
        self.write(0x40060400,0x18)
        self.wait(lambda: self.motor.read_text().strip().splitlines()[-1].split()[1]=='980')
        self.write(0x40060418,0)
        self.wait(lambda: self.motor.read_text().strip().splitlines()[-1].split()[1]=='0')

    def test_motion_burst_coalesces_without_turning_swipe_into_hold(self):
        self.send('touch 80 120 1\n')
        burst=''.join(f'touch {80+i} 120 1\n' for i in range(150))
        started=time.monotonic()
        self.send(burst,complete=False)
        self.wait(lambda:self.touch()==(1,229,120))
        self.send('touch 229 120 0\n',complete=False)
        self.wait(lambda:self.touch()==(0,229,120))
        self.assertLess(time.monotonic()-started,.8)

    def test_motion_and_release_in_one_burst_finish_at_last_coordinate(self):
        self.send('touch 80 120 1\n')
        burst=''.join(f'touch {80+i} 120 1\n' for i in range(150))+'touch 229 120 0\n'
        started=time.monotonic()
        self.send(burst,complete=False)
        self.wait(lambda:self.touch()==(0,229,120))
        self.assertLess(time.monotonic()-started,.8)

    def test_time_sync_timezone_rollover_and_rejection(self):
        stamp = int(datetime.datetime(2026,12,10,20,tzinfo=datetime.timezone.utc).timestamp())
        self.write(0x4000c000,16)
        self.send(f'time {stamp} 19800\n')
        self.assertEqual(self.read(0x4000c018),(1<<16)|(30<<8))
        self.assertEqual(self.read(0x4000c01c),(26<<16)|(12<<8)|11)
        self.send(f'time {stamp} 50401\n')
        self.assertEqual(self.read(0x4000c018),(1<<16)|(30<<8))
        self.send('time -1 0\n')
        self.assertEqual(self.read(0x4000c01c),(26<<16)|(12<<8)|11)

    def test_uart_ring(self):
        uart = Path(self.bridge.name) / "uart.log"
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            port = reserve.getsockname()[1]
        args = self.qtest_args.copy()
        args[args.index("-serial") + 1] = "chardev:wp1-web-uart"
        args += ["-chardev", "ringbuf,id=wp1-web-uart,size=65536",
                 "-qmp", f"tcp:127.0.0.1:{port},server=on,wait=off"]
        env = os.environ.copy()
        env["QEMU_WP1_UART_LOG"] = str(uart)
        process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        try:
            connection = None
            for _ in range(100):
                try:
                    connection = socket.create_connection(("127.0.0.1", port), timeout=1)
                    break
                except OSError:
                    time.sleep(.02)
            self.assertIsNotNone(connection)
            with connection, connection.makefile("rwb") as stream:
                json.loads(stream.readline())
                def request(name, arguments):
                    stream.write((json.dumps({"execute": name, "arguments": arguments}) + "\n").encode())
                    stream.flush()
                    while True:
                        reply = json.loads(stream.readline())
                        self.assertNotIn("error", reply)
                        if "return" in reply:
                            return reply["return"]
                request("qmp_capabilities", {})
                for letter in "abcd":
                    request("ringbuf-write", {"device": "wp1-web-uart", "data": letter * 32768})
                    self.wait(lambda: uart.is_file() and uart.read_bytes().endswith(letter.encode() * 32768))
                self.assertEqual(uart.stat().st_size, 100000)
                self.assertTrue(uart.read_bytes().endswith(b"d" * 32768))
        finally:
            process.terminate()
            process.communicate(timeout=5)

    def test_pcm_export_matches_guest_dac_samples(self):
        peripherals.Peripherals.dac_setup(self)
        for offset in range(0,1024,4): self.write(0x18004000+offset,0x00010001)
        peripherals.Peripherals.dac_submit(self,512)
        self.cmd("clock_step 20000000")
        path=self.frame.parent/"speaker.pcm"
        self.wait(lambda:path.exists() and path.stat().st_size>12)
        data=path.read_bytes()
        rate,end,epoch=struct.unpack_from("<III",data)
        self.assertEqual(rate,32000)
        self.assertGreater(end,0)
        self.assertGreater(epoch,0)
        self.assertTrue(all(value==1 for value in struct.unpack("<%dh"%((len(data)-12)//2),data[12:])))
        self.write(0x4005c004,0)

    def test_percentage_input_and_snapshot_resume_bytes(self):
        self.send("power 37 0\n")
        self.assertEqual(self.read(0x400fffe4),37)
        self.send("power 101 1\n")
        self.assertEqual(self.read(0x400fffe4),37)
        self.send("power 82 1\n")
        self.assertEqual(self.read(0x400fffe4),82)
        self.write(0x20f00000,0x12345678)
        self.send("snapshot 42\n")
        folder=self.input.parent
        self.wait(lambda:(folder/"storage.ack").read_text()=="42 ok")
        data=(folder/"storage.nor").read_bytes()
        self.assertEqual(len(data),32*1024**2)
        self.assertEqual(data[0xf00000:0xf00004],bytes.fromhex("78563412"))
        self.assertEqual((folder/"storage.nand").read_bytes(),b"")

    def test_bridge(self):
        self.wait(self.frame.is_file)
        header = b"P6\n410 502\n255\n"
        data = self.frame.read_bytes()
        self.assertEqual(len(data), len(header) + 410 * 502 * 3)
        self.assertTrue(data.startswith(header))
        self.assertEqual(set(data[len(header):]), {0})
        self.write(0x23000000, 0xff8040)
        self.write(0x4006402c, 0x10000000)
        for command, value in [(0x11, 0), (0x29, 0), (0x51, 255)]:
            self.write(0x40064034, command << 8)
            self.write(0x40064020, value)
        self.wait(lambda: self.frame.read_bytes()[len(header):len(header) + 3] == bytes([255, 128, 64]))
        self.send("button 1\n")
        self.assertTrue(self.read(0x40004108) & (1 << 17))
        self.send("button 0\n")
        self.assertFalse(self.read(0x40004108) & (1 << 17))
        self.send("sensor battery-mv 3677\nsensor accel-x-mg -16000\n")
        self.assertEqual(self.prop("battery-mv"), 3677)
        self.assertEqual(self.prop("accel-x-mg"), -16000)
        self.send("sensor battery-mv 4501\nsensor accel-x-mg -16001\nsensor unknown 1\nbutton 3\ntouch 410 502 1\n")
        self.assertEqual(self.prop("battery-mv"), 3677)
        self.assertEqual(self.prop("accel-x-mg"), -16000)
        self.assertFalse(self.read(0x40004108) & (1 << 17))
        self.send("sensor battery-mv 3800", complete=False)
        time.sleep(.1)
        self.assertEqual(self.prop("battery-mv"), 3677)
        self.send("\n")
        self.assertEqual(self.prop("battery-mv"), 3800)
        self.send("x" * 100000 + "\nbutton 1\nbutton 0\nsensor battery-mv 3900\n")
        self.assertEqual(self.prop("battery-mv"), 3900)
        self.assertFalse(self.read(0x40004108) & (1 << 17))
        self.input.write_text("")
        self.send("button 1\n")
        self.assertTrue(self.read(0x40004108) & (1 << 17))
        self.send("button 0\n")
        self.assertFalse(self.read(0x40004108) & (1 << 17))
        self.send("button 4294967297\nbutton 999999999999999999999999\nsensor battery-mv 4294971396\n")
        self.assertFalse(self.read(0x40004108) & (1 << 17))
        self.assertEqual(self.prop("battery-mv"), 3900)
        self.send("touch 409 501 1\n")
        self.assertTrue(self.read(0x40068240) & (1 << 8))
        self.assertEqual(self.touch(), (1, 409, 501))
        self.send("touch 123 234 1\n")
        self.assertEqual(self.touch(), (1, 123, 234))
        self.send("touch 410 234 0\n")
        self.assertEqual(self.touch(), (1, 123, 234))
        self.send("touch 123 234 0\n")
        self.assertEqual(self.touch(), (0, 123, 234))
        print(json.dumps({"bridge": "pass", "exeSha256": hashlib.sha256(Path(peripherals.BINARY).read_bytes()).hexdigest()}))


if __name__ == "__main__":
    unittest.main()
