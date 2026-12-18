/* Layer format 3 of the display engine: ARGB8888 and, with is_6666, the 3-byte ARGB6666 of the stock emoji font. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MIN(a,b) ((a) < (b) ? (a) : (b))
#define MEMTXATTRS_UNSPECIFIED 0
#define MEMTX_OK 0
static int address_space_memory;
static uint8_t memory[32];
static uint32_t ldl_le_p(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static uint16_t lduw_le_p(const uint8_t *p) { return p[0] | p[1] << 8; }
static uint16_t bswap16(uint16_t v) { return v << 8 | v >> 8; }
static int address_space_read(int *s, uint64_t a, int attrs, void *p, unsigned n) {
    (void)s; (void)attrs;
    if (a < 0x18000000 || a + n > 0x18000020) return 1;
    memcpy(p, memory + a - 0x18000000, n); return 0;
}
#include "../hw/wp2_de.h"

static void row(uint32_t ctl, unsigned width, const uint16_t *expected) {
    uint32_t r[0x400] = {0}, palette[256] = {0};
    uint16_t px[4] = {0x001f, 0x001f, 0x001f, 0x001f};  /* blue below */
    Wp2DeLayer layer;
    r[0] = ctl | 1u << 20 | 3u << 15 | 1u << 14;  /* layer 0 on, format 3, no byte swap */
    r[0x40] = 0; r[0x41] = width - 1; r[0x42] = 0x18000000; r[0x43] = 16;
    assert(wp2_de_layer(&layer, r, 0));
    assert(wp2_de_row(&layer, 0, 4, 255, palette, px));
    for (unsigned x = 0; x < width; x++) assert(px[x] == expected[x]);
}

int main(void) {
    /* ARGB6666: opaque red, transparent white, half-transparent green */
    const uint32_t argb6666[] = {63u << 18 | 63u << 12, 63u << 12 | 63u << 6 | 63, 32u << 18 | 63u << 6};
    for (unsigned i = 0; i < ARRAY_SIZE(argb6666); i++) {
        memory[3 * i] = argb6666[i]; memory[3 * i + 1] = argb6666[i] >> 8; memory[3 * i + 2] = argb6666[i] >> 16;
    }
    row(1u << 19, 3, (const uint16_t[]) {0xf800, 0x001f, 0x040f});
    /* ARGB8888: opaque green, transparent red */
    const uint32_t argb8888[] = {0xff00ff00, 0x00ff0000};
    memcpy(memory, argb8888, sizeof(argb8888));
    row(0, 2, (const uint16_t[]) {0x07e0, 0x001f});
    return 0;
}
