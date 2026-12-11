from pathlib import Path
import json
import queue
import socket
import threading
import time
import os
import struct
import subprocess
import tempfile
import unittest

BINARY = os.environ.get("CMF_WP1_QEMU")


@unittest.skipUnless(BINARY, "Set CMF_WP1_QEMU to an experimental WP1 QEMU executable")
class Peripherals(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.storage = tempfile.TemporaryDirectory(prefix="cmf-wp1-peripherals-")
  cls.root = Path(cls.storage.name)
  (cls.root / "probe-rom.bin").write_bytes(bytes(65536))
  (cls.root / "nor.bin").write_bytes(bytes([255]) * 0x2000000)
  app = bytearray(0x20a)
  struct.pack_into("<IIH", app, 0x200, 0x01006000, 0x10000209, 0xe7fe)
  (cls.root / "app.bin").write_bytes(app)
  with socket.socket() as reserve:
   reserve.bind(("127.0.0.1", 0))
   cls.port = reserve.getsockname()[1]
  cls.err=(cls.root/'stderr.log').open('w')
  try:
   cls.qtest_args = [BINARY, '-L', str(cls.root), '-bios', str(cls.root / 'nor.bin'),
                     '-accel', 'qtest', '-M', 'wp1-startup-probe', '-kernel', str(cls.root / 'app.bin'),
                     '-display', 'none', '-serial', 'none', '-monitor', 'none', '-qtest', 'stdio']
   cls.p=subprocess.Popen(cls.qtest_args + ['-qtest-log', str(cls.root / 'qtest.log'),
                                            '-qmp', f'tcp:127.0.0.1:{cls.port},server=on,wait=off'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=cls.err,text=True)
  except BaseException:
   cls.err.close();cls.storage.cleanup();raise
  cls.responses=queue.Queue()
  def consume():
   for line in cls.p.stdout:cls.responses.put(line)
   cls.responses.put(None)
  cls.reader=threading.Thread(target=consume,daemon=True)
  cls.reader.start()
 @classmethod
 def tearDownClass(cls):
  cls.p.terminate();cls.p.wait(timeout=10);cls.p.stdin.close();cls.reader.join(timeout=2);cls.p.stdout.close();cls.err.close();cls.storage.cleanup()
 def cmd(self,s):
  self.p.stdin.write(s+'\n');self.p.stdin.flush()
  try:line=self.responses.get(timeout=5)
  except queue.Empty:self.fail('QTest response timed out')
  if line is None:
   self.err.flush()
   self.fail('QEMU exited: '+(self.root/'stderr.log').read_text(errors='replace'))
  answer=line.strip()
  self.assertTrue(answer.startswith('OK'),(s,answer))
  return answer.split()[1:]
 def mic_input(self, value=None, expect_error=False):
  for _ in range(100):
   try:
    monitor = socket.create_connection(("127.0.0.1", self.port), timeout=1)
    break
   except OSError:
    time.sleep(0.02)
  else:
   self.fail("QMP connection failed")
  with monitor, monitor.makefile("rwb") as stream:
   def request(name, args):
    stream.write((json.dumps({"execute": name, "arguments": args}) + "\n").encode())
    stream.flush()
    while True:
     response = json.loads(stream.readline())
     if "return" in response or "error" in response:
      return response

   self.assertIn("QMP", json.loads(stream.readline()))
   self.assertIn("return", request("qmp_capabilities", {}))
   args = {"path": "/machine", "property": "mic-amplitude"}
   if value is not None:
    args["value"] = value
   response = request("qom-get" if value is None else "qom-set", args)
   self.assertIn("error" if expect_error else "return", response)
   return response.get("return")
 def write(self,a,v):self.cmd(f'writel {a:#x} {v:#x}')
 def read(self,a):return int(self.cmd(f'readl {a:#x}')[0],0)
 def step(self,n):self.cmd(f'clock_step {n}')
 def setUp(self):
  self.write(0x4000c140,1);self.write(0x4000c144,0xffffffff);self.write(0x4000c140,0x824)
 def test_continuous_timer_late_compare_and_wrap(self):
  base=0x4000c160
  self.write(base,1);self.write(0x4000104c,0)
  self.write(base+4,0xffffffff);self.write(base,0xe22)
  self.step(1000000)
  count=self.read(base+8)
  self.write(base+4,(count-32)&0xffffffff)
  self.assertEqual(self.read(base)&1,0)
  self.step(1)
  self.assertEqual(self.read(base)&1,1)
  self.write(base,0xe23)
  count=self.read(base+8)
  self.write(base+4,(count+3200)&0xffffffff)
  self.step(50000);self.assertEqual(self.read(base)&1,0)
  self.step(50001);self.assertEqual(self.read(base)&1,1)
  self.write(base,0xe23)
  count=self.read(base+8)
  ticks=(0xfffff000-count)&0xffffffff
  self.step((ticks*1000000000+31999999)//32000000)
  self.write(base,0xe23)
  count=self.read(base+8)
  self.assertGreater(count,0xffffe000)
  self.write(base+4,(count+8192)&0xffffffff)
  self.step(128000);self.assertEqual(self.read(base)&1,0)
  self.step(128001);self.assertEqual(self.read(base)&1,1)
  self.assertLess(self.read(base+8),16384)
  self.write(base,1)
 def test_dsp_pending_ack_does_not_raise_event(self):
  self.assertEqual(self.read(0x40003014),0)
  self.write(0x40003014,3)
  self.assertEqual(self.read(0x40003014),0)
 def test_dsp_memory_windows(self):
  windows=[(0x01140000,0x4000),(0x01100000,0x18000),(0x01040000,0x28000),(0x0106c000,0x4000)]
  for i,(base,length) in enumerate(windows):
   self.write(base,0xaabb0000+i);self.write(base+length-4,0xccdd0000+i)
  for i,(base,length) in enumerate(windows):
   self.assertEqual(self.read(base),0xaabb0000+i)
   self.assertEqual(self.read(base+length-4),0xccdd0000+i)
 def test_optical_fifo_gpio_edge(self):
  base=0x4008c000;task=base+0x1c0;buf=0x01068044
  def transfer(ctl,n):
   for address,value in [(base+0x14,0xffffffff),(task+8,buf),(task+12,n),(task+4,1),(task,ctl)]:self.write(address,value)
  self.cmd(f'writeb {buf:#x} 0x5a');transfer(0x80013b66,1)
  self.write(0x40068100,0x02100000);self.write(0x40068244,0x80000000)
  for offset,value in enumerate([0xc3,4,0,3,3,0x1f]):self.cmd(f'writeb {buf+offset:#x} {value}')
  transfer(0x80061066,6);self.step(161000000)
  self.assertTrue(self.read(0x40068234)&0x80000000)
  self.assertTrue(self.read(0x40068244)&0x80000000)
  self.write(0x40068244,0x80000000);self.step(1000000)
  self.assertFalse(self.read(0x40068244)&0x80000000)
  transfer(0x80010267,1)
  self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0)&4,4)
  self.cmd(f'writeb {buf:#x} 0');transfer(0x80011066,1);self.step(1000000)
  self.assertFalse(self.read(0x40068234)&0x80000000)
  self.write(0x40068100,0)
 def dac_setup(self, rate=32000):
  self.write(0x4005c004,0)
  self.write(0x40001098,0x01000001 if rate==32000 else 0x01000003)
  self.write(0x4005c000,0x20177 if rate==32000 else (0x201bb if rate==16000 else 0x2018b))
  self.write(0x4005c004,0x7393)
  self.write(0x4005c018,0xf0000)
  self.write(0x4005c01c,480);self.write(0x4005c020,496)
  self.write(0x4005c038,0);self.write(0x4005c038,0x30000)
 def dac_submit(self, samples, control=0x00108b00):
  base=0x4001c900
  for offset,value in [(4,0),(0,control),(8,0x18004000),(24,samples*2),(4,1)]:self.write(base+offset,value)
 def test_dac_half_full_reload_and_stop(self):
  self.dac_setup()
  base=0x4001c900;pending=0x4001c000;mask=(1<<8)|(1<<24)
  self.write(pending,mask);self.dac_submit(1024)
  self.step(1);self.assertEqual(self.read(pending)&mask,1<<24)
  self.step(1);self.assertEqual(self.read(pending)&mask,mask)
  self.assertEqual(self.read(base+4),0)
  self.assertEqual(self.read(0x4005c018)&0xfff,1024)
  self.step(16999998)
  self.assertEqual(self.read(0x4005c038)&0xffff,544)
  self.assertTrue(self.read(0x4005c018)&(1<<17))
  self.write(0x4005c018,1<<17)
  self.assertFalse(self.read(0x4005c018)&(1<<17))
  self.write(0x4005c004,0);self.step(10000000)
  self.assertEqual(self.read(0x4005c038)&0xffff,544)
 def test_dac_digital_stop_and_resume(self):
  self.dac_setup();self.dac_submit(1024);self.step(10000000)
  self.assertEqual(self.read(0x4005c038)&0xffff,320)
  self.write(0x4005c000,0x20176);self.step(100000000)
  self.assertEqual(self.read(0x4005c038)&0xffff,320)
  self.assertEqual(self.read(0x4005c018)&0xfff,1344)
  self.write(0x4005c000,0x20177);self.step(999999)
  self.assertEqual(self.read(0x4005c038)&0xffff,320)
  self.step(1)
  self.assertEqual(self.read(0x4005c038)&0xffff,352)
  self.write(0x4005c004,0)
 def test_dac_capacity_wait_and_cancel(self):
  self.dac_setup();self.dac_submit(2048);self.step(2)
  self.assertEqual(self.read(0x4005c018)&0xfff,0)
  self.assertTrue(self.read(0x4005c018)&(1<<18))
  self.dac_submit(1024)
  self.assertEqual(self.read(0x4001c904),1)
  self.write(0x4001c904,0)
  self.step(64000000)
  self.assertEqual(self.read(0x4005c018)&0xfff,2048)
  self.assertEqual(self.read(0x4005c038)&0xffff,2048)
  self.assertEqual(self.read(0x4001c904),0)
 def test_dac_reload_fills_capacity_then_stops(self):
  self.dac_setup();self.write(0x4001c000,(1<<8)|(1<<24))
  self.dac_submit(1024,0x00148b00);self.step(4)
  self.assertEqual(self.read(0x4001c904),1)
  self.assertEqual(self.read(0x4005c018)&0xfff,0)
  self.assertEqual(self.read(0x4001c000)&((1<<8)|(1<<24)),(1<<8)|(1<<24))
  self.write(0x4001c904,0);self.step(64000000)
  self.assertEqual(self.read(0x4001c904),0)
  self.assertEqual(self.read(0x4005c038)&0xffff,2048)
  self.assertEqual(self.read(0x4005c018)&0xfff,2048)
  self.write(0x4005c004,0)
 def test_dac_rates_and_counter_overflow(self):
  for rate in (16000,32000,48000):
   self.dac_setup(rate);self.dac_submit(1024);self.step(10000000)
   self.assertEqual(self.read(0x4005c038)&0xffff,rate//100)
   self.write(0x4005c004,0)
  self.dac_setup()
  for _ in range(64):
   self.dac_submit(1024);self.step(32000000)
  self.assertEqual(self.read(0x4005c038)&0x7ffff,0x70000)
  self.write(0x4005c038,0x70000)
  self.assertEqual(self.read(0x4005c038)&0x7ffff,0x30000)
  self.write(0x4005c004,0)
 def test_microphone_dma_lifecycle(self):
  base = 0x4001c800
  pending = 0x4001c000
  half, full = 1 << 23, 1 << 7
  mask = half | full
  dst = 0x18030000

  def start(control, destination=dst, length=1024):
   for offset, value in [(0, control), (8, 0), (16, destination), (24, length), (4, 1)]:
    self.write(base + offset, value)

  for address, value in [(0x4000109c, 0x01e0a001), (0x4005c100, 0x11000),
                         (0x4005c114, 0x2093), (pending, mask),
                         (pending+4, mask), (dst, 0xaaaaaaaa), (dst+512, 0xbbbbbbbb)]:
   self.write(address, value)
  self.assertEqual(self.mic_input(), 0)
  start(0x0010008b)
  self.step(8000000)
  self.step(8000000)
  self.assertEqual((self.read(dst), self.read(dst+512)), (0, 0))
  self.write(pending, mask)
  self.mic_input(2048)
  self.mic_input(-1, expect_error=True)
  self.mic_input(32768, expect_error=True)
  self.assertEqual(self.mic_input(), 2048)
  self.write(dst, 0xaaaaaaaa)
  self.write(dst+512, 0xbbbbbbbb)
  start(0x0014008b)
  self.step(7999999)
  self.assertEqual((self.read(pending) & mask, self.read(dst)), (0, 0xaaaaaaaa))
  self.step(1)
  self.assertEqual((self.read(pending) & mask, self.read(base+28)), (half, 512))
  self.assertEqual(self.read(dst), 0xf900f800)
  self.assertEqual(self.read(dst+32) & 0xffff, 0x0800)
  self.assertEqual(self.read(dst+512), 0xbbbbbbbb)
  self.write(pending, half)
  self.assertEqual(self.read(pending) & mask, 0)
  self.step(8000000)
  self.assertEqual((self.read(pending) & mask, self.read(base+28)), (full, 1024))
  self.assertEqual(self.read(dst+512), 0xf900f800)
  self.write(pending, full)
  self.write(base+4, 0)
  self.step(16000000)
  self.assertEqual((self.read(pending) & mask, self.read(base+4)), (0, 0))

  start(0x0014008b)
  self.step(8000000)
  self.write(pending, half)
  self.write(base+4, 0)
  self.write(dst+512, 0xcccccccc)
  self.step(16000000)
  self.assertEqual((self.read(pending) & mask, self.read(dst+512)), (0, 0xcccccccc))

  start(0x0014008b)
  self.write(0x4005c114, 0x2092)
  self.write(dst, 0xdddddddd)
  self.step(16000000)
  self.assertEqual((self.read(pending) & mask, self.read(base+4), self.read(dst)),
                   (0, 0, 0xdddddddd))

  self.write(0x4005c114, 0x2093)
  max_dst = 0x187ff000
  start(0x0010008b, max_dst, 4096)
  self.step(32000000)
  self.assertEqual((self.read(pending) & mask, self.read(base+28)), (half, 2048))
  self.step(32000000)
  self.assertEqual((self.read(pending) & mask, self.read(base+4), self.read(base+28)), (mask, 0, 0))
  self.assertEqual(self.read(max_dst + 4092) >> 16, 0xf900)

  self.write(pending, mask)
  self.write(dst, 0x12345678)
  self.dac_setup()
  for offset, value in [(0, 0x00108b00), (8, dst), (16, 0x4005c00c), (24, 4), (4, 1)]:
   self.write(base + offset, value)
  self.step(100000)
  self.assertEqual((self.read(pending) & mask, self.read(dst)), (mask, 0x12345678))
  self.write(pending, mask)
  self.write(pending+4, 0)
  self.write(0x4005c114, 0)
  self.mic_input(0)

 def test_microphone_dma_rejects_unsupported_configurations(self):
  for clock, fifo, destination, length in [
   (0x01e0a002, 0x2093, 0x18030000, 1024),
   (0x01e0a001, 0x2092, 0x18030000, 1024),
   (0x01e0a001, 0x2093, 0x187ff002, 4096),
   (0x01e0a001, 0x2093, 0x18030000, 4100),
   (0x01e0a001, 0x2093, 0x18030000, 1023),
  ]:
   with self.subTest(clock=clock, fifo=fifo, destination=destination, length=length):
    registers = [(0x4000109c, clock), (0x4005c100, 0x11000), (0x4005c114, fifo),
                 (0x4001c800, 0x0014008b), (0x4001c808, 0),
                 (0x4001c810, destination), (0x4001c818, length), (0x4001c804, 1)]
    request = "".join(f"writel {address:#x} {value:#x}\n" for address, value in registers)
    result = subprocess.run(self.qtest_args, input=request, capture_output=True, text=True, timeout=8)
    self.assertIn("Unsupported WP1 microphone DMA configuration", result.stderr)

 def test_pmu_counter_and_pending(self):
  self.write(0x40004118,0);before=self.read(0x40004118)&0x3ffffff
  self.step(250000000);self.assertEqual(self.read(0x40004118)&0x3ffffff,before)
  self.write(0x40004118,1<<26);self.write(0x40004010,1<<12)
  for _ in range(125):self.step(1000000);self.read(0x40004118)
  self.assertEqual(self.read(0x40004118), (1<<26)|((before+1)&0x3ffffff))
  self.assertEqual(self.read(0x40004010)&(1<<12),1<<12)
  self.write(0x40004010,1<<12);self.assertEqual(self.read(0x40004010)&(1<<12),0)
  self.write(0x40004118,0)
 def test_de_a4_little_endian(self):
  b=0x4006c000
  for off,val in [(0,0x4cb04200),(0x10,3),(0x100,0),(0x104,3),
    (0x108,0x18001000),(0x10c,8),(0x200,0),(0x204,3),
    (0x208,0x18002000),(0x20c,2),(0x300,0x800000ff),
    (0x304,0),(0x308,3),(0x31c,0x18003000),(0x320,8),
    (0x330,0x01ffffff),(0x334,0x00100403)]:self.write(b+off,val)
  self.write(0x18001000,0);self.write(0x18001004,0)
  self.write(0x18002000,0x5af0);self.write(b+0x20,1)
  self.assertEqual(self.read(0x18003000),0xffff0000)
  self.assertNotEqual(self.read(0x18003004)&65535,self.read(0x18003004)>>16)
 def test_stk_identity_range_and_reload(self):
  base=0x40088000;task=base+0x1c0;buf=0x01068044
  def transfer(ctl,n,reload=False):
   self.write(base+0x14,0xffffffff)
   self.write(task+8,buf);self.write(task+12,n);self.write(task+4,3 if reload else 1);self.write(task,ctl)
  transfer(0x8001003f,1)
  self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0),0x23)
  self.assertEqual(self.read(base+0x14)&0x808,8)
  self.cmd(f'writeb {buf:#x} 5');transfer(0x80010f3e,1)
  self.write(buf+4,0xdeadbeef)
  transfer(0x8006023f,12,True)
  self.assertEqual(self.read(task+16),6)
  self.assertEqual(self.read(base+0x14)&0x88,0x80)
  self.assertEqual(self.read(buf),0)
  self.assertEqual(self.read(buf+4)&65535,0x2000)
  self.write(base+0x14,0xffffffff);self.write(task,0x8006023f)
  self.assertEqual(self.read(task+16),0)
  self.assertEqual(self.read(base+0x14)&0x88,8)
  self.write(base+0x14,0xffffffff);self.write(task,0x8006023f)
  self.assertEqual(self.read(task+16),6)
  self.assertEqual(self.read(base+0x14)&0x88,0x80)
  self.write(task+4,0)
 def test_stk_out_of_bounds_dma_nacks(self):
  base=0x40088000;task=base+0x1c0
  self.write(base+0x14,0xffffffff)
  self.write(task+8,0x0106bfff);self.write(task+12,6);self.write(task+4,1);self.write(task,0x8006023f)
  self.assertEqual(self.read(base+0x14)&0x808,0x800)
  self.assertEqual(self.read(task+16),6)
 def test_vc9202_identity_configuration_reset(self):
  base=0x4008c000;task=base+0x1c0;buf=0x01068044
  def transfer(reg,n,reading=True):
   self.write(base+0x14,0xffffffff)
   self.write(task+8,buf);self.write(task+12,n);self.write(task+4,1)
   self.write(task,0x80000066 | int(reading) | (reg<<8) | (n<<16))
   return self.read(base+0x14)
  self.assertEqual(transfer(0,1)&0x808,8)
  self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0),0x21)
  self.cmd(f'writeb {buf:#x} 0x81');self.assertEqual(transfer(0x10,1,False)&0x808,8)
  transfer(0x10,1);self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0),0x81)
  self.cmd(f'writeb {buf:#x} 0x5a');transfer(0x3b,1,False)
  transfer(0x10,1);self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0),0)
  transfer(3,1);self.assertEqual(int(self.cmd(f'readb {buf:#x}')[0],0),0x80)
  self.assertEqual(transfer(0x40,1)&0x808,0x800)
  self.assertEqual(transfer(0x80,2)&0x808,8)
  self.assertEqual(int(self.cmd(f'readw {buf:#x}')[0],0),0)
  self.assertEqual(transfer(0xff,2)&0x808,0x800)
 def test_vc9202_oscillator(self):
  base=0x4008c000;task=base+0x1c0;buf=0x01068044
  def ticks():
   self.write(task+8,buf);self.write(task+12,4);self.write(task+4,1);self.write(task,0x80040767)
   raw=self.read(buf).to_bytes(4,'little')
   self.assertEqual(raw[:2],raw[2:])
   return int.from_bytes(raw[:2],'big')
  before=ticks();self.step(1000000)
  self.assertEqual((ticks()-before)&65535,20)
 def test_gpio_atomic(self):
  self.write(0x40068200,0);self.write(0x40068210,0x42)
  self.assertEqual(self.read(0x40068200),0x42)
  self.write(0x40068220,2);self.assertEqual(self.read(0x40068200),0x40)
 def test_timer_up(self):
  self.write(0x4000c100,1);self.write(0x4000c104,32000);self.write(0x4000c100,0xe22)
  self.step(500000);self.assertEqual(self.read(0x4000c108),16000)
  self.assertEqual(self.read(0x4000c100)&1,0)
  self.step(500000);self.assertEqual(self.read(0x4000c100)&1,1)
  self.write(0x4000c100,0xe23);self.assertEqual(self.read(0x4000c100)&1,0)
 def test_timer_down(self):
  self.write(0x4000c120,1);self.write(0x4000c124,32000);self.write(0x4000c120,0x22)
  self.step(500000);self.assertEqual(self.read(0x4000c128),16000)
  self.step(500000);self.assertEqual(self.read(0x4000c128),0)
  self.assertEqual(self.read(0x4000c120)&33,1)
 def test_adc_completion(self):
  self.write(0x40004200,2);self.write(0x40004208,2)
  self.assertEqual(self.read(0x40004208)&2,0)
  self.step(1000000);self.assertEqual(self.read(0x40004208)&2,2)
  self.assertEqual(self.read(0x40004214),4100*1024//300)
 def test_calibration(self):
  self.write(0x40000168,32<<8|1)
  self.assertEqual(self.read(0x40000168)&16,0)
  self.step(1000000);self.assertEqual(self.read(0x40000168)&16,16)
  self.assertEqual(self.read(0x4000016c),32*32000000//32768)
 def test_charger_absent(self):
  self.assertEqual(self.read(0x40004010)&1,0)
  self.write(0x40004010,1);self.assertEqual(self.read(0x40004010)&1,0)
 def test_spi_program(self):
  def transaction(data):
   self.write(0x40028000,8);self.write(0x40028000,0)
   for byte in data:self.write(0x40028008,byte)
   self.write(0x40028000,8)
  addr=0x1f000
  self.write(0x20000000+addr,0xffffffff)
  transaction([2,1,0xf0,0,0x12])
  self.assertEqual(self.read(0x20000000+addr),0xffffffff)
  transaction([6]);transaction([2,1,0xf0,0,0x12,0x34])
  self.assertEqual(self.read(0x20000000+addr),0xffff3412)
  transaction([6]);transaction([2,1,0xf0,0,0xff,0x04])
  self.assertEqual(self.read(0x20000000+addr),0xffff0412)
  self.write(0x40028000,0);self.write(0x40028008,5)
  self.assertEqual(self.read(0x4002800c)&2,0)
  self.write(0x40028000,8)
 def test_spi_native_four_byte_commands(self):
  def transaction(command, address=(), payload=()):
   self.write(0x40028000,0)
   for byte in (command,*address,*payload):self.write(0x40028008,byte)
   self.write(0x40028000,8)
  region=0x21204000
  neighbor=region+0x1000
  self.write(region,0xffffffff)
  self.write(region+0xfc,0xffffffff)
  self.write(neighbor,0)
  transaction(0x12,(1,0x20,0x40,0xff),(0x5a,0xa5))
  self.assertEqual(self.read(region),0xffffffff)
  self.assertEqual(self.read(region+0xfc),0xffffffff)
  transaction(6);transaction(0x12,(1,0x20,0x40,0xff),(0x5a,0xa5))
  self.assertEqual(self.read(region),0xffffffa5)
  self.assertEqual(self.read(region+0xfc),0x5affffff)
  transaction(0x21,(1,0x20,0x40,0x80))
  self.assertEqual(self.read(region),0xffffffa5)
  transaction(6);transaction(0x21,(1,0x20,0x40,0x80))
  self.assertEqual(self.read(region),0xffffffff)
  self.assertEqual(self.read(region+0xfc),0xffffffff)
  self.assertEqual(self.read(neighbor),0)
 def test_usb_phy_widths(self):
  self.cmd('writeb 0x40050423 0xc0')
  self.assertEqual(int(self.cmd('readb 0x40050423')[0],0),0xc0)
  self.assertEqual(self.read(0x40050422)&1,0)
  self.cmd('writew 0x40050421 0xabcd')
  self.assertEqual(int(self.cmd('readw 0x40050421')[0],0),0xcd)
  self.cmd('writew 0x4005042e 0x1234')
  self.assertEqual(int(self.cmd('readw 0x4005042e')[0],0),0x1234)
 def test_dac_counter_controls(self):
  self.write(0x4005c038,0)
  self.write(0x4005c038,0x70000)
  self.assertEqual(self.read(0x4005c038),0x30000)
  self.write(0x4005c038,0)
  self.assertEqual(self.read(0x4005c038),0)
 def test_rtc_frequent_reads(self):
  self.write(0x4000c000,0)
  self.write(0x4000c014,0);self.write(0x4000c018,0)
  self.write(0x4000c01c,(26<<16)|(12<<8)|9)
  self.write(0x4000c000,16)
  for _ in range(20):
   self.step(1000000);self.read(0x4000c014)
  self.assertEqual(self.read(0x4000c014),2)
 def test_psram_alias(self):
  self.write(0x18001000,0x12345678)
  self.assertEqual(self.read(0x1c001000),0x12345678)
  self.write(0x1c001000,0x87654321)
  self.assertEqual(self.read(0x18001000),0x87654321)
 def test_de_coverage_halfword_and_padding(self):
  b=0x4006c000
  for off in range(0,0x340,4):self.write(b+off,0)
  self.write(0x18001000,0x001f001f)
  self.write(0x18002000,0xf800aaaa);self.write(0x18002004,0xbbbbf800)
  self.write(0x18003000,0);self.write(0x18003004,0xdeadbeef)
  for off,val in [(0,0x0c104202),(0x10,1),(0x104,1),(0x108,0x18001000),(0x10c,8),
   (0x204,1),(0x208,0x18002000),(0x20c,8),(0x300,0x800000ff),(0x308,1),
   (0x31c,0x1c003000),(0x320,8)]:self.write(b+off,val)
  self.write(b+0x20,1)
  self.assertEqual(self.read(0x18003000),0xf800f800)
  self.assertEqual(self.read(0x18003004),0xdeadbeef)
  self.assertEqual(self.read(b+0x30c)&0x40000000,0x40000000)
  self.write(b+0x30c,0x40000000)
  self.assertEqual(self.read(b+0x30c)&0x40000000,0)
 def test_adc_current_and_ntc(self):
  self.write(0x40004200,0x41);self.write(0x40004208,0x41)
  self.step(1000000)
  self.assertEqual(self.read(0x40004208)&0x41,0x41)
  self.assertEqual(self.read(0x40004210),0)
  self.assertEqual(self.read(0x40004228),6000)
  self.write(0x40004200,0)
 def test_adc_temperature(self):
  self.write(0x40004200,8);self.write(0x40004208,8)
  self.step(1000000)
  self.assertEqual(self.read(0x40004208)&8,8)
  self.assertEqual(self.read(0x4000421c),(4532-250)*1024//1751)
  self.write(0x40004200,0)
 def test_i2c_identity_and_absent_slave(self):
  b=0x40048000
  self.write(b+0x1c,6)
  for v in (0x2a,0xa7,0x2b):self.write(b+0x10,v)
  self.write(b+0x24,4);self.write(b+0x18,0x8f35)
  self.assertEqual(self.read(b+0x20)&6,0)
  self.assertEqual([self.read(b+0x14) for _ in range(4)],[0xb7,0x11,3,0])
  self.assertEqual(self.read(b+0x20)&4,4)
  self.write(b+0x1c,6);self.write(b+0x10,0x5c)
  self.write(b+0x24,1);self.write(b+0x18,0x8f03)
  self.assertEqual(self.read(b+0x20)&2,2)
 def test_ppi_timer_routing_gate(self):
  self.write(0x4000c160,1);self.write(0x4000c164,32000)
  self.write(0x40090010,0x80001103);self.write(0x40090000,0)
  self.write(0x40088014,0xffffffff);self.write(0x4008814c,12)
  self.write(0x4000c160,0x24);self.step(1000000)
  self.assertEqual(self.read(0x40088014)&0x200,0)
  self.write(0x40090000,8);self.step(1000000)
  self.assertEqual(self.read(0x40090008)&8,8)
  self.assertEqual(self.read(0x40088014)&0x200,0x200)
  self.assertEqual(self.read(0x40088150),12)
  self.write(0x40090008,8);self.assertEqual(self.read(0x40090008)&8,0)
  self.write(0x40090000,0);self.write(0x4000c160,1)
 def test_de_copy_halfword_stride(self):
  b=0x4006c000
  for off in range(0,0x340,4):self.write(b+off,0)
  self.write(0x18001000,0x1234aaaa);self.write(0x18001004,0xbbbb5678)
  self.write(0x18001008,0x9abcaaaa);self.write(0x1800100c,0xbbbbdef0)
  self.write(0x18003004,0xfeedface);self.write(0x1800300c,0xfeedface)
  for off,val in [(0,0x00104201),(0x10,0x10001),(0x104,0x10001),
   (0x108,0x18001000),(0x10c,8),(0x31c,0x18003000),(0x320,8)]:self.write(b+off,val)
  self.write(b+0x20,1)
  self.assertEqual(self.read(0x18003000),0x56781234)
  self.assertEqual(self.read(0x18003008),0xdef09abc)
  self.assertEqual(self.read(0x18003004),0xfeedface)
  self.assertEqual(self.read(0x1800300c),0xfeedface)






 def test_lcd_qspi_transfer_setup_registers(self):
  for offset,value in ((0x28,410*502-1),(0x38,0x32002c00),(0x40,((502-1)<<16)|(410-1))):
   self.cmd(f'writel {0x40064000+offset:#x} {value:#x}')
   self.assertEqual(int(self.cmd(f'readl {0x40064000+offset:#x}')[0],0),value)

 def test_memory_dma_multichunk_copy_and_completion(self):
  base=0x4001c800;src=0x010072e0;dst=0x1c3f1000;size=34440
  self.write(src,0x12345678);self.write(src+4096,0xaabbccdd);self.write(src+size-4,0xfeedface)
  self.write(dst+size,0xcafebabe)
  for off,val in ((0,0),(8,src),(16,dst),(24,size),(4,1)):self.write(base+off,val)
  self.step(1)
  self.assertEqual(self.read(dst),0x12345678)
  self.assertEqual(self.read(dst+4096),0xaabbccdd)
  self.assertEqual(self.read(dst+size-4),0xfeedface)
  self.assertEqual(self.read(dst+size),0xcafebabe)
  self.assertEqual(self.read(base+4)&1,0)
  self.assertEqual(self.read(base+28),0)
  self.assertTrue(self.read(0x4001c000)&(1<<7))
if __name__=='__main__':unittest.main(verbosity=2)
