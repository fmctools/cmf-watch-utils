"""Firmware-free regression checks for the evidence-limited VC9202 model."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class VC9202ModelTest(unittest.TestCase):
    def test_register_fifo_clock_and_contact_contract(self):
        cc = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
        fallback = Path(r'D:\upitest\qemu-wp2\tools\msys64\ucrt64\bin\gcc.exe')
        if not cc and fallback.exists():
            cc = str(fallback)
        if not cc:
            self.skipTest('A host C compiler is required')
        env = os.environ.copy()
        env['PATH'] = str(Path(cc).parent) + os.pathsep + env.get('PATH', '')
        source = r'''
#include <assert.h>
#include "wp1-vc9202.h"
int main(void) {
    WP1VC9202 s, before;
    uint8_t out[128], env[3] = {16,32,48};
    uint8_t cfg[7] = {0x87,0x14,0,3,3,0x1f,3};
    wp1_vc9202_init(&s,0,false,0);
    assert(wp1_vc9202_read(&s,0,out,1,0) && out[0]==0x21);
    assert(!wp1_vc9202_read(&s,0x40,out,1,0));
    assert(wp1_vc9202_set_raw(&s,0xabc,0x123,192,env,0x4567));
    before=s;
    assert(!wp1_vc9202_set_raw(&s,4096,0,0,env,0));
    assert(memcmp(&s,&before,sizeof s)==0);
    assert(!wp1_vc9202_write(&s,0,cfg,1,0));
    assert(!wp1_vc9202_read(&s,255,out,2,0));
    out[0]=0xa5;
    assert(!wp1_vc9202_read(&s,0x0a,out,2,40000000));
    assert(!wp1_vc9202_read(&s,0x4a,out,1,40000000));
    assert(!wp1_vc9202_read(&s,0x80,out,0,40000000));
    assert(!wp1_vc9202_write(&s,0x24,cfg,2,40000000));
    assert(!wp1_vc9202_write(&s,0x10,cfg,0,40000000));
    assert(!wp1_vc9202_write(&s,0x3b,cfg,1,40000000));
    assert(out[0]==0xa5 && memcmp(&s,&before,sizeof s)==0);
    assert(wp1_vc9202_write(&s,0x10,cfg,7,0));
    wp1_vc9202_advance(&s,39999999);
    assert(s.regs[3]==0x80);
    wp1_vc9202_advance(&s,40000000);
    assert(s.regs[3]==0x84 && s.regs[0x80]==0x0a && s.regs[0x81]==0xbc);
    assert(s.regs[0x82]==1 && s.regs[0x83]==0x23);
    assert(!wp1_vc9202_irq(&s));
    wp1_vc9202_advance(&s,159999999);
    assert(!wp1_vc9202_irq(&s) && s.regs[3]==0x8c && s.regs[2]==0);
    wp1_vc9202_advance(&s,160000000);
    assert(wp1_vc9202_irq(&s) && (s.regs[2]&0x14)==0x14);
    assert(wp1_vc9202_read(&s,1,out,6,160000000));
    assert(out[5]==0x3c && s.regs[2]==0x14);
    s.clear_events_on_read=true;
    assert(wp1_vc9202_read(&s,2,out,1,160000000) && out[0]==0x14);
    assert(!wp1_vc9202_irq(&s));
    wp1_vc9202_advance(&s,1279999999);
    assert(s.regs[3]==0xfc);
    assert(wp1_vc9202_set_raw(&s,0x234,0x345,192,env,0x4567));
    wp1_vc9202_advance(&s,1280000000);
    assert(s.regs[3]==0x80); /* 32 groups of two samples wrap exactly. */
    assert(wp1_vc9202_read(&s,0xfc,out,4,1280000000));
    assert(out[0]==2 && out[1]==0x34 && out[2]==3 && out[3]==0x45);
    assert(wp1_vc9202_read(&s,0x80,out,4,1280000000));
    assert(out[0]==0x0a && out[1]==0xbc && out[2]==1 && out[3]==0x23);
    wp1_vc9202_advance(&s,4000040000000ULL);
    assert(s.regs[3]==0x84); /* Bounded work for a large time jump. */
    assert(wp1_vc9202_read(&s,0x80,out,sizeof out,4000040000000ULL));
    for (unsigned i=0; i<sizeof out; i+=4) {
        assert(out[i]==2 && out[i+1]==0x34 && out[i+2]==3 && out[i+3]==0x45);
    }
    uint8_t stop=0;
    assert(wp1_vc9202_write(&s,0x10,&stop,1,4000040000000ULL));
    wp1_vc9202_advance(&s,5000000000000ULL);
    assert(s.regs[3]==0x84 && !wp1_vc9202_irq(&s));
    uint8_t reset=0x5a;
    assert(wp1_vc9202_write(&s,0x3b,&reset,1,5000000000000ULL));
    assert(s.regs[3]==0x80 && s.regs[0x10]==0 && s.regs[2]==0);
    assert(s.ppg[0]==0x234 && s.ppg[1]==0x345 && s.clear_events_on_read);
    assert(wp1_vc9202_read(&s,4,out,3,5000000000000ULL));
    assert(out[0]==16 && out[1]==32 && out[2]==60);
    assert(wp1_vc9202_read(&s,0x4d,out,2,5000000000000ULL));
    assert(out[0]==0x45 && out[1]==0x67);
    assert(wp1_vc9202_read(&s,7,out,4,50000));
    assert(out[0]==0 && out[1]==1 && out[2]==0 && out[3]==1);
    wp1_vc9202_init(&s,0,true,0x25);
    assert(wp1_vc9202_read(&s,0x40,out,1,0) && out[0]==0x25);
    uint8_t special[21] = {0};
    special[18]=0x08;
    special[20]=0xa2;
    assert(wp1_vc9202_write(&s,0x10,special,sizeof special,0));
    assert(wp1_vc9202_read(&s,0x22,out,3,0));
    assert(out[0]==0x08 && out[1]==0 && out[2]==0xa2);
    cfg[0]=0x81; cfg[3]=0;
    assert(wp1_vc9202_set_raw(&s,100,200,0,env,0));
    assert(wp1_vc9202_write(&s,0x10,cfg,7,0));
    wp1_vc9202_advance(&s,4000000000ULL);
    assert(s.regs[3]==0x82 && s.regs[0x80]==0 && s.regs[0x81]==100);
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='wp1-vc9202-') as temp:
            path = Path(temp)
            (path/'test.c').write_text(source)
            exe = path/('test.exe' if os.name == 'nt' else 'test')
            subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-I',
                            str(ROOT/'emulator/wp1'),str(path/'test.c'),'-o',str(exe)],check=True,env=env)
            subprocess.run([str(exe)],check=True,env=env)

if __name__ == '__main__':
    unittest.main()

