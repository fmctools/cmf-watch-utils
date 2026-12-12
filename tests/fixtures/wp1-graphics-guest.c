
#include <stdint.h>
typedef void (*blend_t)(void *,const void *,uint16_t,uint16_t,uint16_t,uint16_t);
typedef int32_t (*trig_t)(uint16_t);
static void finish(const char *s) {
 while(*s) *(volatile uint32_t *)0x40038008=*s++;
 for(;;) __asm volatile("wfi");
}
void test_entry(void) {
 const uintptr_t *table=(const uintptr_t *)0x6820;
 blend_t blend=(blend_t)table[1];
 uint16_t d[3]; uint8_t pixel[4];
 for(unsigned alpha=0;alpha<256;alpha++) {
  d[0]=0;d[1]=0xdead;d[2]=0xbeef;
  pixel[0]=255;pixel[1]=255;pixel[2]=255;pixel[3]=alpha;
  blend(d,pixel,3,1,1,1);
  unsigned v=alpha==255?255:(255*alpha)>>8;
  if(d[0]!=((v>>3)<<11|(v>>2)<<5|v>>3)||d[1]!=0xdead||d[2]!=0xbeef)finish("ROM FAIL blend\n");
 }
 blend_t blend565=(blend_t)table[0];
 for(unsigned alpha=0;alpha<256;alpha++) {
  uint8_t source[3]={255,255,alpha};uint16_t output[2]={0,0xdead};
  blend565(output,source,2,1,1,1);
  unsigned red=alpha==255?31:(31*alpha)>>8,green=alpha==255?63:(63*alpha)>>8;
  if(output[0]!=(red<<11|green<<5|red)||output[1]!=0xdead)finish("ROM FAIL blend8565\n");
 }
 blend_t blend32=(blend_t)table[2];
 for(unsigned alpha=0;alpha<256;alpha++) {
  uint32_t source=(alpha<<24)|0xff8000,output[2]={0x402060a0,0xdeadbeef},expected=0;
  for(unsigned channel=0;channel<4;channel++) {
   unsigned a=(source>>(channel*8))&255,b=(0x402060a0>>(channel*8))&255;
   unsigned value=alpha==0?b:alpha==255?a:(a*alpha+b*(255-alpha))>>8;
   expected|=value<<(channel*8);
  }
  blend32(output,&source,2,1,1,1);
  if(output[0]!=expected||output[1]!=0xdeadbeef)finish("ROM FAIL blend32\n");
 }
 trig_t cosine=(trig_t)table[3],sine=(trig_t)table[4];
 if(cosine(0)!=(1<<30)||cosine(900)!=0||cosine(1800)!=-(1<<30)||cosine(3600)!=(1<<30))finish("ROM FAIL cos\n");
 if(sine(0)!=0||sine(900)!=(1<<30)||sine(1800)!=0||sine(2700)!=-(1<<30))finish("ROM FAIL sin\n");
 typedef void (*rotate_t)(int32_t *,int32_t *,int32_t,int32_t,int32_t,int32_t,uint16_t);
 rotate_t rotate=(rotate_t)table[5];
 int32_t x=0,y=0;
 rotate(&x,&y,13,20,10,20,900);
 if(x!=10||y!=23)finish("ROM FAIL rotate90\n");
 rotate(&x,&y,13,20,10,20,1800);
 if(x!=7||y!=20)finish("ROM FAIL rotate180\n");
 typedef void (*area_t)(int16_t *,int16_t *,int16_t *,int16_t *,int16_t,int16_t,int16_t,int16_t,int16_t,int16_t,uint16_t);
 area_t area=(area_t)table[6];
 int16_t box[6]={0,0,0,0,1234,2345};
 area(box,box+1,box+2,box+3,10,20,30,40,0,0,0);
 if(box[0]!=10||box[1]!=20||box[2]!=30||box[3]!=40||box[4]!=1234||box[5]!=2345)finish("ROM FAIL area\n");
 typedef void (*config_t)(int16_t,int16_t,int16_t,int16_t,int16_t,int16_t,uint16_t,int32_t *);
 config_t config=(config_t)table[7];
 int32_t matrix[8]={0,0,0,0,0,0,0x12345678,0x23456789};
 config(13,25,10,20,0,0,0,matrix);
 if(matrix[0]!=3*65536||matrix[1]!=5*65536||matrix[2]!=65536||matrix[3]||matrix[4]||matrix[5]!=65536)finish("ROM FAIL config translation\n");
 config(0,0,0,0,0,0,900,matrix);
 if(matrix[0]||matrix[1]!=-65536||matrix[2]||matrix[3]!=-65536||matrix[4]!=65536||matrix[5])finish("ROM FAIL config90\n");
 config(0,0,0,0,10,20,900,matrix);
 if(matrix[0]!=-10*65536||matrix[1]!=29*65536||matrix[6]!=0x12345678||matrix[7]!=0x23456789)finish("ROM FAIL config pivot\n");
 typedef void (*image_t)(void *,const void *,uint16_t,uint16_t,uint16_t,int16_t,int16_t,uint16_t,uint16_t,const int32_t *);
 image_t image565=(image_t)table[8],image32to16=(image_t)table[9],image32=(image_t)table[10];
 uint16_t colors[4]={0xf800,0x07e0,0x001f,0xffff},out16[6]={0,0,0xdead,0,0,0xbeef};
 config(0,0,0,0,0,0,0,matrix);
 image565(out16,colors,3,2,2,0,0,2,2,matrix);
 if(out16[0]!=colors[0]||out16[1]!=colors[1]||out16[3]!=colors[2]||out16[4]!=colors[3]||out16[2]!=0xdead||out16[5]!=0xbeef)finish("ROM FAIL image identity\n");
 matrix[0]=0;matrix[1]=65536;matrix[2]=0;matrix[3]=-65536;matrix[4]=65536;matrix[5]=0;
 image565(out16,colors,3,2,2,0,0,2,2,matrix);
 if(out16[0]!=colors[2]||out16[1]!=colors[0]||out16[3]!=colors[3]||out16[4]!=colors[1])finish("ROM FAIL image90\n");
 config(0,0,0,0,0,0,0,matrix);matrix[0]=matrix[1]=32768;
 image565(out16,colors,3,2,2,0,0,1,1,matrix);
 if(out16[0]!=0x7bef)finish("ROM FAIL interpolation\n");
 config(0,0,0,0,0,0,0,matrix);
 *(volatile uint32_t *)0x187ffffc=0xffff0000;
 image32to16(out16,(const void *)0x187ffffc,3,1,1,0,0,1,1,matrix);
 if(out16[0]!=0xf800||out16[2]!=0xdead)finish("ROM FAIL source edge\n");
 *(volatile uint32_t *)0x187ffffc=0x0000ff00;
 image32to16(out16,(const void *)0x187ffffc,3,1,1,0,0,1,1,matrix);
 if(out16[0]!=0xf800)finish("ROM FAIL transparent edge\n");
 uint32_t out32[2]={0x12345678,0xabcdef01};
 image32(out32,(const void *)0x187ffffc,2,1,1,0,0,1,1,matrix);
 if(out32[0]!=0x12345678||out32[1]!=0xabcdef01)finish("ROM FAIL argb transparent\n");
 *(volatile uint32_t *)0x187ffffc=0xffabcdef;
 image32(out32,(const void *)0x187ffffc,2,1,1,0,0,1,1,matrix);
 if(out32[0]!=0xffabcdef||out32[1]!=0xabcdef01)finish("ROM FAIL argb opaque\n");
 matrix[0]=-65536;out16[0]=0x1234;
 image565(out16,colors,3,2,2,0,0,1,1,matrix);
 if(out16[0]!=0x1234)finish("ROM FAIL clipping\n");
 finish("ROM PASS\n");
}
