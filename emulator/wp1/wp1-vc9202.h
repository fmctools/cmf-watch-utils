#ifndef WP1_VC9202_H
#define WP1_VC9202_H
/* Stock-driver-compatible subset, not a physical VC9202 specification.
 * Register/event evidence and unresolved behavior: analysis/sensor-implementation-spec.md.
 * Inputs are raw optical readings; this model never supplies HR/SpO2 results.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct WP1VC9202 {
    uint8_t regs[256];
    uint16_t ppg[2], bio;
    uint8_t ps, env[3];
    uint64_t last_ns, groups;
    uint8_t write_pos, version;
    bool version_present;
    /* Explicit experimental policy: hardware event clearing is not verified. */
    bool clear_events_on_read;
} WP1VC9202;

/* Raw contact/environment encoding agrees with the driver register decoder.
 * Callers must label values synthetic, not calibrated skin or oxygen levels. */
static inline bool wp1_vc9202_set_raw(WP1VC9202 *s, uint16_t ppg0,
                                     uint16_t ppg1, uint8_t ps,
                                     const uint8_t env[3], uint16_t bio)
{
    if (!env || ppg0 > 4095 || ppg1 > 4095) {
        return false;
    }
    s->ppg[0] = ppg0;
    s->ppg[1] = ppg1;
    s->ps = ps;
    memmove(s->env, env, sizeof(s->env));
    s->bio = bio;
    for (unsigned i = 0; i < 3; i++) {
        s->regs[4 + i] = s->env[i] & 0xf0;
        s->regs[0x41 + i] = s->env[i];
    }
    s->regs[6] |= ps >> 4;
    s->regs[0x46] = ps;
    s->regs[0x4d] = bio >> 8;
    s->regs[0x4e] = bio;
    return true;
}

static inline void wp1_vc9202_reset(WP1VC9202 *s, uint64_t now)
{
    memset(s->regs, 0, sizeof(s->regs));
    s->groups = 0;
    s->regs[0] = 0x21;
    s->regs[3] = s->write_pos = 0x80;
    s->regs[0x40] = s->version;
    s->last_ns = now;
    wp1_vc9202_set_raw(s, s->ppg[0], s->ppg[1], s->ps, s->env, s->bio);
}

static inline void wp1_vc9202_init(WP1VC9202 *s, uint64_t now,
                                  bool version_present, uint8_t version)
{
    memset(s, 0, sizeof(*s));
    s->version = version;
    s->version_present = version_present;
    wp1_vc9202_reset(s, now);
}

static inline void wp1_vc9202_put(WP1VC9202 *s, uint16_t value)
{
    s->regs[s->write_pos] = value >> 8;
    s->regs[s->write_pos + 1] = value;
    s->write_pos = 0x80 | ((s->write_pos + 2) & 0x7f);
    s->regs[3] = s->write_pos;
}

static inline void wp1_vc9202_advance(WP1VC9202 *s, uint64_t now)
{
    if (now < s->last_ns || !(s->regs[0x10] & 0x80)) {
        s->last_ns = now;
        return;
    }
    uint64_t period = (((uint32_t)s->regs[0x14] << 8) |
                       s->regs[0x15]) + 1;
    period *= 50000; /* Reference oscillator: 20 kHz, not physical calibration. */
    uint64_t count = (now - s->last_ns) / period;
    if (!count) {
        return;
    }
    s->last_ns += count * period;
    unsigned slots = !!(s->regs[0x10] & 1) + !!(s->regs[0x10] & 2);
    unsigned batch = (s->regs[0x13] & 0x3f) + 1;
    if (slots && count >= batch - s->groups % batch) {
        s->regs[2] |= 4;
    }
    unsigned ps_batch = (s->regs[0x16] & 0x3f) + 1;
    if ((s->regs[0x10] & 4) && count >= ps_batch - s->groups % ps_batch) {
        s->regs[2] |= 0x10;
    }
    s->groups += count;
    /* Retain the last ring's contents without looping over an arbitrary time jump. */
    if ((s->regs[0x13] & 0x3f) && slots && count > 64) {
        s->write_pos = 0x80 | ((s->write_pos +
                              ((count - 64) % 64) * slots * 2) & 0x7f);
        count = 64;
    } else if (!(s->regs[0x13] & 0x3f)) {
        count = 1;
    }
    if (!slots) {
        return;
    }
    while (count--) {
        if (!(s->regs[0x13] & 0x3f)) {
            s->write_pos = 0x80;
        }
        for (unsigned i = 0; i < 2; i++) {
            if (s->regs[0x10] & (1u << i)) {
                wp1_vc9202_put(s, s->ppg[i]);
            }
        }
    }
}

static inline bool wp1_vc9202_read(WP1VC9202 *s, unsigned reg,
                                  uint8_t *out, size_t len, uint64_t now)
{
    if (!out || !len || reg >= 256 || len > 256 - reg) {
        return false;
    }
    unsigned last = reg + len - 1;
    if (!(last <= 0x0a ||
          (reg >= 0x10 && last <= 0x24) ||
          (s->version_present && reg == 0x40 && last <= 0x49) ||
          (reg >= 0x41 && last <= 0x49) ||
          (reg >= 0x4d && last <= 0x4e) ||
          reg >= 0x80)) {
        return false;
    }
    wp1_vc9202_advance(s, now);
    /* Synthetic oscillator readback; dual-counter capture phase remains unknown. */
    uint16_t tick = now / 50000;
    s->regs[7] = s->regs[9] = tick >> 8;
    s->regs[8] = s->regs[10] = tick;
    memcpy(out, s->regs + reg, len);
    if (s->clear_events_on_read && reg <= 2 && len > 2 - reg) {
        s->regs[2] = 0;
    }
    return true;
}

static inline bool wp1_vc9202_write(WP1VC9202 *s, unsigned reg,
                                   const uint8_t *in, size_t len, uint64_t now)
{
    if (!in || !len) {
        return false;
    }
    if (reg == 0x3b) {
        if (len != 1 || in[0] != 0x5a) {
            return false;
        }
        wp1_vc9202_reset(s, now);
        return true;
    }
    if (reg < 0x10 || reg > 0x24 || len > 0x25 - reg) {
        return false;
    }
    wp1_vc9202_advance(s, now);
    memcpy(s->regs + reg, in, len);
    /* Configuration changes begin a new simulated sampling interval. */
    if (reg <= 0x16 && reg + len > 0x10) {
        s->last_ns = now;
        s->groups = 0;
    }
    return true;
}

static inline bool wp1_vc9202_irq(const WP1VC9202 *s)
{
    return (s->regs[0x10] & 0x80) &&
           (s->regs[2] & s->regs[0x11] & 0x1f);
}
#endif
