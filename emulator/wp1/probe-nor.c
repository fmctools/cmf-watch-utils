#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define NOR ((volatile unsigned char *)0x20000000)
#define NOR_SIZE 0x2000000u
static void stop(void) { *(volatile uint32_t *)0x400ffff0=0x524f4d; for (;;) {} }
unsigned wp1_nor_id(void *s) { (void)s; return 0x1940ef; }
unsigned wp1_nor_status(void *s,unsigned char cmd) {
 (void)s; unsigned i=cmd==5?0:cmd==0x35?1:cmd==0x15?2:3;
 if(i==3)stop(); return NOR[NOR_SIZE+i];
}
void wp1_nor_write_status(void *s,unsigned char cmd,unsigned char *p,int n) {
 (void)s;unsigned i=cmd==1?0:cmd==0x31?1:cmd==0x11?2:3;
 if(i==3||n<0||n>3-(int)i)stop();while(n--)NOR[NOR_SIZE+i++]=*p++;
}
int wp1_nor_read(void *s,unsigned addr,void *buf,int n) {
 (void)s;if(n<0||addr>NOR_SIZE||(unsigned)n>NOR_SIZE-addr)return -22;
 memcpy(buf,(const void *)(NOR+addr),n);return 0;
}
int wp1_nor_write(void *s,unsigned addr,const void *buf,int n) {
 (void)s;const unsigned char *p=buf;
 if(n<0||addr>NOR_SIZE||(unsigned)n>NOR_SIZE-addr)return -22;
 for(int i=0;i<n;i++)NOR[addr+i]&=p[i];return 0;
}
int wp1_nor_erase(void *s,unsigned addr,int n) {
 (void)s;if(n<0||(addr&4095)||(n&4095)||addr>NOR_SIZE||(unsigned)n>NOR_SIZE-addr)return -22;
 memset((void *)(NOR+addr),255,n);return 0;
}
void wp1_nor_reset(void *s) {(void)s;}
void wp1_nor_command(void *s,unsigned char cmd) {
 (void)s;if(cmd==0x75||cmd==0x7a||cmd==6||cmd==4||cmd==0xb9||cmd==0xab)return;stop();
}
void wp1_rom_unsupported(void) {stop();}

/* Stock SRAM 01000ea6 invokes direct ROM 0x3759 with command in r0. */
void wp1_nor_direct_command(unsigned cmd) {
 volatile uint32_t *spi = (volatile uint32_t *)0x40028000;
 unsigned ctl = spi[0];
 spi[0] = ctl | 8; spi[0] = ctl & ~8u;
 spi[2] = cmd; spi[0] = ctl | 8;
}
