#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MIN(a,b) ((a) < (b) ? (a) : (b))
#define MEMTXATTRS_UNSPECIFIED 0
#define MEMTX_OK 0
static int address_space_memory;
static __attribute__((unused)) uint32_t ldl_le_p(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static uint16_t lduw_le_p(const uint8_t *p) { return p[0] | p[1] << 8; }
static uint16_t bswap16(uint16_t v) { return v << 8 | v >> 8; }
static int address_space_read(int *s, uint64_t a, int attrs, void *p, unsigned n) {
    (void)s; (void)a; (void)attrs; (void)p; (void)n;
    assert(!"a fill layer reads no pixels");
    return 1;
}
#include "../hw/wp2_de.h"

int main(void) {
    const uint32_t on = 1u << 26 | 1u << 28 | 1u << 27;
    uint32_t r[0x400] = {0}, palette[256] = {0};
    uint16_t px[4] = {0xffff, 0xffff, 0xffff, 0xffff};
    Wp2DeLayer layer;
    r[0] = on;
    r[0x80] = 1; r[0x81] = 1; r[0x87] = 0x80000000;
    assert(wp2_de_layer(&layer, r, 1));
    assert(wp2_de_row(&layer, 0, 4, 255, palette, px));
    assert(px[0] == 0xffff && px[1] == 0x7bef && px[2] == 0x7bef && px[3] == 0xffff);
    r[0x87] = 0xffff0000;
    assert(wp2_de_layer(&layer, r, 1));
    assert(wp2_de_row(&layer, 0, 4, 255, palette, px));
    assert(px[0] == 0xffff && px[1] == 0xf800 && px[2] == 0xf800 && px[3] == 0xffff);
    assert(wp2_de_row(&layer, 0, 4, 0, palette, px));
    assert(px[1] == 0xf800);
    r[0] = on | 1;
    assert(!wp2_de_layer(&layer, r, 1));
    r[0] = on;
    r[0x81] = 466;
    assert(!wp2_de_layer(&layer, r, 1));
    return 0;
}
