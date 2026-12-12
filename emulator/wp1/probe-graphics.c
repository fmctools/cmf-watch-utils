#include <stdint.h>
/* WP1 10131c46 -> ROM 6820. Pixel strides, matching the Lark ABI.
 * RGB565 little-endian plus eight-bit alpha; no firmware changes.
 * Matches the legacy SDK fallback; physical ROM parity remains unverified. */
void wp1_blend_argb8565(void *dst, const void *src, uint16_t ds,
                      uint16_t ss, uint16_t w, uint16_t h)
{
    uint16_t *d = dst;
    const uint8_t *s = src;
    for (unsigned y = 0; y < h; y++) {
        for (unsigned x = 0; x < w; x++) {
            unsigned c = s[3*x] | (s[3*x+1] << 8), a = s[3*x+2];
            if (!a) continue;
            if (a == 255) { d[x] = c; continue; }
            unsigned b = d[x], inv = 255-a;
            unsigned red = ((c>>11)*a + (b>>11)*inv) >> 8;
            unsigned green = (((c>>5)&63)*a + ((b>>5)&63)*inv) >> 8;
            unsigned blue = ((c&31)*a + (b&31)*inv) >> 8;
            d[x] = (red<<11)|(green<<5)|blue;
        }
        d += ds; s += ss*3;
    }
}

void wp1_blend_argb8888(void *dst, const void *src, uint16_t ds,
                      uint16_t ss, uint16_t w, uint16_t h)
{
    uint16_t *d = dst;
    const uint8_t *s = src;
    for (unsigned y=0;y<h;y++) {
        for (unsigned x=0;x<w;x++) {
            unsigned a=s[4*x+3], inv=255-a, old=d[x];
            if (!a) continue;
            unsigned red=s[4*x+2], green=s[4*x+1], blue=s[4*x];
            if (a != 255) {
                red=(red*a+((old>>11)<<3)*inv)>>8;
                green=(green*a+(((old>>5)&63)<<2)*inv)>>8;
                blue=(blue*a+((old&31)<<3)*inv)>>8;
            }
            d[x]=((red>>3)<<11)|((green>>2)<<5)|(blue>>3);
        }
        d+=ds; s+=ss*4;
    }
}

extern void sw_transform_point32(int32_t *, int32_t *, int32_t, int32_t,
                                int32_t, int32_t, uint16_t, uint16_t, uint16_t, uint16_t);
extern void sw_transform_area16(int16_t *, int16_t *, int16_t *, int16_t *,
                               int16_t, int16_t, int16_t, int16_t, int16_t, int16_t,
                               uint16_t, uint16_t, uint16_t, uint16_t);
void wp1_rotate_point32(int32_t *dx, int32_t *dy, int32_t x, int32_t y,
                       int32_t px, int32_t py, uint16_t angle)
{
    sw_transform_point32(dx,dy,x,y,px,py,angle,1,1,0);
}
void wp1_rotate_area16(int16_t *dx1, int16_t *dy1, int16_t *dx2, int16_t *dy2,
                      int16_t x1, int16_t y1, int16_t x2, int16_t y2,
                      int16_t px, int16_t py, uint16_t angle)
{
    sw_transform_area16(dx1,dy1,dx2,dy2,x1,y1,x2,y2,px,py,angle,1,1,0);
}


typedef struct {
    int32_t x0, y0, dx_x, dx_y, dy_x, dy_y;
} WP1RotateConfig;

void wp1_rotate_configure(int16_t draw_x, int16_t draw_y,
                           int16_t image_x, int16_t image_y,
                           int16_t pivot_x, int16_t pivot_y,
                           uint16_t angle, WP1RotateConfig *cfg)
{
    uint16_t inverse = 3600 - angle;
    int32_t px = (int32_t)pivot_x * 65536, py = (int32_t)pivot_y * 65536;
    wp1_rotate_point32(&cfg->x0, &cfg->y0,
                       (int32_t)draw_x * 65536 + 32768,
                       (int32_t)draw_y * 65536 + 32768, px, py, inverse);
    wp1_rotate_point32(&cfg->dx_x, &cfg->dx_y, 65536, 0, 0, 0, inverse);
    wp1_rotate_point32(&cfg->dy_x, &cfg->dy_y, 0, 65536, 0, 0, inverse);
    cfg->x0 -= (int32_t)image_x * 65536 + 32768;
    cfg->y0 -= (int32_t)image_y * 65536 + 32768;
}
