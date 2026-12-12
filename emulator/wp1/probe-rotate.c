#include <stdint.h>
#include <display/sw_draw.h>

typedef struct {
    int32_t x0, y0, dx_x, dx_y, dy_x, dy_y;
} WP1RotateConfig;

static void rotate_image(void *dst, const void *src, uint16_t stride,
                         uint16_t sw, uint16_t sh, int16_t x, int16_t y,
                         uint16_t w, uint16_t h, const WP1RotateConfig *cfg,
                         unsigned format)
{
    if (!sw || !sh || w > stride) return;
    for (unsigned row = 0; row < h; row++) {
        int64_t px = cfg->x0 + (int64_t)x * cfg->dx_x + ((int64_t)y + row) * cfg->dy_x;
        int64_t py = cfg->y0 + (int64_t)x * cfg->dx_y + ((int64_t)y + row) * cfg->dy_y;
        for (unsigned col = 0; col < w; col++, px += cfg->dx_x, py += cfg->dx_y) {
            if (px < 0 || py < 0 || px > (int64_t)(sw-1)*65536 || py > (int64_t)(sh-1)*65536) continue;
            unsigned sx = px >> 16, sy = py >> 16;
            unsigned nx = sx+1 < sw ? sx+1 : sx, ny = sy+1 < sh ? sy+1 : sy;
            unsigned fx = px & 65535, fy = py & 65535, at = row*stride+col;
            if (!format) {
                const uint16_t *s = src;
                ((uint16_t *)dst)[at] = bilinear_rgb565_fast_m6(
                    s[sy*sw+sx], s[sy*sw+nx], s[ny*sw+sx], s[ny*sw+nx], fx>>10, fy>>10, 6);
            } else {
                const uint32_t *s = src;
                uint32_t color = bilinear_argb8888_fast_m8(
                    s[sy*sw+sx], s[sy*sw+nx], s[ny*sw+sx], s[ny*sw+nx], fx>>8, fy>>8, 8);
                if (format == 1) ((uint16_t *)dst)[at] = blend_argb8888_over_rgb565(((uint16_t *)dst)[at], color);
                else ((uint32_t *)dst)[at] = blend_argb8888_over_argb8888(((uint32_t *)dst)[at], color);
            }
        }
    }
}

void wp1_rotate_rgb565(void *dst, const void *src, uint16_t stride,
                       uint16_t sw, uint16_t sh, int16_t x, int16_t y,
                       uint16_t w, uint16_t h, const WP1RotateConfig *cfg)
{
    rotate_image(dst,src,stride,sw,sh,x,y,w,h,cfg,0);
}

void wp1_rotate_argb8888_to_rgb565(void *dst, const void *src, uint16_t stride,
                                  uint16_t sw, uint16_t sh, int16_t x, int16_t y,
                                  uint16_t w, uint16_t h, const WP1RotateConfig *cfg)
{
    rotate_image(dst,src,stride,sw,sh,x,y,w,h,cfg,1);
}

void wp1_rotate_argb8888(void *dst, const void *src, uint16_t stride,
                         uint16_t sw, uint16_t sh, int16_t x, int16_t y,
                         uint16_t w, uint16_t h, const WP1RotateConfig *cfg)
{
    rotate_image(dst,src,stride,sw,sh,x,y,w,h,cfg,2);
}

void wp1_blend_argb8888_over_argb8888(void *dst, const void *src,
                                     uint16_t ds, uint16_t ss, uint16_t w, uint16_t h)
{
    uint32_t *d = dst;
    const uint32_t *s = src;
    for (unsigned row = 0; row < h; row++, d += ds, s += ss)
        for (unsigned col = 0; col < w; col++)
            d[col] = blend_argb8888_over_argb8888(d[col], s[col]);
}
