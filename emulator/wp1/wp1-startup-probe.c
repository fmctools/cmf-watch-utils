/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "qemu/osdep.h"
#include "qapi/error.h"
#include "qapi/visitor.h"
#include "qemu/error-report.h"
#include "qemu/log.h"
#include "qemu/datadir.h"
#include "qemu/timer.h"
#include "qemu/guest-random.h"
#include "ui/console.h"
#include "chardev/char-fe.h"
#include "audio/audio.h"
#include "hw/irq.h"
#include "sysemu/runstate.h"
#include "sysemu/reset.h"
#include "hw/arm/armv7m.h"
#include "hw/arm/boot.h"
#include "hw/boards.h"
#include "hw/clock.h"
#include "hw/qdev-clock.h"
#include "hw/qdev-properties.h"
#include "hw/sysbus.h"
#include "hw/loader.h"
#include "target/arm/cpu.h"
#include "exec/address-spaces.h"

#include "wp1-bt-local.h"
#include "wp1-gps.h"
#include "wp1-vc9202.h"
#include "wp1-dsp-audio.h"

enum {
    WP1_DAC_DIGCTL = 0x5c000,
    WP1_DAC_FIFOCTL = 0x5c004,
    WP1_DAC_PCM_CTL = 0x5c014,
    WP1_DAC_PCM_STAT = 0x5c018,
    WP1_DAC_PCM_HE = 0x5c01c,
    WP1_DAC_PCM_HF = 0x5c020,
    WP1_DAC_PCM_COUNT = 0x5c038,
    WP1_DAC_PCM_CAPACITY = 2048,
};

typedef struct WP1Probe WP1Probe;
typedef struct {
    WP1Probe *owner;
    unsigned index;
    QEMUTimer *event;
    qemu_irq irq;
    uint32_t control, target, count, rate;
    int64_t epoch;
} WP1Timer;

typedef struct {
    WP1Probe *owner;
    QEMUTimer *event;
    qemu_irq irq;
    unsigned index;
    bool half_pending, dac_waiting;
    uint32_t capture_dst, capture_bytes;
    int64_t period_ns;
} WP1DMA;
struct WP1Probe {
    struct { uint8_t tx[256], rx[256]; unsigned nt, nr, rp; } i2c[2];
    uint8_t touch_regs[256], touch_reg;
    WP1DMA dma[10];
    WP1DspAudio dsp;
    qemu_irq dsp_irq, dsp_buffer_irq;
    Wp1Bt bt;
    CharBackend bt_backend;
    bool bt_external;
    uint8_t bt_rx[4096];
    unsigned bt_rx_len;
    QEMUTimer *bt_rx_timer;
    qemu_irq bt_irq;
    int64_t rtc_epoch, pmu_epoch;
    bool panel_on, panel_sleep, power_key, de_display_pending;
    uint8_t panel_brightness, panel_page;
    uint8_t stk_regs[256];
    WP1VC9202 vc;
    bool optical_irq_level;
    int64_t optical[6];
    int64_t accel_mg[3], battery_mv, ntc_adc, soc_temperature_adc;
    uint32_t battery_percent;
    int64_t charger_present, charge_current_ma;
    unsigned i2cmt_position[2][4];
    uint16_t panel_x0, panel_x1, panel_y0, panel_y1;
    uint64_t dac_samples, dac_host_dropped;
    int64_t dac_deadline;
    int16_t dac_pcm[WP1_DAC_PCM_CAPACITY];
    unsigned dac_head, dac_count, dac_host_rate, dac_rate;
    QEMUTimer *dac_timer;
    qemu_irq dac_irq, dac_fifo_irq;
    QEMUSoundCard dac_card;
    SWVoiceOut *dac_voice;
    GByteArray *dac_host_pcm;
    GByteArray *web_audio;
    uint32_t web_audio_rate, web_audio_end, web_audio_epoch;
    bool web_audio_dirty;
    unsigned mic_phase;
    int64_t mic_amplitude;
    unsigned spi_command, spi_position, spi_address, spi_read_position;
    bool spi_selected, spi_four_byte, spi_asleep;
    WP1Timer timers[5];
    MemoryRegion soc, framebuffer_debug, panel_debug;
    uint32_t regs[0x100000 / 4];
    Clock *clock;
    QEMUTimer *watchdog, *adc_event, *panel_te, *touch_sample, *optical_timer;
    int64_t calibration_deadline;
    int64_t adc_deadline;
    qemu_irq watchdog_irq, de_irq, adc_irq, gpio_irq, lcd_irq, pmu_irq;
    QemuConsole *console;
    char *motor_log;
    unsigned motor_last;
    CharBackend console_backend;
    bool console_external;
    Object *web_machine;
    QEMUTimer *web_timer;
    char *web_frame, *web_input, *web_uart;
    int64_t web_input_deadline;
    GString *web_uart_text;
    long web_offset;
    unsigned web_x, web_y;
    bool web_touch, web_frame_ready, web_discard, web_input_wait, web_motion_seen, web_deferred_release;
    uint32_t web_hash;
    uint32_t framebuffer[410 * 502], panel_pixels[410 * 502];
    qemu_irq i2c_irq[2], i2cmt_irq[2];
    MemoryRegion usb_phy;
    uint8_t usb_phy_regs[16];
    MemoryRegion uart;
    uint32_t uart_control;
    uint32_t uart_baud;
    WP1Gps gps;
    int64_t gps_inputs[4];
    QEMUTimer *gps_timer;
    qemu_irq gps_irq;
    MemoryRegion rom;
    MemoryRegion flash;
    MemoryRegion nor;
    MemoryRegion sram;
    MemoryRegion heap_sram, sensor_sram, sensor_work, bt_table;
    MemoryRegion dsp_ptcm, dsp_dtcm, dsp_ext, dsp_shared_tail;
    MemoryRegion psram, psram_uncached, nor_uncached;
};

static const char *const wp1_gps_input_names[] = {
    "gps-latitude-e7", "gps-longitude-e7", "gps-altitude-m", "gps-fix",
};

static void wp1_pmu_irq(WP1Probe *s)
{
    qemu_set_irq(s->pmu_irq, !!(s->regs[0x4114 / 4] & s->regs[0x4040 / 4] & 0xf));
}

static int64_t *wp1_input_value(WP1Probe *s, const char *name)
{
    if (!strcmp(name, "battery-mv")) return &s->battery_mv;
    if (!strcmp(name, "charger-present")) return &s->charger_present;
    if (!strcmp(name, "charge-current-ma")) return &s->charge_current_ma;
    if (!strcmp(name, "ntc-adc")) return &s->ntc_adc;
    if (!strcmp(name, "mic-amplitude")) return &s->mic_amplitude;
    if (!strcmp(name, "soc-temperature-adc")) return &s->soc_temperature_adc;
    const char *optical[] = {"optical-ppg0", "optical-ppg1", "optical-proximity", "optical-bio", "optical-revision", "optical-clear-events"};
    for (unsigned i = 0; i < G_N_ELEMENTS(optical); i++)
        if (!strcmp(name, optical[i])) return &s->optical[i];
    for (unsigned i = 0; i < G_N_ELEMENTS(wp1_gps_input_names); i++)
        if (!strcmp(name, wp1_gps_input_names[i])) return &s->gps_inputs[i];
    return &s->accel_mg[!strcmp(name, "accel-x-mg") ? 0 :
                        !strcmp(name, "accel-y-mg") ? 1 : 2];
}

static void wp1_input_get(Object *obj, Visitor *v, const char *name,
                          void *opaque, Error **errp)
{
    int64_t value = *wp1_input_value(opaque, name);
    visit_type_int(v, name, &value, errp);
}

static void wp1_input_set(Object *obj, Visitor *v, const char *name,
                          void *opaque, Error **errp)
{
    int64_t value;
    if (!visit_type_int(v, name, &value, errp)) return;
    bool battery = !strcmp(name, "battery-mv");
    int64_t low = battery ? 2500 : -16000, high = battery ? 4500 : 16000;
    if (!strcmp(name, "charger-present")) { low = 0; high = 1; }
    if (!strcmp(name, "charge-current-ma")) { low = 0; high = 256; }
    if (!strcmp(name, "ntc-adc")) { low = 0; high = 16383; }
    if (!strcmp(name, "mic-amplitude")) { low = 0; high = INT16_MAX; }
    if (!strcmp(name, "soc-temperature-adc")) { low = 0; high = 4095; }
    if (!strncmp(name, "optical-", 8)) {
        low = 0; high = 4095;
        if (!strcmp(name, "optical-proximity")) high = 255;
        if (!strcmp(name, "optical-bio")) high = 65535;
        if (!strcmp(name, "optical-revision")) { low = -1; high = 255; }
        if (!strcmp(name, "optical-clear-events")) high = 1;
    }
    if (!strcmp(name, "gps-latitude-e7")) { low = -900000000; high = 900000000; }
    if (!strcmp(name, "gps-longitude-e7")) { low = -1800000000; high = 1800000000; }
    if (!strcmp(name, "gps-altitude-m")) { low = -1000; high = 100000; }
    if (!strcmp(name, "gps-fix")) { low = 0; high = 1; }
    if (value < low || value > high) {
        error_setg(errp, "%s must be between %" PRId64 " and %" PRId64,
                   name, low, high);
        return;
    }
    WP1Probe *s = opaque;
    int64_t *input = wp1_input_value(s, name);
    if (input == &s->charger_present && *input != value) {
        s->regs[0x4114 / 4] |= value ? (1u << 2) : (1u << 3);
        wp1_pmu_irq(s);
    }
    *input = value;
    if (!strncmp(name, "gps-", 4))
        wp1_gps_set_location(&s->gps, s->gps_inputs[0], s->gps_inputs[1],
                             s->gps_inputs[2], s->gps_inputs[3]);
}

static void wp1_external_bt_fault(const char *message)
{
    error_report("WP1 H4 backend: %s", message);
    qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_SHUTDOWN);
}

static void wp1_external_bt_rx_drain(void *opaque)
{
    WP1Probe *s = opaque;
    while (s->bt_rx_len) {
        int length = wp1_h4_size(s->bt_rx, s->bt_rx_len);
        if (length < 0 || length > sizeof(s->bt_rx) || s->bt_rx[0] == 1) {
            wp1_external_bt_fault("unsupported or oversized incoming packet");
            return;
        }
        if (!length || length > s->bt_rx_len) break;
        if (!wp1_bt_receive_h4(&s->bt, memory_region_get_ram_ptr(&s->heap_sram),
                               s->bt_rx, length)) {
            timer_mod(s->bt_rx_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000);
            return;
        }
        s->bt_rx_len -= length;
        memmove(s->bt_rx, s->bt_rx + length, s->bt_rx_len);
        s->regs[0x301c / 4] = 1;
        qemu_set_irq(s->bt_irq, 1);
    }
    qemu_chr_fe_accept_input(&s->bt_backend);
}

static int wp1_external_bt_can_read(void *opaque)
{
    WP1Probe *s = opaque;
    return sizeof(s->bt_rx) - s->bt_rx_len;
}

static void wp1_external_bt_read(void *opaque, const uint8_t *data, int count)
{
    WP1Probe *s = opaque;
    if (count > wp1_external_bt_can_read(s)) {
        wp1_external_bt_fault("receive buffer overflow");
        return;
    }
    memcpy(s->bt_rx + s->bt_rx_len, data, count);
    s->bt_rx_len += count;
    wp1_external_bt_rx_drain(s);
}

static void wp1_panel_present(WP1Probe *s)
{
    unsigned gain = s->panel_on && !s->panel_sleep ? s->panel_brightness : 0;
    for (unsigned i=0;i<410*502;i++) {
        uint32_t c = s->framebuffer[i];
        s->panel_pixels[i] = (((((c>>16)&255)*gain+127)/255)<<16) |
                            (((((c>>8)&255)*gain+127)/255)<<8) | ((c&255)*gain+127)/255;
    }
}

static void wp1_optical_inputs(WP1Probe *s)
{
    const uint8_t env[3] = {0, 0, 0};
    s->vc.version_present = s->optical[4] >= 0;
    s->vc.version = s->optical[4] >= 0 ? s->optical[4] : 0;
    s->vc.regs[0x40] = s->vc.version;
    s->vc.clear_events_on_read = s->optical[5] != 0;
    wp1_vc9202_set_raw(&s->vc, s->optical[0], s->optical[1], s->optical[2], env, s->optical[3]);
}

static bool wp1_sensor_transfer(WP1Probe *s, unsigned bus, unsigned task, uint32_t *r)
{
    uint32_t *t = r + 0x40 + task*16;
    unsigned n = (t[0] >> 16) & 0xfff, total = t[3], at = s->i2cmt_position[bus][task];
    uint8_t data[256];
    unsigned slave = (t[0] >> 1) & 127;
    bool optical = bus == 1 && slave == 0x33;
    if ((!optical && !(bus == 0 && slave == 0x1f)) || (t[0] & 0x30000000) ||
        !(t[1] & 1) || !n || n > sizeof(data) || at > total || n > total-at) return false;
    uint64_t addr = (uint64_t)t[2] + at;
    if (!((addr >= 0x01068000 && addr+n <= 0x0106c000) ||
          (addr >= 0x18000000 && addr+n <= 0x18800000))) return false;
    uint8_t reg = t[0] >> 8;
    if (optical) {
        uint64_t now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        wp1_optical_inputs(s);
        if (t[0] & 1) {
            if (!wp1_vc9202_read(&s->vc, reg, data, n, now)) return false;
            if (address_space_write(&address_space_memory,addr,MEMTXATTRS_UNSPECIFIED,data,n) != MEMTX_OK) return false;
        } else {
            if (address_space_read(&address_space_memory,addr,MEMTXATTRS_UNSPECIFIED,data,n) != MEMTX_OK) return false;
            if (!wp1_vc9202_write(&s->vc, reg, data, n, now)) return false;
        }
    } else if (t[0] & 1) {
        unsigned range = s->stk_regs[0x0f];
        int sensitivity = range == 5 ? 512 : range == 8 ? 256 : range == 12 ? 128 : 1024;
        uint16_t axes[3];
        for (unsigned axis = 0; axis < 3; axis++) {
            int raw = s->accel_mg[axis] * sensitivity / 1000;
            axes[axis] = (uint16_t)(MAX(-2048, MIN(2047, raw)) * 16);
        }
        for (unsigned i=0;i<n;i++,reg++) {
            if (reg >= 2 && reg <= 7) {
                unsigned sample = axes[(reg - 2) / 2];
                data[i] = reg & 1 ? sample >> 8 : sample & 255;
            } else data[i] = reg == 0 ? 0x23 : s->stk_regs[reg];
        }
        if (address_space_write(&address_space_memory,addr,MEMTXATTRS_UNSPECIFIED,data,n) != MEMTX_OK) return false;
    } else {
        if (address_space_read(&address_space_memory,addr,MEMTXATTRS_UNSPECIFIED,data,n) != MEMTX_OK) return false;
        for (unsigned i=0;i<n;i++,reg++) {
            if (reg == 0x14 && data[i] == 0xb6) {
                memset(s->stk_regs,0,sizeof(s->stk_regs));s->stk_regs[0x0f]=3;
            } else if (reg != 0 && !(reg >= 2 && reg <= 7)) s->stk_regs[reg]=data[i];
        }
    }
    at += n; t[4] = total-at;
    if (at == total/2) r[5] |= 1u << (4+task);
    if (at == total) {
        r[5] |= 1u << task;
        if (t[1] & 2) at=0;
        else t[1] &= ~1u;
    }
    s->i2cmt_position[bus][task]=at;
    qemu_log_mask(LOG_UNIMP,"WP1 sensor bus=%u slave=%02x task=%u ctl=%08x bytes=%u remaining=%u\n",bus,slave,task,t[0],n,t[4]);
    return true;
}

static void wp1_soc_write(void *opaque, hwaddr offset, uint64_t value, unsigned size);
static uint64_t wp1_soc_read(void *opaque, hwaddr offset, unsigned size);

static bool wp1_de_fill(WP1Probe *s)
{
    uint32_t *r = &s->regs[0x6c000 / 4];
    unsigned width = (r[4] & 65535) + 1, height = (r[4] >> 16) + 1;
    unsigned fmt = (r[0] >> 2) & 3, bpp = fmt == 3 ? 4 : 2;
    uint32_t dst = r[0x31c / 4], pitch = r[0x320 / 4], color = r[0x32c / 4];
    uint64_t end = (uint64_t)dst + (uint64_t)(height - 1) * pitch + width * bpp;
    if (!(r[0] & 0x20) || (r[0] & 0x300) != 0x200 || (fmt != 0 && fmt != 3) ||
        width > 512 || height > 512 || pitch < width * bpp || pitch > 16384 ||
        r[0x324 / 4] || r[0x328 / 4] != r[4] ||
        !((dst >= 0x01000000 && end <= 0x0101b800) || (dst >= 0x18000000 && end <= 0x18800000) || (dst >= 0x1c000000 && end <= 0x1c800000))) return false;
    uint8_t row[512 * 4];
    for (unsigned x = 0; x < width; x++) {
        if (fmt == 3) stl_le_p(row + x * 4, color);
        else stw_le_p(row + x * 2, ((color >> 8) & 0xf800) | ((color >> 5) & 0x7e0) | ((color >> 3) & 31));
    }
    for (unsigned y = 0; y < height; y++)
        if (address_space_write(&address_space_memory, dst + y * pitch, MEMTXATTRS_UNSPECIFIED, row, width * bpp) != MEMTX_OK) return false;
    r[0x30c / 4] |= 1u << 30;
    qemu_set_irq(s->de_irq, !!(r[3] & r[0x30c / 4]));
    return true;
}
static bool wp1_de_copy(WP1Probe *s)
{
    uint32_t *r = &s->regs[0x6c000 / 4];
    unsigned width = (r[4] & 65535) + 1, height = (r[4] >> 16) + 1;
    uint32_t src = r[0x108 / 4], dst = r[0x31c / 4], sp = r[0x10c / 4], dp = r[0x320 / 4];
    src += (r[0] & 1) * 2;
    if (r[0] & 0x80000000) sp = width * 2;
    if (r[0] & 0x20000000) dp = width * 2;
    if ((r[0] & ~0xa0000001u) != 0x00104200 || r[0x100 / 4] || r[0x104 / 4] != r[4] ||
        width > 512 || height > 512 || sp < width * 2 || dp < width * 2 || sp > 16384 || dp > 16384) return false;
    uint64_t se = (uint64_t)src + (height - 1) * sp + width * 2, de = (uint64_t)dst + (height - 1) * dp + width * 2;
    if (!((src >= 0x01000000 && se <= 0x0101b800) || (src >= 0x18000000 && se <= 0x18800000) || (src >= 0x1c000000 && se <= 0x1c800000)) ||
        !((dst >= 0x01000000 && de <= 0x0101b800) || (dst >= 0x18000000 && de <= 0x18800000) || (dst >= 0x1c000000 && de <= 0x1c800000))) return false;
    uint8_t row[1024];
    for (unsigned y = 0; y < height; y++) {
        if (address_space_read(&address_space_memory, src + y * sp, MEMTXATTRS_UNSPECIFIED, row, width * 2) != MEMTX_OK ||
            address_space_write(&address_space_memory, dst + y * dp, MEMTXATTRS_UNSPECIFIED, row, width * 2) != MEMTX_OK) return false;
    }
    r[0x30c / 4] |= 1u << 30;
    qemu_set_irq(s->de_irq, !!(r[3] & r[0x30c / 4]));
    return true;
}
/* RGB565 coverage blending; halfword offsets follow the stock DE layout.
 * Arithmetic is a software reference until compared with physical DE output. */
static bool wp1_de_ram(uint32_t addr, uint64_t bytes)
{
    uint64_t end = (uint64_t)addr + bytes;
    return (addr >= 0x01000000 && end <= 0x0101b800) ||
           (addr >= 0x18000000 && end <= 0x18800000) ||
           (addr >= 0x1c000000 && end <= 0x1c800000);
}
static void wp1_de_display_complete(WP1Probe *s)
{
    uint32_t lcd = s->regs[0x6402c/4];
    if (!s->de_display_pending || ((lcd >> 10) & 3) != 1 || !(lcd & 0x80000000u)) return;
    s->de_display_pending = false;
    s->regs[0x6402c/4] &= ~0x80000000u;
    s->regs[0x64048/4] |= 8;
    s->regs[0x6c30c/4] |= 1u << 31;
    qemu_set_irq(s->lcd_irq, !!(lcd & 0x40000000));
    qemu_set_irq(s->de_irq, !!(s->regs[0x6c00c/4] & s->regs[0x6c30c/4]));
}
static bool wp1_de_display565(WP1Probe *s)
{
    uint32_t *r = &s->regs[0x6c000 / 4];
    uint32_t ctl = r[0];
    unsigned w = (r[4] & 65535) + 1, h = (r[4] >> 16) + 1;
    unsigned x0 = s->panel_x0 >= 44 ? s->panel_x0 - 44 : 65535;
    unsigned y0 = s->panel_y0;
    uint32_t alpha = r[0x300/4];
    unsigned ax = r[0x304/4] & 65535, ay = r[0x304/4] >> 16;
    unsigned aw = (r[0x308/4] & 65535) + 1, ah = (r[0x308/4] >> 16) + 1;
    if ((alpha & ~255u) != 0 && (alpha & ~255u) != 0x80000000u) return false;
    if ((alpha & 0x80000000u) && (ax + aw > w || ay + ah > h)) return false;
    if ((ctl & ~0xc0000003u) != 0x0c104000 ||
        w > 410 || h > 502 || x0 + w > 410 || y0 + h > 502) return false;
    uint32_t src[2], pitch[2]; unsigned lx[2], ly[2], lw[2], lh[2];
    for (unsigned i = 0; i < 2; i++) {
        unsigned b = (0x100 + i * 0x100) / 4;
        lx[i] = r[b] & 65535; ly[i] = r[b] >> 16;
        lw[i] = (r[b+1] & 65535) + 1; lh[i] = (r[b+1] >> 16) + 1;
        src[i] = r[b+2] + ((ctl >> i) & 1) * 2;
        pitch[i] = ctl & (1u << (31-i)) ? lw[i]*2 : r[b+3];
        if (lw[i] > 410 || lh[i] > 502 || lx[i]+lw[i] > w || ly[i]+lh[i] > h ||
            pitch[i] < lw[i]*2 || pitch[i] > 16384 ||
            !wp1_de_ram(src[i], (uint64_t)(lh[i]-1)*pitch[i]+lw[i]*2)) return false;
    }
    uint8_t row[820];
    for (unsigned y = 0; y < h; y++)
        for (unsigned x = 0; x < w; x++) s->framebuffer[(y0+y)*410+x0+x] = r[5] & 0xffffff;
    for (unsigned i = 0; i < 2; i++) {
        for (unsigned y = 0; y < lh[i]; y++) {
            if (address_space_read(&address_space_memory, src[i]+y*pitch[i], MEMTXATTRS_UNSPECIFIED, row, lw[i]*2) != MEMTX_OK) return false;
            for (unsigned x = 0; x < lw[i]; x++) {
                unsigned c = lduw_le_p(row+x*2);
                unsigned xx = lx[i] + x, yy = ly[i] + y;
                if (i == 1 && (alpha & 0x80000000u) && xx >= ax && xx < ax+aw && yy >= ay && yy < ay+ah &&
                    xx >= lx[0] && xx < lx[0]+lw[0] && yy >= ly[0] && yy < ly[0]+lh[0]) {
                    uint32_t bg = s->framebuffer[(y0+yy)*410+x0+xx];
                    unsigned a = alpha & 255;
                    unsigned br = (((bg>>16)&255)*31+127)/255;
                    unsigned bgc = (((bg>>8)&255)*63+127)/255;
                    unsigned bb = ((bg&255)*31+127)/255;
                    unsigned rr = (br*(255-a)+((c>>11)&31)*a+127)/255;
                    unsigned gg = (bgc*(255-a)+((c>>5)&63)*a+127)/255;
                    unsigned blue = (bb*(255-a)+(c&31)*a+127)/255;
                    c = rr<<11 | gg<<5 | blue;
                }
                s->framebuffer[(y0+ly[i]+y)*410+x0+lx[i]+x] =
                    (((c>>11)*255/31)<<16) | ((((c>>5)&63)*255/63)<<8) | ((c&31)*255/31);
            }
        }
    }
    wp1_panel_present(s);
    s->de_display_pending = true;
    wp1_de_display_complete(s);
    return true;
}
static bool wp1_de_blend565(WP1Probe *s)
{
    uint32_t *r = &s->regs[0x6c000 / 4];
    uint32_t ctl = r[0], alpha = r[0x300 / 4];
    unsigned w = (r[4] & 65535) + 1, h = (r[4] >> 16) + 1;
    uint32_t dst = r[0x31c / 4], dp = r[0x320 / 4];
    /* RGB565 background with RGB565 or A4_LE foreground (Lark DE ABI). */
    uint32_t mode = ctl & ~0xe0000003u;
    bool solid = mode == 0x1c104200;
    bool a4 = mode == 0x0cb04200;
    bool argb = (mode & ~0x01000000u) == 0x0c704200;
    bool bgra = (mode & ~0x01000000u) == 0x0c904200;
    bool rgba32 = argb || bgra;
    if ((mode != 0x0c104200 && !solid && !a4 && !rgba32) ||
        (alpha & ~255u) != 0x80000000 || r[0x304 / 4] ||
        r[0x308 / 4] != r[4] || w > 512 || h > 512 ||
        dp < w * 2 || dp > 16384 || !wp1_de_ram(dst, (uint64_t)(h-1)*dp+w*2)) return false;
    if (a4 && ((r[0x330/4] >> 24) != 1 ||
        r[0x334/4] != (0x00100400u | (w-1)))) return false;
    uint32_t src[2], pitch[2], rowbytes[2] = {w*2, a4 ? (w+1)/2 : rgba32 ? w*4 : w*2};
    for (unsigned i = 0; i < 2; i++) {
        unsigned b = (0x100 + i * 0x100) / 4;
        if (r[b] || r[b+1] != r[4]) return false;
        src[i] = r[b+2] + ((ctl >> i) & 1) * 2;
        pitch[i] = (ctl & (1u << (31-i))) ? rowbytes[i] : r[b+3];
        if (solid && i == 1) continue;
        if (pitch[i] < rowbytes[i] || pitch[i] > 16384 ||
            !wp1_de_ram(src[i], (uint64_t)(h-1)*pitch[i]+rowbytes[i])) return false;
    }
    uint8_t rows[2][2048], out[1024];
    unsigned a = alpha & 255;
    for (unsigned y = 0; y < h; y++) {
        for (unsigned i = 0; i < 2; i++)
            if (!(solid && i == 1) && address_space_read(&address_space_memory, src[i]+y*pitch[i], MEMTXATTRS_UNSPECIFIED, rows[i], rowbytes[i]) != MEMTX_OK) return false;
        for (unsigned x = 0; x < w; x++) {
            unsigned bg = lduw_le_p(rows[0]+x*2), fg;
            unsigned aa = a;
            if (solid) {
                uint32_t c = r[0x21c/4];
                fg = ((c>>8)&0xf800) | ((c>>5)&0x7e0) | ((c>>3)&31);
                aa = ((c>>24) * a + 127) / 255;
            } else if (a4) {
                uint32_t c = r[0x330/4];
                fg = ((c>>8)&0xf800) | ((c>>5)&0x7e0) | ((c>>3)&31);
                unsigned coverage = (rows[1][x/2] >> ((x&1)*4)) & 15;
                aa = (coverage * 17 * a + 127) / 255;
            } else if (rgba32) {
                uint32_t c = ldl_le_p(rows[1]+x*4);
                unsigned ca = argb ? c>>24 : c&255;
                unsigned cr = argb ? (c>>16)&255 : c>>24;
                unsigned cg = argb ? (c>>8)&255 : (c>>16)&255;
                unsigned cb = argb ? c&255 : (c>>8)&255;
                if (ctl & (1u<<24)) { unsigned t = cr; cr = cb; cb = t; }
                fg = ((cr>>3)<<11) | ((cg>>2)<<5) | (cb>>3);
                aa = (ca * a + 127) / 255;
            } else fg = lduw_le_p(rows[1]+x*2);
            unsigned rr = (((bg>>11)&31)*(255-aa)+((fg>>11)&31)*aa+127)/255;
            unsigned gg = (((bg>>5)&63)*(255-aa)+((fg>>5)&63)*aa+127)/255;
            unsigned bb = ((bg&31)*(255-aa)+(fg&31)*aa+127)/255;
            stw_le_p(out+x*2, rr<<11 | gg<<5 | bb);
        }
        if (address_space_write(&address_space_memory, dst+y*dp, MEMTXATTRS_UNSPECIFIED, out, w*2) != MEMTX_OK) return false;
    }
    r[0x30c/4] |= 1u<<30;
    qemu_set_irq(s->de_irq, !!(r[3]&r[0x30c/4]));
    return true;
}

static void wp1_motor_update(WP1Probe *s)
{
    unsigned ctl = s->regs[0x60400/4];
    unsigned period = s->regs[0x60414/4] & 65535;
    unsigned pulse = s->regs[0x60418/4] & 65535;
    unsigned duty = (ctl & 0x18) == 0x18 && period ? MIN(pulse,period)*1000/period : 0;
    if (duty == s->motor_last) return;
    s->motor_last = duty;
    if (s->motor_log) {
        FILE *file = fopen(s->motor_log, "ab");
        if (file) {
            fprintf(file, "%" PRId64 " %u 0\n", qemu_clock_get_ms(QEMU_CLOCK_VIRTUAL), duty);
            fclose(file);
        }
    }
}
static void wp1_dma_irq(WP1Probe *s)
{
    uint32_t pending = s->regs[0x1c000 / 4] & s->regs[0x1c004 / 4];
    for (unsigned i = 0; i < 10; i++) qemu_set_irq(s->dma[i].irq, !!(pending & ((1u << i) | (1u << (i + 16)))));
}
static void wp1_console_write(WP1Probe *s, const uint8_t *data, unsigned bytes)
{
    if (s->console_external) qemu_chr_fe_write(&s->console_backend, data, bytes);
    else for (unsigned i = 0; i < bytes; i++) qemu_log("%c", data[i]);
}
static void wp1_dma_start(WP1Probe *s, unsigned base);

static unsigned wp1_dac_rate(WP1Probe *s)
{
    uint32_t code = s->regs[WP1_DAC_DIGCTL / 4] & 0xfc;
    uint32_t clock = s->regs[0x1098 / 4];
    if (code == 0xb8 && clock == 0x01000003)
        return 16000;
    if (code == 0x74 && clock == 0x01000001)
        return 32000;
    if (code == 0x88 && clock == 0x01000003)
        return 48000;
    return 0;
}

static void wp1_dac_irqs(WP1Probe *s)
{
    uint32_t pcm = s->regs[WP1_DAC_PCM_STAT / 4] >> 12;
    uint32_t count = s->regs[WP1_DAC_PCM_COUNT / 4];
    qemu_set_irq(s->dac_fifo_irq, !!(pcm & s->regs[WP1_DAC_PCM_CTL / 4] & 0xf0));
    qemu_set_irq(s->dac_irq, (count & 0x60000) == 0x60000);
}

static void wp1_dac_host_write(void *opaque, int available)
{
    WP1Probe *s = opaque;
    size_t count = MIN((unsigned)MAX(available, 0), s->dac_host_pcm->len) & ~1u;
    if (count) {
        size_t written = AUD_write(s->dac_voice, s->dac_host_pcm->data, count);
        g_byte_array_remove_range(s->dac_host_pcm, 0, written);
    }
    if (!s->dac_host_pcm->len && !s->dac_count)
        AUD_set_active_out(s->dac_voice, 0);
}

static void wp1_web_audio_samples(WP1Probe *s, unsigned samples)
{
    if (!s->web_audio || !samples || !s->dac_rate) return;
    if (s->web_audio_rate != s->dac_rate || UINT32_MAX - s->web_audio_end < samples) {
        s->web_audio_rate = s->dac_rate;
        s->web_audio_end = 0;
        s->web_audio_epoch++;
        g_byte_array_set_size(s->web_audio, 12);
    }
    uint8_t pcm[WP1_DAC_PCM_CAPACITY * 2];
    for (unsigned i = 0; i < samples; i++) stw_le_p(pcm + i*2, s->dac_pcm[(s->dac_head+i)%WP1_DAC_PCM_CAPACITY]);
    g_byte_array_append(s->web_audio, pcm, samples*2);
    unsigned limit = MAX(s->dac_rate, WP1_DAC_PCM_CAPACITY) * 2;
    if (s->web_audio->len > limit+12) g_byte_array_remove_range(s->web_audio,12,s->web_audio->len-limit-12);
    s->web_audio_end += samples;
    stl_le_p(s->web_audio->data,s->web_audio_rate);
    stl_le_p(s->web_audio->data+4,s->web_audio_end);
    stl_le_p(s->web_audio->data+8,s->web_audio_epoch);
    s->web_audio_dirty = true;
}

static void wp1_dac_host_samples(WP1Probe *s, unsigned samples)
{
    wp1_web_audio_samples(s, samples);
    if (!s->dac_host_pcm)
        return;
    if (!s->dac_voice || s->dac_host_rate != s->dac_rate) {
        struct audsettings settings = {
            .freq = s->dac_rate, .nchannels = 1, .fmt = AUDIO_FORMAT_S16,
            .endianness = 0,
        };
        if (s->dac_voice)
            AUD_set_active_out(s->dac_voice, 0);
        g_byte_array_set_size(s->dac_host_pcm, 0);
        s->dac_voice = AUD_open_out(&s->dac_card, s->dac_voice, "WP1 DAC",
                                    s, wp1_dac_host_write, &settings);
        if (!s->dac_voice)
            return;
        s->dac_host_rate = s->dac_rate;
    }
    uint8_t pcm[WP1_DAC_PCM_CAPACITY * 2];
    for (unsigned i = 0; i < samples; i++)
        stw_le_p(pcm + i * 2, s->dac_pcm[(s->dac_head + i) % WP1_DAC_PCM_CAPACITY]);
    unsigned limit = s->dac_rate * 2 / 5;
    unsigned total = s->dac_host_pcm->len + samples * 2;
    if (total > limit) {
        s->dac_host_dropped += (total - limit) / 2;
        g_byte_array_remove_range(s->dac_host_pcm, 0, total - limit);
    }
    g_byte_array_append(s->dac_host_pcm, pcm, samples * 2);
    AUD_set_active_out(s->dac_voice, 1);
}

static void wp1_dac_tick(void *opaque)
{
    WP1Probe *s = opaque;
    if (!(s->regs[WP1_DAC_DIGCTL / 4] & 1))
        return;
    unsigned old = s->dac_count;
    int64_t now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    uint64_t ticks = 1 + MAX(now - s->dac_deadline, 0) / 1000000;
    unsigned played = MIN((uint64_t)old, ticks * (s->dac_rate / 1000));
    s->dac_deadline += ticks * 1000000;
    if (!played)
        return;
    wp1_dac_host_samples(s, played);
    s->dac_head = (s->dac_head + played) % WP1_DAC_PCM_CAPACITY;
    s->dac_count -= played;
    s->dac_samples += played;
    unsigned he = s->regs[WP1_DAC_PCM_HE / 4] & 0xfff;
    if (old > he && s->dac_count <= he)
        s->regs[WP1_DAC_PCM_STAT / 4] |= 1u << 17;
    if (!s->dac_count)
        s->regs[WP1_DAC_PCM_STAT / 4] |= 1u << 19;
    uint32_t *count = &s->regs[WP1_DAC_PCM_COUNT / 4];
    if (*count & (1u << 16)) {
        unsigned next = (*count & 0xffff) + played;
        *count = (*count & 0x70000) | (next & 0xffff);
        if (next >= 0x10000)
            *count |= 1u << 18;
    }
    if (s->dac_count)
        timer_mod(s->dac_timer, s->dac_deadline);
    for (unsigned i = 0; i < G_N_ELEMENTS(s->dma); i++)
        if (s->dma[i].dac_waiting)
            wp1_dma_start(s, 0x1c100 + i * 256);
    wp1_dac_irqs(s);
}

static void wp1_dac_queue(WP1Probe *s, const uint8_t *data, unsigned samples,
                          unsigned rate)
{
    unsigned old = s->dac_count;
    unsigned tail = s->dac_head + old;
    for (unsigned i = 0; i < samples; i++)
        s->dac_pcm[(tail + i) % WP1_DAC_PCM_CAPACITY] = lduw_le_p(data + i * 2);
    s->dac_count += samples;
    unsigned hf = s->regs[WP1_DAC_PCM_HF / 4] & 0xfff;
    if (old < hf && s->dac_count >= hf)
        s->regs[WP1_DAC_PCM_STAT / 4] |= 1u << 16;
    if (s->dac_count == WP1_DAC_PCM_CAPACITY)
        s->regs[WP1_DAC_PCM_STAT / 4] |= 1u << 18;
    if (!old) {
        s->dac_rate = rate;
        s->dac_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000;
        if (s->regs[WP1_DAC_DIGCTL / 4] & 1)
            timer_mod(s->dac_timer, s->dac_deadline);
    }
    wp1_dac_irqs(s);
}

#include "wp1-dsp-service.h"

static bool wp1_mic_capture_enabled(WP1Probe *s)
{
    return (s->regs[0x5c114 / 4] & 1) && (s->regs[0x109c / 4] & (1u << 24));
}

static bool wp1_mic_write_half(WP1DMA *d)
{
    WP1Probe *s = d->owner;
    uint32_t half = d->capture_bytes / 2;
    uint32_t dst = d->capture_dst + (d->half_pending ? 0 : half);
    uint8_t samples[2048];

    for (unsigned i = 0; i < half; i += 2) {
        unsigned phase = s->mic_phase;
        int level = (phase < 16 ? (int)phase : 32 - (int)phase) - 8;
        int sample = level * (int)s->mic_amplitude / 8;
        stw_le_p(samples + i, (uint16_t)sample);
        s->mic_phase = (phase + 1) % 32;
    }
    return address_space_write(&address_space_memory, dst, MEMTXATTRS_UNSPECIFIED,
                               samples, half) == MEMTX_OK;
}

static void wp1_dma_complete(void *opaque)
{
    WP1DMA *d = opaque;
    WP1Probe *s = d->owner;
    unsigned base = 0x1c100 + d->index * 256;
    bool dac = (s->regs[base / 4] & ~(1u << 18)) == 0x00108b00;
    bool mic = d->capture_bytes != 0;
    if (mic && !wp1_mic_capture_enabled(s)) {
        d->capture_bytes = 0;
        s->regs[(base + 4) / 4] = 0;
        s->regs[(base + 28) / 4] = 0;
        return;
    }
    if (mic && !wp1_mic_write_half(d)) {
        error_report("WP1 microphone DMA destination rejected");
        qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
        return;
    }
    if ((dac || mic) && d->half_pending) {
        d->half_pending = false;
        s->regs[(base + 28) / 4] = (mic ? d->capture_bytes : s->regs[(base + 24) / 4]) / 2;
        s->regs[0x1c000 / 4] |= 1u << (d->index + 16);
        wp1_dma_irq(s);
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) +
                  d->period_ns - d->period_ns / 2);
        return;
    }
    s->regs[(base + 4) / 4] &= ~1u;
    s->regs[(base + 28) / 4] = 0;
    s->regs[0x1c000 / 4] |= 1u << d->index;
    wp1_dma_irq(s);
    d->capture_bytes = 0;
    if ((dac || mic) && (s->regs[base / 4] & (1u << 18)))
        wp1_dma_start(s, base);
}
static void wp1_dma_start(WP1Probe *s, unsigned base)
{
    WP1DMA *d = &s->dma[(base - 0x1c100) / 256];
    uint32_t ctl = s->regs[base / 4];
    uint32_t src = s->regs[(base + 8) / 4];
    uint32_t bytes = s->regs[(base + 24) / 4];
    uint8_t data[4096];
    d->capture_bytes = 0;
    d->dac_waiting = false;
    qemu_log_mask(LOG_UNIMP, "WP1 DMA start ch=%u ctl=%08x src=%08x dst=%08x bytes=%u DACCLK=%08x\n",
             d->index, ctl, src, s->regs[(base + 16) / 4], bytes, s->regs[0x1098 / 4]);
    if ((ctl == 0x01009600 || ctl == 0x00009600) && s->regs[(base+16)/4] == 0x40064020) {
        /* LCD starts the consumer after configuring display size. */
        s->regs[(base+4)/4] = 1; s->regs[(base+28)/4] = bytes;
        return;
    }
    if (ctl == 0x00200087 && src == 0x4002800c && bytes && bytes <= sizeof(data)) {
        uint32_t dst = s->regs[(base + 16) / 4];
        if (!wp1_de_ram(dst, bytes)) { qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); return; }
        for (unsigned i = 0; i < bytes; i++) data[i] = wp1_soc_read(s, 0x2800c, 4);
        if (address_space_write(&address_space_memory, dst, MEMTXATTRS_UNSPECIFIED, data, bytes) != MEMTX_OK) {
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); return;
        }
        s->regs[(base + 4) / 4] = 1;
        s->regs[(base + 28) / 4] = bytes;
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
        return;
    }
    if (ctl == 0x00208700 && s->regs[(base + 16) / 4] == 0x40028008 && bytes && bytes <= sizeof(data)) {
        if (address_space_read(&address_space_memory, src, MEMTXATTRS_UNSPECIFIED, data, bytes) != MEMTX_OK) {
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); return;
        }
        for (unsigned i = 0; i < bytes; i++) wp1_soc_write(s, 0x28008, data[i], 4);
        s->regs[(base + 4) / 4] = 1;
        s->regs[(base + 28) / 4] = bytes;
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
        return;
    }
    if (ctl == 0x00208100 && s->regs[(base + 16) / 4] == 0x40038008 && bytes && bytes <= sizeof(data)) {
        if (address_space_read(&address_space_memory, src, MEMTXATTRS_UNSPECIFIED, data, bytes) != MEMTX_OK) {
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); return;
        }
        wp1_console_write(s, data, bytes);
        s->regs[(base + 4) / 4] = 1;
        s->regs[(base + 28) / 4] = bytes;
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
        return;
    }
    if ((ctl & ~(1u << 18)) == 0x0010008b) {
        uint32_t dst = s->regs[(base + 16) / 4];
        if (src || !bytes || bytes > sizeof(data) || (bytes & 3) || (dst & 1) ||
            !wp1_de_ram(dst, bytes) || s->regs[0x5c100 / 4] != 0x11000 ||
            s->regs[0x5c114 / 4] != 0x2093 || s->regs[0x109c / 4] != 0x01e0a001) {
            error_report("Unsupported WP1 microphone DMA configuration");
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
            return;
        }
        d->capture_dst = dst;
        d->capture_bytes = bytes;
        s->regs[(base + 4) / 4] = 1;
        s->regs[(base + 28) / 4] = bytes;
        /* Stock factory recorder selects 32 kHz, 16-bit mono on ADC FIFO0. */
        d->period_ns = (uint64_t)bytes * 1000000000 / 64000;
        d->half_pending = true;
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + d->period_ns / 2);
        return;
    }
    if (!ctl && bytes && bytes <= 0x800000) {
        uint32_t dst = s->regs[(base + 16) / 4];
        if (!wp1_de_ram(src, bytes) || !wp1_de_ram(dst, bytes)) {
            error_report("WP1 memory DMA range rejected src=%08x dst=%08x bytes=%u", src, dst, bytes);
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
            return;
        }
        for (unsigned at = 0; at < bytes; at += sizeof(data)) {
            unsigned count = MIN((unsigned)sizeof(data), bytes - at);
            if (address_space_read(&address_space_memory, src+at, MEMTXATTRS_UNSPECIFIED, data, count) != MEMTX_OK ||
                address_space_write(&address_space_memory, dst+at, MEMTXATTRS_UNSPECIFIED, data, count) != MEMTX_OK) {
                qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
                return;
            }
        }
        s->regs[(base+4)/4] = 1;
        s->regs[(base+28)/4] = bytes;
        timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
        return;
    }
    unsigned rate = wp1_dac_rate(s);
    if ((ctl & ~(1u << 18)) != 0x00108b00 || !bytes || bytes > sizeof(data) ||
        (bytes & 1) || !rate || !(s->regs[WP1_DAC_FIFOCTL / 4] & 1) ||
        !wp1_de_ram(src, bytes) || (s->dac_count && s->dac_rate != rate)) {
        error_report("Unsupported WP1 DMA transfer; stopped before completion ctl=%08x bytes=%u DIG=%08x FIFO=%08x CLK=%08x", ctl, bytes, s->regs[WP1_DAC_DIGCTL / 4], s->regs[WP1_DAC_FIFOCTL / 4], s->regs[0x1098 / 4]);
        qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
        return;
    }
    s->regs[(base + 4) / 4] = 1;
    s->regs[(base + 28) / 4] = bytes;
    if (bytes / 2 > WP1_DAC_PCM_CAPACITY - s->dac_count) {
        d->dac_waiting = true;
        return;
    }
    if (address_space_read(&address_space_memory, src, MEMTXATTRS_UNSPECIFIED, data, bytes) != MEMTX_OK) {
        error_report("Cannot read PCM for WP1 DAC DMA");
        qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
        return;
    }
    int16_t low = INT16_MAX, high = INT16_MIN;
    for (unsigned i = 0; i < bytes; i += 2) {
        int16_t sample = lduw_le_p(data + i);
        low = MIN(low, sample);
        high = MAX(high, sample);
    }
    qemu_log_mask(LOG_GUEST_ERROR, "WP1 DAC queued samples=%u rate=%u min=%d max=%d played=%" PRIu64 " host_dropped=%" PRIu64 "\n",
                  bytes / 2, rate, low, high, s->dac_samples, s->dac_host_dropped);
    wp1_dac_queue(s, data, bytes / 2, rate);
    d->period_ns = 2;
    d->half_pending = true;
    timer_mod(d->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
}

static uint32_t wp1_timer_count(WP1Timer *t)
{
    if (!(t->control & 32)) return t->count;
    uint64_t elapsed = (qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) - t->epoch) * (uint64_t)t->rate / 1000000000;
    return (t->control & 0x800) ? t->count + elapsed : (elapsed >= t->count ? 0 : t->count - elapsed);
}
static void wp1_timer_schedule(WP1Timer *t)
{
    timer_del(t->event);
    if (!(t->control & 32)) return;
    uint32_t delta = (t->control & 0x800) ? t->target - wp1_timer_count(t) : wp1_timer_count(t);
    uint64_t ticks = delta ? delta : (UINT64_C(1) << 32);
    timer_mod(t->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + (ticks * 1000000000 + t->rate - 1) / t->rate);
}
/* PPI routes timer events to I2C master tasks. Unmodelled routes fail closed. */
static void wp1_ppi_trigger(WP1Probe *s, unsigned source)
{
    if (!(s->regs[0x90000/4] & (1u << source))) return;
    s->regs[0x90008/4] |= 1u << source;
    for (unsigned i = 0; i < 12; i++) {
        uint32_t cfg = s->regs[(0x90010+i*4)/4];
        if (!(cfg & 0x80000000) || (cfg & 63) != source) continue;
        unsigned task = (cfg >> 8) & 31;
        if (task < 16 || task > 23) {
            error_report("WP1 PPI unsupported task %u", task);
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
            return;
        }
        unsigned off = 0x88000 + ((task-16)/4)*0x4000 + 0x100 + ((task-16)%4)*64;
        wp1_soc_write(s, off, s->regs[off/4] | 0x80000000u, 4);
    }
}
static void wp1_timer_expire(void *opaque)
{
    WP1Timer *t = opaque;
    t->control |= 1;
    wp1_ppi_trigger(t->owner, t->index);
    qemu_set_irq(t->irq, !!(t->control & 2));
    if (t->control & 4) {
        t->count = (t->control & 0x800) ? 0 : t->target;
        t->epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    }
    if (!(t->control & (4 | 0x200))) { t->count = 0; t->control &= ~32u; }
    wp1_timer_schedule(t);
}
static void wp1_timer_write(WP1Timer *t, unsigned offset, uint32_t value)
{
    if (t->index == 0) qemu_log_mask(LOG_UNIMP, "WP1 timer0 write off=%x value=%08x count=%08x now=%" PRId64 "\n", offset, value, wp1_timer_count(t), qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL));
    t->count = wp1_timer_count(t);
    t->epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    if (offset == 0) {
        if (!(t->control & 32) && (value & 32) && !(value & 0x800)) t->count = t->target;
        t->control = (value & ~1u) | ((t->control & 1) & ~(value & 1));
        qemu_set_irq(t->irq, !!((t->control & 3) == 3));
    } else if (offset == 4) {
        t->target = value;
        if ((t->control & 0xc20) == 0xc20 && (int32_t)(value - t->count) <= 0) {
            timer_mod(t->event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
            return;
        }
    } else return;
    wp1_timer_schedule(t);
}

static uint64_t wp1_uart_read(void *opaque, hwaddr offset, unsigned size)
{
    WP1Probe *s = opaque;
    switch (offset) {
    case 0: return s->uart_control;
    case 4: return 0;
    case 12: return (1u << 10) | (1u << 5);
    case 16: return s->uart_baud;
    default: qemu_log("Unsupported WP1 UART read: %" HWADDR_PRIx "\n", offset); return 0;
    }
}
static void wp1_uart_write(void *opaque, hwaddr offset, uint64_t value, unsigned size)
{
    WP1Probe *s = opaque;
    switch (offset) {
    case 0: s->uart_control = value; break;
    case 8: { uint8_t byte = value; wp1_console_write(s, &byte, 1); break; }
    case 12: break;
    case 16: s->uart_baud = value; break;
    default: qemu_log("Unsupported WP1 UART write: %" HWADDR_PRIx "\n", offset);
    }
}
static const MemoryRegionOps wp1_uart_ops = {
    .read = wp1_uart_read, .write = wp1_uart_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 4, .max_access_size = 4 },
};

static void wp1_watchdog_expire(void *opaque)
{
    WP1Probe *s = opaque;
    if (s->regs[0xc020 / 4] & 32) {
        s->regs[0xc020 / 4] |= 64;
        qemu_set_irq(s->watchdog_irq, 1);
    } else {
        qemu_log("WP1 watchdog reset\n");
        qemu_system_reset_request(SHUTDOWN_CAUSE_GUEST_RESET);
    }
}
static bool wp1_soc_accepts(void *opaque, hwaddr offset, unsigned size,
                            bool write, MemTxAttrs attrs)
{
    if (size != 4 || (offset & 3)) return false;
    if (offset == 0xfffe4) return !write;
    switch (offset) {
    case 0x0: case 0x4: case 0x1004: case 0x1008:
    case 0x10b0: case 0x110: case 0x3010: case 0x301c: case 0x2c000: case 0x2c004: case 0x2c008: case 0x2c020: case 0x2c024: case 0x2c028: case 0x2c02c: case 0x2c030: case 0x2c034: case 0x1cc00: case 0x1cc04: case 0x1cc08: case 0x64028: case 0x64038: case 0x64040: case 0x64008: case 0x64048: case 0x68304: case 0x68308: case 0x6830c: case 0x104: case 0x170: case 0x10b4: case 0x103c: case 0x20400: case 0x20404: case 0x20408: case 0x6c400: case 0x18004: case 0x18008: case 0x1800c: case 0x6c018: case 0x6c00c: case 0x1030: case 0x10000: case 0x64034: case 0x64020: case 0x64050: case 0x64054: case 0x64058: case 0x6405c: case 0x64060: case 0x64064: case 0x64068: case 0x1034: case 0x64000: case 0x6402c: case 0x1054: case 0x1058: case 0x105c: case 0x1060: case 0x1064: case 0x1068: case 0x106c: case 0x1070: case 0x1074: case 0x4118: case 0x411c: case 0xc1d0: case 0xc000: case 0xc004: case 0xc008: case 0xc00c: case 0xc010: case 0xc014: case 0xc018: case 0xc01c: case 0x4108: case 0x14004: case 0x28008: case 0x2800c: case 0x28010: case 0x28004: case 0x5c100: case 0x5c04c: case 0x5c050: case 0x5c034: case 0x5c038: case 0x5c054: case 0x5c008: case 0x5c03c: case 0x5c040: case 0x5c044: case 0x5c024: case 0x5c028: case 0x5c02c: case 0x5c030: case 0x5c200: case 0x5c254: case 0x5c014: case 0x5c018: case 0x5c01c: case 0x5c020: case 0x5c000: case 0x5c004: case 0x1098: case 0x109c: case 0x128: case 0x12c: case 0x5c148: case 0x5c14c: case 0x88000: case 0x1110: case 0x8c000: case 0x1114: case 0x48004: case 0x4c004: case 0xc020: case 0xc030: case 0xc034: case 0xc038: case 0xc03c: case 0xc040: case 0xc044: case 0x10304: case 0x1040: case 0x1044: case 0x1048: case 0x104c: case 0x1050:
    case 0x68300: case 0x10c0: case 0x10c4: case 0x1000:
    case 0x11c: case 0xa0: case 0x18000:
    case 0x100: case 0x1078: case 0x4100: case 0x4114: case 0x4110: case 0x4040: case 0x4104: case 0x4000: case 0x4004: case 0x4008: case 0x400c: case 0x4010:
    case 0x10d0: case 0x10d4: case 0x10dc: case 0x10e0: case 0x10e8: case 0x10ec:
    case 0x114: case 0x7c000: case 0x2c018: case 0x4030: case 0x1090: case 0x120: case 0x28000: case 0x1020: case 0x14000: case 0x164: case 0x168: case 0x16c:
        return true;
    default:
        bool valid = (offset >= 0x6c000 && offset <= 0x6c33c) || ((offset >= 0x88000 && offset <= 0x881d4) || (offset >= 0x8c000 && offset <= 0x8c1d4)) || (offset >= 0x60000 && offset <= 0x60818 && (offset & 255) <= 0x18) || (offset >= 0x10100 && offset <= 0x10148) || (offset >= 0x10080 && offset <= 0x1008c) || offset == 0x5c114 || offset == 0x5c144 || offset == 0x5c148 || offset == 0x80 || offset == 0x84 || offset == 0x3004 || offset == 0x10c8 || offset == 0x5c130 || offset == 0x5c134 || offset == 0x5c138 || offset == 0x5c13c || offset == 0x5c140 || offset == 0x3014 || (offset >= 0x5c104 && offset <= 0x5c110) || (offset >= 0x48000 && offset <= 0x48028) || (offset >= 0x4c000 && offset <= 0x4c028) || (offset == 0x1c000 || offset == 0x1c004) || (offset >= 0x1c100 && offset <= 0x1ca1c && (offset & 255) <= 0x1c) || ((offset >= 0x68200 && offset <= 0x68248) && ((offset & 15) <= 8)) ||
               (offset >= 0x8000 && offset <= 0x8038) ||
               (offset >= 0x4200 && offset <= 0x422c) ||
               ((offset >= 0xc100 && offset <= 0xc188) && ((offset - 0xc100) % 0x20 <= 8)) ||
               (offset >= 0x90000 && offset <= 0x9003c) ||
               (offset >= 0x3c000 && offset <= 0x3c010) ||
               (offset >= 0x40000 && offset <= 0x40010) ||
               (offset >= 0x68000 && offset <= 0x68138);
        if (!valid) qemu_log("WP1 unsupported MMIO PC=%08x offset=%" HWADDR_PRIx " write=%d\n", ARM_CPU(first_cpu)->env.regs[15], offset, write);
        return valid;
    }
}
static void wp1_update_clock(WP1Probe *s)
{
    static const uint32_t sources[] = {4000000, 32000000, 0, 64000000, 96000000, 128000000, 32000, 0};
    unsigned select = s->regs[0x1000 / 4] & 7;
    unsigned div = (s->regs[0x1000 / 4] >> 4) & 15;
    uint64_t rate = select == 2 ? (s->regs[0x120 / 4] & 63) * 8000000u : sources[select];
    if (div == 14) rate = rate * 10 / 15;
    else if (div == 15) rate = rate * 10 / 25;
    else rate /= div + 1;
    if (rate) clock_update_hz(s->clock, rate);
}
/* Stock 10095b8c polls PMU counter enable and the W1C 8 Hz event.
 * Polling updates retain sub-tick time; disabled counters remain frozen. */
static void wp1_pmu_update(WP1Probe *s)
{
    int64_t now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    uint32_t *counter = &s->regs[0x4118/4];
    if (!(*counter & (1u<<26))) { s->pmu_epoch = now; return; }
    uint64_t ticks = (now - s->pmu_epoch) / 125000000;
    if (ticks) {
        *counter = (*counter & 0xfc000000u) | ((*counter + ticks) & 0x03ffffffu);
        s->regs[0x4010/4] |= 1u<<12;
        s->pmu_epoch += ticks * 125000000;
    }
}
static void wp1_rtc_update(WP1Probe *s)
{
    int64_t now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    int64_t ticks = (now - s->rtc_epoch) / 10000000;
    if (!(s->regs[0xc000 / 4] & 16)) { s->rtc_epoch = now; return; }
    if (ticks <= 0) return;
    uint32_t ymd = s->regs[0xc01c / 4], hms = s->regs[0xc018 / 4];
    GDateTime *base = g_date_time_new_utc(2000 + ((ymd >> 16) & 127), (ymd >> 8) & 15,
                                       ymd & 31, (hms >> 16) & 31, (hms >> 8) & 63, hms & 63);
    if (!base) { s->rtc_epoch = now; return; }
    int64_t centis = ticks + s->regs[0xc014 / 4];
    GDateTime *date = g_date_time_add_seconds(base, centis / 100);
    s->regs[0xc014 / 4] = centis % 100;
    s->regs[0xc018 / 4] = g_date_time_get_second(date) | (g_date_time_get_minute(date) << 8) | (g_date_time_get_hour(date) << 16);
    s->regs[0xc01c / 4] = g_date_time_get_day_of_month(date) | (g_date_time_get_month(date) << 8) | ((g_date_time_get_year(date) - 2000) << 16);
    s->rtc_epoch += ticks * 10000000;
    g_date_time_unref(date); g_date_time_unref(base);
}
static void wp1_gpio_irq(WP1Probe *s)
{
    qemu_set_irq(s->gpio_irq, !!(s->regs[0x68240/4] | s->regs[0x68244/4] | s->regs[0x68248/4]));
}
static void wp1_optical_tick(void *opaque)
{
    WP1Probe *s = opaque;
    wp1_optical_inputs(s);
    wp1_vc9202_advance(&s->vc, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL));
    bool level = wp1_vc9202_irq(&s->vc);
    uint32_t cfg = s->regs[0x68100/4];
    unsigned mode = (cfg >> 21) & 7;
    bool edge = level != s->optical_irq_level;
    bool fire = (mode == 0 && edge && level) || (mode == 1 && edge && !level) ||
                (mode == 2 && edge) || (mode == 3 && level) || (mode == 4 && !level);
    s->optical_irq_level = level;
    s->regs[0x68234/4] = (s->regs[0x68234/4] & ~0x80000000u) | (level ? 0x80000000u : 0);
    if ((cfg & 0x02100000) == 0x02100000 && fire) {
        s->regs[0x68244/4] |= 0x80000000u;
        wp1_gpio_irq(s);
    }
    timer_mod(s->optical_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000);
}

static void wp1_panel_te(void *opaque)
{
    WP1Probe *s = opaque;
    /* Stock panel blanking path enables rising-edge input GPIO35. */
    if (s->panel_on && !s->panel_sleep && (s->regs[0x68090/4] & 0x02100000) == 0x02100000) {
        s->regs[0x68244/4] |= 8;
        wp1_gpio_irq(s);
    }
    timer_mod(s->panel_te, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+16666667);
}
static unsigned wp1_spi_address_bytes(const WP1Probe *s)
{
    return s->spi_four_byte || s->spi_command == 0x12 || s->spi_command == 0x21 ||
           s->spi_command == 0xdc || s->spi_command == 0xec ? 4 : 3;
}

static bool wp1_spi_is_program(unsigned command)
{
    return command == 0x02 || command == 0x12;
}

static unsigned wp1_spi_erase_size(unsigned command)
{
    switch (command) {
    case 0x20:
    case 0x21:
        return 4096;
    case 0xd8:
    case 0xdc:
        return 65536;
    default:
        return 0;
    }
}

static void wp1_gps_update(WP1Probe *s)
{
    qemu_set_irq(s->gps_irq, wp1_gps_pending(&s->gps));
    if (!s->gps.powered || !wp1_gps_rx_enabled(s->gps.control) || s->gps.available) {
        timer_del(s->gps_timer);
    } else if (!timer_pending(s->gps_timer)) {
        int64_t deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000;
        if (s->gps.pos == s->gps.length)
            deadline = MAX(deadline, s->gps.next_sentence_ns);
        timer_mod(s->gps_timer, deadline);
    }
}

static void wp1_gps_receive(void *opaque)
{
    WP1Probe *s = opaque;
    wp1_gps_tick(&s->gps, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL));
    wp1_gps_update(s);
}

static void wp1_gps_gpio_update(WP1Probe *s)
{
    wp1_gps_power(&s->gps, s->regs[0x68204 / 4] & (1u << 26));
    wp1_gps_update(s);
}

static void wp1_adc_complete(void *opaque)
{
    WP1Probe *s = opaque;
    unsigned channels = s->regs[0x4200/4] & 0x4f;
    if (!channels) return;
    s->regs[0x4228/4] = s->ntc_adc; /* LRADC2: synthetic raw value within stock 0x1682..0x2217 range; not calibrated Celsius */
    if (channels & 1) {
        bool charging = s->charger_present && (s->regs[0x4100 / 4] & (1u << 10));
        s->regs[0x4210 / 4] = charging && s->charge_current_ma
            ? s->charge_current_ma * 16 - 1 : 0;
    }
    s->regs[0x4214/4] = s->battery_mv * 1024 / 300;
    s->regs[0x421c/4] = s->soc_temperature_adc; /* default nominal 25 C ADC input */
    if (channels & 4) {
        s->regs[0x4218 / 4] = s->charger_present ? DIV_ROUND_UP(5000 * 4096, 6000) - 1 : 0;
    }
    s->regs[0x4208/4] |= channels;
    qemu_set_irq(s->adc_irq, !!(s->regs[0x4204/4] & s->regs[0x4208/4]));
    timer_mod(s->adc_event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+1000000);
}
static uint64_t wp1_soc_read(void *opaque, hwaddr offset, unsigned size)
{
    WP1Probe *s = opaque;
    if (offset == 0xfffe4) return s->battery_percent;
    if (offset == 0x48020 || offset == 0x4c020) {
        unsigned b = offset == 0x48020 ? 0 : 1;
        unsigned n = s->i2c[b].nr - s->i2c[b].rp;
        return (s->regs[offset/4] & 3) | 16 | (n ? n<<8 : 4);
    }
    if (offset == 0x48014 || offset == 0x4c014) {
        unsigned b = offset == 0x48014 ? 0 : 1;
        if (s->i2c[b].rp < s->i2c[b].nr) return s->i2c[b].rx[s->i2c[b].rp++];
        return 0;
    }
    if (offset >= 0xc014 && offset <= 0xc01c) wp1_rtc_update(s);
    if (offset >= 0x68210 && offset <= 0x68228) return 0;
    if (offset >= 0x800c && offset <= 0x8038) return 0;
    if (offset >= 0xc100 && offset <= 0xc188) {
        WP1Timer *t = &s->timers[(offset - 0xc100) / 0x20];
        unsigned reg = (offset - 0xc100) % 0x20;
        return reg == 0 ? t->control : reg == 4 ? t->target : wp1_timer_count(t);
    }
    if ((offset == 0x168 || offset == 0x16c) &&
        (s->regs[0x168 / 4] & 1) &&
        qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) >= s->calibration_deadline) {
        s->regs[0x168 / 4] |= 16;
        s->regs[0x16c / 4] = (uint64_t)(s->regs[0x168 / 4] >> 8) * 32000000 / 32768;
    }
    if (offset == 0x4118 || offset == 0x4010) wp1_pmu_update(s);
    if (offset == 0x4010) return (s->regs[offset / 4] & ~1u) | s->charger_present;
    if (offset == 0x28004) return 0x110;
    if (offset == 0x2800c) {
        if (s->spi_command == 0xec && s->spi_position >= 5) {
            uint64_t addr = (uint64_t)s->spi_address + s->spi_read_position++;
            return addr < 0x2000000 ? ((uint8_t *)memory_region_get_ram_ptr(&s->nor))[addr] : 255;
        }
        if (s->spi_command == 0x9f) return (0x1940ef >> (8 * (s->spi_read_position++ % 3))) & 255;
        if (s->spi_command == 5 || s->spi_command == 0x35 || s->spi_command == 0x15) {
            unsigned i = s->spi_command == 5 ? 0 : s->spi_command == 0x35 ? 1 : 2;
            return ((uint8_t *)memory_region_get_ram_ptr(&s->nor))[0x2000000 + i];
        }
        qemu_log("WP1 unsupported SPI receive command=%02x\n", s->spi_command);
        qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
        return 255;
    }
    if (offset == WP1_DAC_PCM_STAT)
        return (s->regs[offset / 4] & ~0xfffu) | (WP1_DAC_PCM_CAPACITY - s->dac_count);
    if (offset == 0x3c00c) return (1u << 10) | (1u << 5);
    if (offset >= 0x40000 && offset <= 0x40010) {
        unsigned reg = offset - 0x40000;
        uint32_t value = wp1_gps_read(&s->gps, reg);
        if (reg == 0x04) wp1_gps_update(s);
        return value;
    }
    return s->regs[offset / 4];
}
static void wp1_soc_write(void *opaque, hwaddr offset, uint64_t value, unsigned size)
{
    WP1Probe *s = opaque;
    if (offset >= 0x68000 && offset <= 0x68300) if (offset < 0x68200) qemu_log_mask(LOG_UNIMP, "WP1 GPIO %05x=%08x\n", (unsigned)offset, (unsigned)value);
    if ((offset >= 0x48000 && offset <= 0x48028) || (offset >= 0x4c000 && offset <= 0x4c028)) {
        unsigned base = offset & ~0x3fffu, off = offset - base, bus = base == 0x48000 ? 0 : 1;
        if (off == 0x10) {
            if (s->i2c[bus].nt < 256) s->i2c[bus].tx[s->i2c[bus].nt++] = value;
            else { error_report("WP1 I2C TX overflow"); qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); }
        }
        if (off == 8) s->regs[offset/4] &= ~value;
        else if (off == 0x1c) {
            if (value & 4) s->i2c[bus].nt = 0;
            if (value & 2) s->i2c[bus].nr = s->i2c[bus].rp = 0;
            s->regs[offset/4] = value & ~6u;
        } else s->regs[offset/4] = value;
        if (off == 0x18 && (value & 0x8000)) {
            unsigned n=s->i2c[bus].nt, count=s->regs[(base+0x24)/4];
            uint8_t *tx=s->i2c[bus].tx;
            unsigned as=(value>>1)&7;
            bool restart=value&16, read=n && (tx[restart && as<n ? as : 0]&1);
            bool ack=n && (tx[0]>>1)==0x15 && count<=256 && as<=n;
            s->i2c[bus].nr=s->i2c[bus].rp=0;
            if (ack) {
                if (restart && as>1) s->touch_reg=tx[1];
                if (read) {
                    for (unsigned i=0;i<count;i++) s->i2c[bus].rx[i]=s->touch_regs[s->touch_reg++];
                    s->i2c[bus].nr=count;
                } else if (n>as) {
                    s->touch_reg=tx[as];
                    for (unsigned i=as+1;i<n;i++) s->touch_regs[s->touch_reg++]=tx[i];
                }
            }
            qemu_log_mask(LOG_UNIMP, "WP1 I2C bus=%u addr=%02x read=%u reg=%02x count=%u ack=%u\n",bus,n?tx[0]>>1:255,read,s->touch_reg,count,ack);
            s->i2c[bus].nt=0;
            s->regs[(base+8)/4]=ack?0x94:0x95;
            s->regs[(base+0x20)/4]=ack?1:3;
            s->regs[offset/4]&=~0x8000u;
        }
        qemu_set_irq(s->i2c_irq[bus], !!((s->regs[base / 4] & 0x40) && (s->regs[(base + 8) / 4] & 4)));
        return;
    }
    if ((offset >= 0x88000 && offset <= 0x881d4) || (offset >= 0x8c000 && offset <= 0x8c1d4)) {
        unsigned base = offset & ~0x3fffu, off = offset - base, bus = base == 0x88000 ? 0 : 1;
        uint32_t *r = &s->regs[base / 4];
        if (off == 4 || off == 0x14) r[off / 4] &= ~value;
        else r[off / 4] = value;
        if (!off && (value & 2)) { r[0] &= ~2u; r[1] |= 0x109; }
        if (off >= 0x100 && ((off & 63) == 8 || (off & 63) == 12)) s->i2cmt_position[bus][(off-0x100)/64]=0;
        if (off >= 0x100 && !(off & 63) && (value & 0x80000000)) {
            unsigned task = (off - 0x100) / 64;
            if (!wp1_sensor_transfer(s,bus,task,r)) {
            r[(off + 16) / 4] = r[(off + 12) / 4];
            r[5] |= 1u << (8 + task);
            qemu_log_mask(LOG_UNIMP, "WP1 I2CMT absent slave NACK bus=%u task=%u ctl=%08x dma=%08x addr=%08x len=%u\n", bus, task, (unsigned)value, r[(off+4)/4], r[(off+8)/4], r[(off+12)/4]);
            }
        }
        qemu_set_irq(s->i2cmt_irq[bus], !!((r[4] & r[5]) || ((r[0] & 0x40) && (r[1] & 8))));
        return;
    }    if (offset == 0x6c400) {
        if (value & 0x10001) { qemu_log("WP1 DE rotate/fill unsupported\n"); qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); }
        s->regs[offset / 4] = (value & ~128u) | (s->regs[offset / 4] & 128 & ~value); return;
    }
    if (offset == 0x20400) {
        uint32_t old = s->regs[offset / 4];
        s->regs[offset / 4] = value & 0x7fffffff;
        if ((value & 9) == 9 && !(old & 1)) {
            uint32_t random[2];
            qemu_guest_getrandom_nofail(random, sizeof(random));
            s->regs[0x20404 / 4] = random[0];
            s->regs[0x20408 / 4] = random[1];
            s->regs[offset / 4] |= 0x80000000;
        }
        return;
    }
    if (offset == 0x2c028) { s->regs[offset / 4] &= ~value; return; }
    if (offset == 0x2c004) return;
    if (offset == 0x2c008 && s->regs[0x2c020 / 4] == 0xc0 && s->regs[0x2c024 / 4] == 2) {
        /* Stock PSRAM mode-register write; coherent RAM has no refresh latency. */
        s->regs[0x2c028 / 4] |= 1;
    }
    if (offset == 0x6c30c) { s->regs[offset / 4] &= ~value; qemu_set_irq(s->de_irq, !!(s->regs[0x6c00c / 4] & s->regs[offset / 4])); return; }
    if (offset == 0x6c020 && (value & 1)) {
        if (wp1_de_fill(s) || wp1_de_copy(s) || wp1_de_blend565(s) || wp1_de_display565(s)) return;
        for (unsigned i = 0; i < 0x340; i += 4)
            if (s->regs[(0x6c000 + i) / 4]) qemu_log("WP1 DE %03x=%08x\n", i, s->regs[(0x6c000 + i) / 4]);
        qemu_log("WP1 display engine render pending implementation\n");
        qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
        return;
    }    if (offset == 0x10104) { s->regs[offset / 4] &= ~value; return; }
    if (offset == 0x64020 && (s->regs[0x6402c / 4] & 0x10000000)) {
        unsigned cmd = (s->regs[0x64034 / 4] >> 8) & 255;
        qemu_log_mask(LOG_UNIMP, "WP1 panel command=%02x value=%08x\n", cmd, (unsigned)value);
        if (cmd == 0xfe) s->panel_page = value;
        if (s->panel_page == 0) {
        if (cmd == 0x29) { s->panel_on = true; timer_mod(s->panel_te, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+16666667); }
        if (cmd == 0x28) s->panel_on = false;
        if (cmd == 0x10) s->panel_sleep = true;
        if (cmd == 0x11) s->panel_sleep = false;
        if (cmd == 0x51) s->panel_brightness = value;
        if (cmd == 0x2a) { s->panel_x0 = value >> 16; s->panel_x1 = value; }
        if (cmd == 0x2b) { s->panel_y0 = value >> 16; s->panel_y1 = value; }
        if (cmd == 0x10 || cmd == 0x11 || cmd == 0x28 || cmd == 0x29 || cmd == 0x51) wp1_panel_present(s);
        }
    }
    if (offset == 0x64048) { s->regs[offset/4] &= ~value; qemu_set_irq(s->lcd_irq, !!(s->regs[offset/4] & 8)); return; }
    if (offset == 0x6402c && (value & 0x80000000)) {
        if (((value >> 10) & 3) == 1) {
            s->regs[offset/4] = value;
            wp1_de_display_complete(s);
            return;
        }
        unsigned w = (s->regs[0x64008/4] & 65535)+1, h = (s->regs[0x64008/4] >> 16)+1;
        uint32_t src = s->regs[0x1c208/4], ctl = s->regs[0x1c200/4];
        unsigned pitch = (ctl & 0x1000000) ? s->regs[0x1cc08/4] : w*2;
        unsigned x0 = s->panel_x0 >= 44 ? s->panel_x0-44 : 65535, y0 = s->panel_y0;
        if ((ctl != 0x01009600 && ctl != 0x00009600) || x0+w>410 || y0+h>502 ||
            pitch<w*2 || pitch>16384 || !wp1_de_ram(src,(uint64_t)(h-1)*pitch+w*2)) {
            qemu_log("WP1 LCD unsupported transfer ctl=%08x dma=%08x src=%08x w=%u h=%u pitch=%u xy=%u,%u\n", (unsigned)value,ctl,src,w,h,pitch,x0,y0);
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC); return;
        }
        uint8_t row[820];
        for (unsigned y=0;y<h;y++) {
            if (address_space_read(&address_space_memory,src+y*pitch,MEMTXATTRS_UNSPECIFIED,row,w*2)!=MEMTX_OK) return;
            for (unsigned x=0;x<w;x++) {
                unsigned c=lduw_le_p(row+x*2), rr=(c>>11)&31,gg=(c>>5)&63,bb=c&31;
                s->framebuffer[(y0+y)*410+x0+x]=((rr*255/31)<<16)|((gg*255/63)<<8)|(bb*255/31);
            }
        }
        wp1_panel_present(s);
        s->regs[offset/4]=value&~0x80000000u;
        s->regs[0x64048/4]|=8;
        wp1_dma_complete(&s->dma[1]);
        qemu_set_irq(s->lcd_irq, !!(value & 0x40000000));
        qemu_log_mask(LOG_UNIMP, "WP1 LCD pixels %ux%u at %u,%u\n",w,h,x0,y0);
        return;
    }
    if (offset == 0xc000) {
        wp1_rtc_update(s);
        s->regs[offset / 4] = (value & ~1u) | (s->regs[offset / 4] & 1 & ~value);
        return;
    }
    if (offset == 0xc004) { s->regs[offset / 4] = value == 0xa596 ? 0x5a69 : value; return; }
    if (offset >= 0xc014 && offset <= 0xc01c) s->rtc_epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    if (offset == 0x14004 || offset == 0x18004) { s->regs[offset / 4] = 0; return; }
    if (offset == 0x28000) {
        bool selected = !(value & 8);
        if (selected && !s->spi_selected) { s->spi_command = 0; s->spi_position = 0; s->spi_address = 0; s->spi_read_position = 0; }
        unsigned erase_size = wp1_spi_erase_size(s->spi_command);
        if (!selected && s->spi_selected && erase_size &&
            s->spi_position == 1 + wp1_spi_address_bytes(s)) {
            uint8_t *nor = memory_region_get_ram_ptr(&s->nor);
            if ((nor[0x2000000] & 2) && s->spi_address < 0x2000000) memset(nor + (s->spi_address & ~(erase_size-1)), 255, erase_size);
            nor[0x2000000] &= ~2;
        }
        if (!selected && s->spi_selected && wp1_spi_is_program(s->spi_command))
            ((uint8_t *)memory_region_get_ram_ptr(&s->nor))[0x2000000] &= ~2;
        s->spi_selected = selected;
    }
    if (offset == 0x28008) {
        uint8_t *nor = memory_region_get_ram_ptr(&s->nor);
        unsigned pos = s->spi_position++;
        if (!pos) {
            s->spi_command = value & 255;
            qemu_log_mask(LOG_UNIMP, "WP1 SPI command=%02x\n", s->spi_command);
            if (s->spi_command == 6) nor[0x2000000] |= 2;
            else if (s->spi_command == 4) nor[0x2000000] &= ~2;
            else if (s->spi_command == 0xb7) s->spi_four_byte = true;
            else if (s->spi_command == 0xb9) s->spi_asleep = true;
            else if (s->spi_command == 0xab) s->spi_asleep = false;
            else if (s->spi_command == 0xe9) s->spi_four_byte = false;
            else if (!wp1_spi_erase_size(s->spi_command) && s->spi_command != 0xec && !wp1_spi_is_program(s->spi_command) && s->spi_command != 5 && s->spi_command != 0x35 &&
                     s->spi_command != 0x75 && s->spi_command != 0x15 && s->spi_command != 0x9f && s->spi_command != 0x7a && s->spi_command != 0xff) {
                qemu_log("WP1 unsupported SPI command=%02x\n", s->spi_command);
                qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
            }
        } else if (wp1_spi_is_program(s->spi_command) || wp1_spi_erase_size(s->spi_command) || s->spi_command == 0xec) {
            unsigned address_bytes = wp1_spi_address_bytes(s);
            if (pos <= address_bytes) s->spi_address = (s->spi_address << 8) | (value & 255);
            else if (wp1_spi_is_program(s->spi_command) && (nor[0x2000000] & 2)) {
                unsigned addr = (s->spi_address & ~255u) | ((s->spi_address + pos - address_bytes - 1) & 255);
                if (addr < 0x2000000) nor[addr] &= value;
            }
        }
        return;
    }
    if (offset == 0x3014) { s->regs[offset / 4] &= ~value; qemu_set_irq(s->dsp_irq, !!(s->regs[offset / 4] & 1)); qemu_set_irq(s->dsp_buffer_irq, !!(s->regs[offset / 4] & 2)); return; }
    if (offset == 0x1c000) { s->regs[offset / 4] &= ~value; wp1_dma_irq(s); return; }
    if (offset == 0x1c004) { s->regs[offset / 4] = value; wp1_dma_irq(s); return; }
    if (offset >= 0x1c100 && offset <= 0x1ca1c && (offset & 255) == 4) {
        unsigned base = offset & ~255u;
        if (value & 1) wp1_dma_start(s, base);
        else {
            WP1DMA *d = &s->dma[(base - 0x1c100) / 256];
            timer_del(d->event);
            d->capture_bytes = 0;
            d->dac_waiting = false;
            s->regs[offset / 4] = 0;
        }
        return;
    }

    if (offset >= 0xc014 && offset <= 0xc01c) wp1_rtc_update(s);
    if (offset >= 0x68210 && offset <= 0x68218) {
        s->regs[(offset - 0x10) / 4] |= value;
        if (offset == 0x68214) wp1_gps_gpio_update(s);
        return;
    }
    if (offset >= 0x68220 && offset <= 0x68228) {
        s->regs[(offset - 0x20) / 4] &= ~value;
        if (offset == 0x68224) wp1_gps_gpio_update(s);
        return;
    }
    if (offset >= 0x68300 && offset <= 0x6830c) {
        s->regs[offset/4] = (value & ~0x1000000u) | (s->regs[offset/4] & 0x1000000 & ~value);
        return;
    }
    if (offset >= 0x68240 && offset <= 0x68248) {
        s->regs[offset / 4] &= ~value;
        wp1_gpio_irq(s);
        return;
    }
    if (offset >= 0x68230 && offset <= 0x68238) return;
    if (offset == 0x5c04c) {
        uint32_t old = s->regs[offset / 4];
        uint32_t count = (old & 0x10000000) || !(value & 0x10000000) ? old & 0xfffffff : 0;
        s->regs[offset / 4] = count | (value & 0x30000000) | (old & 0x40000000 & ~value);
        return;
    }
    if (offset == 0x5c050) return;
    if (offset == 0x5c034) {
        uint32_t old = s->regs[offset / 4];
        uint32_t count = (old & 0x10000) || !(value & 0x10000) ? old & 0xffff : 0;
        s->regs[offset / 4] = count | (value & 0x30000) | (old & 0x40000 & ~value);
        return;
    }
    if (offset == WP1_DAC_PCM_CTL || offset == WP1_DAC_PCM_STAT ||
        offset == WP1_DAC_PCM_COUNT) {
        uint32_t *reg = &s->regs[offset / 4];
        if (offset == WP1_DAC_PCM_STAT)
            *reg &= ~(value & 0xf0000);
        else if (offset == WP1_DAC_PCM_COUNT)
            *reg = ((value & 0x10000) ? (*reg & 0xffff) : 0) |
                   (value & 0x30000) | (*reg & ~value & 0x40000);
        else
            *reg = value;
        wp1_dac_irqs(s);
        return;
    }
    if (offset == WP1_DAC_DIGCTL) {
        unsigned old = s->regs[offset / 4];
        s->regs[offset / 4] = value;
        if (!(value & 1)) {
            timer_del(s->dac_timer);
        } else if (!(old & 1) && s->dac_count) {
            s->dac_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000;
            timer_mod(s->dac_timer, s->dac_deadline);
        }
        return;
    }
    if (offset == WP1_DAC_FIFOCTL && !(value & 1)) {
        if (s->dac_samples)
            qemu_log_mask(LOG_GUEST_ERROR, "WP1 DAC stop played=%" PRIu64 " queued=%u host_dropped=%" PRIu64 "\n",
                          s->dac_samples, s->dac_count, s->dac_host_dropped);
        s->dac_count = 0;
        timer_del(s->dac_timer);
        for (unsigned i = 0; i < G_N_ELEMENTS(s->dma); i++) {
            if (s->dma[i].dac_waiting) {
                s->dma[i].dac_waiting = false;
                s->regs[(0x1c104 + i * 256) / 4] = 0;
            }
        }
    }
    if (offset == 0x5c008) { s->regs[offset / 4] &= ~(value & 0x01800080); return; }
    if (offset == 0x5c018) { s->regs[offset / 4] &= ~(value & 0xf0000); return; }
    if (offset == 0x8000) {
        s->regs[offset / 4] = (value & ~7u) | 1;
        return;
    }
    if (offset == 0x800c) {
        s->regs[0x8000 / 4] = (s->regs[0x8000 / 4] & ~2u) | (value == 0x4b4559 ? 2 : 0);
        return;
    }
    if (offset > 0x800c && offset <= 0x8038) return;
    if (offset == 0x4208) {
        s->regs[offset / 4] &= ~value;
        s->adc_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000;
        return;
    }
    if (offset == 0x4200) {
        s->regs[offset/4] = value;
        if (value & 0x4f) timer_mod(s->adc_event, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+1000000);
        else timer_del(s->adc_event);
        return;
    }
    if (offset == 0x4204) { s->regs[offset/4] = value; qemu_set_irq(s->adc_irq, !!(value & s->regs[0x4208/4])); return; }
    if (offset == 0x4214) return;
    if (offset == 0x4010) { wp1_pmu_update(s); s->regs[offset/4] &= ~(value & (1u<<12)); return; }
    if (offset == 0x4118) {
        wp1_pmu_update(s);
        uint32_t old = s->regs[offset/4];
        s->regs[offset/4] = (value & 0xfc000000u) | (old & 0x03ffffffu);
        if ((old ^ value) & (1u<<26)) s->pmu_epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        return;
    }
    if (offset >= 0xc100 && offset <= 0xc188) {
        wp1_timer_write(&s->timers[(offset - 0xc100) / 0x20], (offset - 0xc100) % 0x20, value);
        return;
    }
    if (offset >= 0x1040 && offset <= 0x1050) {
        WP1Timer *t = &s->timers[(offset - 0x1040) / 4];
        if (value != 0 && value != 1 && value != 4) {
            error_report("Unsupported WP1 timer clock %x", (unsigned)value);
            qemu_system_shutdown_request(SHUTDOWN_CAUSE_GUEST_PANIC);
            return;
        }
        t->count = wp1_timer_count(t);
        t->epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        /* Source 1 is provisional CPU-clock coupling; validate against timer4 calibration. */
        t->rate = value == 4 ? 32768 : value == 1 ? clock_get_hz(s->clock) : 32000000;
        wp1_timer_schedule(t);
    }
    if (offset == 0x168) {
        s->regs[offset / 4] = value & ~16u;
        s->regs[0x16c / 4] = 0;
        s->calibration_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) +
                                 ((uint64_t)(value >> 8) * 1000000000 + 32767) / 32768;
        return;
    }
    if (offset == 0x16c) return;
    if (offset == 0x4114) {
        s->regs[offset / 4] &= ~value;
        wp1_pmu_irq(s);
        return;
    }
    if (offset == 0xc020) {
        uint32_t old = s->regs[offset / 4];
        uint32_t pending = (old & 64) & ~(value & 64);
        s->regs[offset / 4] = (value & 62) | pending;
        qemu_set_irq(s->watchdog_irq, !!(pending && (value & 32)));
        if (!(value & 16)) timer_del(s->watchdog);
        else if (!(old & 16) || (value & 1) || ((old ^ value) & 14)) {
            timer_mod(s->watchdog, qemu_clock_get_ms(QEMU_CLOCK_VIRTUAL) +
                      (176u << ((value >> 1) & 7)));
        }
        return;
    }
    if (offset == 0x301c) { s->regs[offset/4] &= ~value; qemu_set_irq(s->bt_irq, !!s->regs[offset/4]); return; }
    if (offset == 0x3000 && (value & 1) && s->dsp.phase) {
        uint8_t *mail = (uint8_t *)memory_region_get_ram_ptr(&s->heap_sram) + WP1_DSP_CPU_MAIL;
        unsigned message = ldl_le_p(mail);
        if (message & WP1_DSP_BUSY) {
            unsigned id = message & 0xffff;
            stl_le_p(mail, id | WP1_DSP_ACK |
                      (id == 7 && ldl_le_p(mail + 8) <= 1 ? WP1_DSP_DONE : WP1_DSP_FAIL));
        }
        return;
    }
    if (offset == 0x3010) {
        s->regs[offset/4] = value;
        if ((value & 1) && s->bt_external) {
            if (!wp1_bt_send_h4(&s->bt, memory_region_get_ram_ptr(&s->heap_sram), &s->bt_backend))
                wp1_external_bt_fault("malformed outgoing packet or disconnected backend");
            return;
        }
        if ((value & 1) && wp1_bt_service(&s->bt, memory_region_get_ram_ptr(&s->heap_sram))) {
            s->regs[0x301c/4] = 1; qemu_set_irq(s->bt_irq, 1);
        }
        return;
    }
    if (offset == 4) {
        uint32_t old=s->regs[offset/4];
        if (!(value & 1)) {
            wp1_dsp_reset(s);
        } else if (!(old & 1) && s->dsp.storage &&
                   (s->regs[0x1008 / 4] & 1) && s->regs[0x80 / 4] == 0x8e) {
            wp1_dsp_start(s);
        }

        if (!(value & (1u<<24))) { s->bt.ready=false; s->bt.rx=s->bt.tx=0; s->regs[0x301c/4]=0; qemu_set_irq(s->bt_irq,0); }
        else if (!(old & (1u<<24)) && wp1_bt_boot(&s->bt,memory_region_get_ram_ptr(&s->heap_sram))) {
            s->regs[0x301c/4]=1; qemu_set_irq(s->bt_irq,1);
        }
    }
    if (offset == 0 || offset == 4) {
        uint32_t asserted = s->regs[offset / 4] & ~value;
        if (offset == 0) {
            for (unsigned i = 0; i < 3; i++) {
                if (!(asserted & (1u << (24 + i)))) continue;
                if (!i) { s->uart_control = 0; s->uart_baud = 0; }
                else if (i == 1) memset(&s->regs[0x3c000 / 4], 0, 0x14);
                else { wp1_gps_reset_uart(&s->gps); wp1_gps_update(s); }
            }
        }
    }
    if (offset == 0x28004) return;
    if (offset == 0x3c00c) return;
    if (offset >= 0x40000 && offset <= 0x40010) {
        unsigned reg = offset - 0x40000;
        if (reg == 0x08) qemu_log_mask(LOG_UNIMP, "WP1 UART2 TX %02x\n", (unsigned)value & 255);
        wp1_gps_write(&s->gps, reg, value);
        if (reg == 0x00) wp1_gps_update(s);
        return;
    }
    if (offset == 0x3c008) {
        qemu_log_mask(LOG_UNIMP, "WP1 UART1 TX %02x\n", (unsigned)value & 255);
        return;
    }
    if (offset == 0xa0) return;
    if (offset >= 0x90000 && offset <= 0x9003c) {
        if (offset == 0x90008 || offset == 0x9000c) {
            s->regs[offset / 4] &= ~value;
            return;
        }
    }
    if (offset == 0x4108) value = (value & ~(1u<<17)) | (s->power_key ? 1u<<17 : 0);
    s->regs[offset / 4] = value;
    if (offset >= 0x60400 && offset <= 0x60418) wp1_motor_update(s);
    if (offset == 0x68204) wp1_gps_gpio_update(s);
    if (offset == 0x4040) wp1_pmu_irq(s);
    if (offset == 0x1000 || offset == 0x120) wp1_update_clock(s);
}
static const MemoryRegionOps wp1_soc_ops = {
    .read = wp1_soc_read, .write = wp1_soc_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 4, .max_access_size = 4,
               .accepts = wp1_soc_accepts },
};
static void wp1_probe_reset(void *opaque)
{
    WP1Probe *s = opaque;
    wp1_dsp_reset(s);
    wp1_pmu_update(s);
    uint32_t counter8hz = s->regs[0x4118/4];
    uint32_t retention[6];
    memcpy(retention, &s->regs[0xc030/4], sizeof(retention));
    memset(s->regs, 0, sizeof(s->regs));
    if (s->web_audio) {g_byte_array_set_size(s->web_audio,12);s->web_audio_end=0;s->web_audio_rate=0;s->web_audio_epoch++;s->web_audio_dirty=false;}
    wp1_gps_power(&s->gps, false);
    wp1_gps_reset_uart(&s->gps);
    wp1_gps_update(s);
    s->regs[0x4118/4] = counter8hz;
    memcpy(&s->regs[0xc030/4], retention, sizeof(retention));
    memset(s->usb_phy_regs, 0, sizeof(s->usb_phy_regs));
    memset(s->i2cmt_position,0,sizeof(s->i2cmt_position));
    wp1_vc9202_init(&s->vc,qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL),s->optical[4]>=0, s->optical[4]>=0?s->optical[4]:0);
    memset(s->stk_regs,0,sizeof(s->stk_regs)); s->stk_regs[0x0f]=3;
    memset(s->i2c,0,sizeof(s->i2c));
    memset(s->touch_regs,0,sizeof(s->touch_regs));
    s->touch_regs[0xa7]=0xb7; /* synthetic CST820 identity, not physical ID evidence */
    s->touch_regs[0xa8]=0x11; s->touch_regs[0xa9]=3; s->touch_reg=0;
    s->spi_selected = false; s->spi_four_byte = false; s->spi_asleep = false;
    s->power_key = false; qemu_set_irq(s->pmu_irq,0);
    s->panel_on = s->panel_sleep = s->de_display_pending = false;
    s->panel_page = 0; s->panel_brightness = 255;
    memset(s->panel_pixels, 0, sizeof(s->panel_pixels));
    for (unsigned i=0;i<2;i++) { qemu_set_irq(s->i2c_irq[i],0); qemu_set_irq(s->i2cmt_irq[i],0); }
    qemu_set_irq(s->de_irq,0); qemu_set_irq(s->lcd_irq,0);
    s->regs[0x120 / 4] = 0x98;
    s->regs[0x4030 / 4] = 0x80000000;
    /* Revision B profile: the supplied SDFS contains bttbl_b.bin. */
    s->regs[0xa0 / 4] = 1;
    /* Boot initiated by the power key, not a first battery insertion. */
    s->regs[0x4114 / 4] = 1;
    /* Existing-battery boot state: stock 0x100954f0 checks these retention flags. */
    s->regs[0x4110 / 4] = 0xc0000000;
    s->regs[0x2c004 / 4] = 2;
    s->regs[0xc01c / 4] = (26 << 16) | (12 << 8) | 9;
    s->rtc_epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    s->regs[0x5c018 / 4] = 0x800;
    s->regs[0x5c008 / 4] = 0x00200020;
    s->regs[0x10304 / 4] = 0x10000;
    uint32_t *boot = memory_region_get_ram_ptr(&s->sram);
    boot[1] = cpu_to_le32(0x20001000);
    boot[2] = cpu_to_le32(0x10000);
    boot[9] = cpu_to_le32(0x1000);
    boot[10] = cpu_to_le32(0x10000);
    boot[11] = cpu_to_le32(0x19b880);
    wp1_update_clock(s);
    for (unsigned i = 0; i < 10; i++) {
        timer_del(s->dma[i].event);
        s->dma[i].capture_bytes = 0;
        s->dma[i].half_pending = false;
        s->dma[i].dac_waiting = false;
        qemu_set_irq(s->dma[i].irq, 0);
    }
    s->bt.ready=false; s->bt.rx=s->bt.tx=0; s->bt_rx_len=0; timer_del(s->bt_rx_timer); qemu_set_irq(s->bt_irq,0);
    s->dac_samples = 0;
    s->dac_head = s->dac_count = 0;
    timer_del(s->dac_timer);
    wp1_dac_irqs(s);
    if (s->dac_voice)
        AUD_set_active_out(s->dac_voice, 0);
    if (s->dac_host_pcm)
        g_byte_array_set_size(s->dac_host_pcm, 0);
    s->mic_phase = 0;
    for (unsigned i = 0; i < 5; i++) {
        WP1Timer *t = &s->timers[i];
        timer_del(t->event);
        t->control = t->target = t->count = 0;
        t->rate = 32000000;
        t->epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        qemu_set_irq(t->irq, 0);
    }
    timer_del(s->touch_sample);
    s->optical_irq_level = false;
    timer_mod(s->optical_timer,qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+1000000);
    timer_del(s->panel_te); qemu_set_irq(s->gpio_irq, 0);
    timer_del(s->adc_event); qemu_set_irq(s->adc_irq, 0);
    timer_del(s->watchdog);
    qemu_set_irq(s->watchdog_irq, 0);
}

static void wp1_touch_sample(void *opaque)
{
    WP1Probe *s=opaque;
    if (!s->touch_regs[2]) return;
    if (s->regs[0x68024/4] & 0x02000000) {
        s->regs[0x68240/4]|=1u<<8; wp1_gpio_irq(s);
    }
    timer_mod(s->touch_sample,qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+10000000);
}
static void wp1_touch_event(void *opaque,int x,int y,int wheel,int buttons)
{
    WP1Probe *s=opaque;
    bool power = !!(buttons & 2);
    if (power != s->power_key) {
        s->power_key = power;
        if (power) { s->regs[0x4108/4] |= 1u<<17; s->regs[0x4114/4] |= 2; }
        else s->regs[0x4108/4] &= ~(1u<<17);
        wp1_pmu_irq(s);
        qemu_log_mask(LOG_UNIMP, "WP1 power button down=%u\n", power);
        if (!(buttons & 1) && !s->touch_regs[2]) return;
    }
    x=CLAMP(x,0,32767)*409/32767; y=CLAMP(y,0,32767)*501/32767;
    s->touch_regs[1]=0; s->touch_regs[2]=!!(buttons&1);
    s->touch_regs[3]=((buttons&1)?0:0x40)|(x>>8); s->touch_regs[4]=x;
    s->touch_regs[5]=y>>8; s->touch_regs[6]=y;
    qemu_log_mask(LOG_UNIMP, "WP1 touch x=%d y=%d down=%u\n",x,y,!!(buttons&1));
    s->regs[0x68240/4]|=1u<<8; wp1_gpio_irq(s);
    timer_del(s->touch_sample);
    if (buttons&1) timer_mod(s->touch_sample,qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)+10000000);
}
static void wp1_display_update(void *opaque)
{
    WP1Probe *s=opaque;
    DisplaySurface *surface=qemu_console_surface(s->console);
    wp1_panel_present(s);
    for (unsigned y=0;y<502;y++)
        memcpy(surface_data(surface)+y*surface_stride(surface),s->panel_pixels+y*410,410*4);
    dpy_gfx_update(s->console,0,0,410,502);
}
static const GraphicHwOps wp1_display_ops = { .gfx_update=wp1_display_update };

#include "wp1-web-bridge.h"

static void wp1_probe_ram(MachineState *machine, MemoryRegion *region,
                          const char *name, hwaddr base, uint64_t size)
{
    memory_region_init_ram(region, NULL, name, size, &error_fatal);
    memory_region_add_subregion(get_system_memory(), base, region);
}

static uint64_t wp1_usb_phy_read(void *opaque, hwaddr offset, unsigned size)
{
    WP1Probe *s = opaque;
    uint64_t value = 0;
    for (unsigned i = 0; i < size; i++) {
        uint8_t v = offset + i >= sizeof(s->usb_phy_regs) || offset + i == 2 ? 0 : s->usb_phy_regs[offset + i];
        value |= (uint64_t)v << (8 * i);
    }
    return value;
}
static void wp1_usb_phy_write(void *opaque, hwaddr offset, uint64_t value, unsigned size)
{
    WP1Probe *s = opaque;
    for (unsigned i = 0; i < size; i++)
        if (offset + i < sizeof(s->usb_phy_regs) && offset + i != 2)
            s->usb_phy_regs[offset + i] = value >> (8 * i);
}
static const MemoryRegionOps wp1_usb_phy_ops = {
    .read = wp1_usb_phy_read, .write = wp1_usb_phy_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 4, .unaligned = true },
    .impl = { .min_access_size = 1, .max_access_size = 4, .unaligned = true },
};
static void wp1_probe_init(MachineState *machine)
{
    WP1Probe *s = g_new0(WP1Probe, 1);
    s->accel_mg[2] = 1000;
    s->battery_mv = 4100;
    s->ntc_adc = 6000;
    s->optical[4] = -1;
    s->soc_temperature_adc = (4532-250)*1024/1751;
    const char *inputs[] = {"accel-x-mg", "accel-y-mg", "accel-z-mg", "battery-mv", "charger-present", "charge-current-ma", "ntc-adc", "mic-amplitude", "soc-temperature-adc", "optical-ppg0", "optical-ppg1", "optical-proximity", "optical-bio", "optical-revision", "optical-clear-events"};
    for (unsigned i = 0; i < G_N_ELEMENTS(inputs); i++) {
        object_property_add(OBJECT(machine), inputs[i], "int",
                            wp1_input_get, wp1_input_set, NULL, s);
    }
    s->gps_inputs[0] = 125666667;
    s->gps_inputs[1] = 452000000;
    s->gps_inputs[2] = 12;
    s->gps_inputs[3] = 1;
    for (unsigned i = 0; i < G_N_ELEMENTS(wp1_gps_input_names); i++) {
        object_property_add(OBJECT(machine), wp1_gps_input_names[i], "int",
                            wp1_input_get, wp1_input_set, NULL, s);
    }
    DeviceState *cpu = qdev_new(TYPE_ARMV7M);
    Clock *clock = clock_new(OBJECT(machine), "cpuclk");
    s->clock = clock;
    clock_set_hz(clock, 4000000);
    wp1_probe_ram(machine, &s->rom, "wp1.unverified-rom", 0, 0x10000);
    wp1_probe_ram(machine, &s->nor, "wp1.virtual-nor-backing", 0x20000000, 0x2001000);
    memset(memory_region_get_ram_ptr(&s->nor), 255, 0x2000000);
    memory_region_init_alias(&s->flash, NULL, "wp1.virtual-xip", &s->nor, 0x10000, 0x1ff0000);
    memory_region_add_subregion(get_system_memory(), 0x10000000, &s->flash);
    wp1_probe_ram(machine, &s->sram, "wp1.startup-sram", 0x01000000, 0x1b800);
    wp1_probe_ram(machine, &s->psram, "wp1.provisional-psram", 0x18000000, 0x800000);
    memory_region_init_alias(&s->psram_uncached, NULL, "wp1.psram-uncached", &s->psram, 0, 0x800000);
    memory_region_add_subregion(get_system_memory(), 0x1c000000, &s->psram_uncached);
    memory_region_init_alias(&s->nor_uncached, NULL, "wp1.nor-uncached", &s->nor, 0x10000, 0x1ff0000);
    memory_region_add_subregion(get_system_memory(), 0x14000000, &s->nor_uncached);
    wp1_probe_ram(machine, &s->heap_sram, "wp1.heap-sram", 0x01068000, 0x4000);
    /* Stock sensor initializer 0x10033570 copies data and clears through 0x0107a520. */
    wp1_probe_ram(machine, &s->sensor_sram, "wp1.sensor-sram", 0x01075000, 0x5520);
    /* Stock 0x1000af44 initializes data/BSS through 0x01071d04. */
    wp1_probe_ram(machine, &s->sensor_work, "wp1.sensor-work", 0x01070000, 0x1d04);
    wp1_probe_ram(machine, &s->dsp_ptcm, "wp1.dsp-ptcm", 0x01140000, 0x4000);
    wp1_probe_ram(machine, &s->dsp_dtcm, "wp1.dsp-dtcm", 0x01100000, 0x18000);
    wp1_probe_ram(machine, &s->dsp_ext, "wp1.dsp-external", 0x01040000, 0x28000);
    wp1_probe_ram(machine, &s->dsp_shared_tail, "wp1.dsp-shared-tail", 0x0106c000, 0x4000);
    wp1_probe_ram(machine, &s->bt_table, "wp1.bt-table", 0x01200000, 0x7038);
    memory_region_init_io(&s->soc, NULL, &wp1_soc_ops, s, "wp1.startup-registers", 0x100000);
    memory_region_add_subregion(get_system_memory(), 0x40000000, &s->soc);
    memory_region_init_io(&s->uart, NULL, &wp1_uart_ops, s, "wp1.console-only", 0x14);
    memory_region_add_subregion_overlap(get_system_memory(), 0x40038000, &s->uart, 1);
    memory_region_init_io(&s->usb_phy, NULL, &wp1_usb_phy_ops, s, "wp1.usb-disconnected-phy", 16);
    memory_region_add_subregion_overlap(get_system_memory(), 0x40050420, &s->usb_phy, 1);
    object_property_add_child(OBJECT(machine), "armv7m", OBJECT(cpu));
    qdev_prop_set_string(cpu, "cpu-type", ARM_CPU_TYPE_NAME("cortex-m4"));
    qdev_prop_set_uint32(cpu, "num-irq", 64);
    qdev_prop_set_uint32(cpu, "init-nsvtor", 0x10000200);
    qdev_connect_clock_in(cpu, "cpuclk", clock);
    object_property_set_link(OBJECT(cpu), "memory", OBJECT(get_system_memory()), &error_abort);
    sysbus_realize_and_unref(SYS_BUS_DEVICE(cpu), &error_fatal);
    for (unsigned i = 0; i < 2; i++) s->i2c_irq[i] = qdev_get_gpio_in(cpu, 18 + i);
    for (unsigned i = 0; i < 2; i++) s->i2cmt_irq[i] = qdev_get_gpio_in(cpu, 62 + i);
    s->de_irq = qdev_get_gpio_in(cpu, 49);
    memory_region_init_ram_ptr(&s->framebuffer_debug, NULL, "wp1.debug-framebuffer", sizeof(s->framebuffer), s->framebuffer);
    memory_region_add_subregion(get_system_memory(), 0x23000000, &s->framebuffer_debug);
    memory_region_init_ram_ptr(&s->panel_debug, NULL, "wp1.debug-visible-panel", sizeof(s->panel_pixels), s->panel_pixels);
    memory_region_add_subregion(get_system_memory(), 0x23100000, &s->panel_debug);
    s->console = graphic_console_init(NULL, 0, &wp1_display_ops, s);
    qemu_console_resize(s->console,410,502);
    s->bt_irq = qdev_get_gpio_in(cpu,56);
    s->bt_rx_timer = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_external_bt_rx_drain, s);
    s->motor_log = g_strdup(g_getenv("QEMU_WP1_MOTOR_LOG"));
    s->motor_last = UINT_MAX;
    wp1_motor_update(s);
    Chardev *console_chr = qemu_chr_find("wp1-console");
    if (!console_chr) console_chr = qemu_chr_find("wp1-web-uart");
    if (console_chr) {
        qemu_chr_fe_init(&s->console_backend, console_chr, &error_fatal);
        s->console_external = true;
    }
    Chardev *bt_chr = qemu_chr_find("wp1-hci");
    if (bt_chr) {
        s->bt_external = true;
        qemu_chr_fe_init(&s->bt_backend, bt_chr, &error_fatal);
        qemu_chr_fe_set_handlers(&s->bt_backend, wp1_external_bt_can_read,
            wp1_external_bt_read, NULL, NULL, s, NULL, true);
    }

    s->bt.address[0]=0x02; s->bt.address[5]=0x01;
    s->lcd_irq = qdev_get_gpio_in(cpu,43);
    s->gpio_irq = qdev_get_gpio_in(cpu, 37);
    s->pmu_irq = qdev_get_gpio_in(cpu, 52);
    s->panel_te = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_panel_te, s);
    s->adc_irq = qdev_get_gpio_in(cpu, 51);
    s->adc_event = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_adc_complete, s);
    s->gps_irq = qdev_get_gpio_in(cpu, WP1_GPS_IRQ);
    s->gps_timer = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_gps_receive, s);
    s->watchdog_irq = qdev_get_gpio_in(cpu, 1);
    s->watchdog = timer_new_ms(QEMU_CLOCK_VIRTUAL, wp1_watchdog_expire, s);
    for (unsigned i = 0; i < 5; i++) {
        s->timers[i].irq = qdev_get_gpio_in(cpu, 2 + i);
        s->timers[i].owner = s;
        s->timers[i].index = i;
        s->timers[i].event = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_timer_expire, &s->timers[i]);
    }
    for (unsigned i = 0; i < 10; i++) {
        s->dma[i].owner = s;
        s->dma[i].index = i;
        s->dma[i].irq = qdev_get_gpio_in(cpu, 27 + i);
        s->dma[i].event = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_dma_complete, &s->dma[i]);
    }
    s->dac_irq = qdev_get_gpio_in(cpu, 40);
    s->dac_fifo_irq = qdev_get_gpio_in(cpu, 55);
    s->dac_timer = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_dac_tick, s);
    s->dsp_irq = qdev_get_gpio_in(cpu, 20);
    s->dsp_buffer_irq = qdev_get_gpio_in(cpu, 21);
    s->dsp.timer = timer_new_ns(QEMU_CLOCK_VIRTUAL, wp1_dsp_tick, s);
    const char *dsp_clips = g_getenv("QEMU_WP1_VERIFIED_ACT_BANK");
    if (dsp_clips && !wp1_dsp_load_clips(&s->dsp, dsp_clips)) {
        error_report("Invalid verified ACT bank for WP1 service");
        exit(1);
    }
    const char *audiodev = g_getenv("QEMU_WP1_AUDIODEV");
    if (audiodev) {
        s->dac_card.state = audio_state_by_name(audiodev, &error_fatal);
        if (AUD_register_card("Watch Pro", &s->dac_card, &error_fatal))
            s->dac_host_pcm = g_byte_array_new();
    }
    s->optical_timer=timer_new_ns(QEMU_CLOCK_VIRTUAL,wp1_optical_tick,s);
    s->touch_sample=timer_new_ns(QEMU_CLOCK_VIRTUAL,wp1_touch_sample,s);
    qemu_activate_mouse_event_handler(qemu_add_mouse_event_handler(wp1_touch_event,s,1,"WP1 touch"));
    wp1_web_init(s, machine);
    qemu_register_reset(wp1_probe_reset, s);
    g_autofree char *rom_path = qemu_find_file(QEMU_FILE_TYPE_BIOS, "probe-rom.bin");
    if (!rom_path || load_image_targphys(rom_path, 0, 0x10000) != 0x10000) {
        error_report("Cannot load exact-size research ROM; use -L with its directory");
        exit(1);
    }
    /* Flash is initialized once, not registered as a reset-time ROM image. */
    gchar *flash_data = NULL;
    gsize flash_size = 0;
    if (!machine->firmware || !g_file_get_contents(machine->firmware, &flash_data, &flash_size, NULL) || flash_size != 0x2000000) {
        error_report("Cannot load exact-size synthetic NOR fixture");
        exit(1);
    }
    memcpy(memory_region_get_ram_ptr(&s->nor), flash_data, flash_size);
    g_free(flash_data);
    if (machine->kernel_filename) {
        gchar *app_data = NULL; gsize app_size = 0;
        if (!g_file_get_contents(machine->kernel_filename, &app_data, &app_size, NULL) ||
            app_size < 0x208 || app_size > 0x1a0000) {
            error_report("Invalid WP1 application fixture size"); exit(1);
        }
        memcpy((uint8_t *)memory_region_get_ram_ptr(&s->nor)+0x10000, app_data, app_size);
        g_free(app_data);
    }
    s->battery_percent = UINT32_MAX;
    uint8_t *app = (uint8_t *)memory_region_get_ram_ptr(&s->nor) + 0x10000;
    const uint8_t capacity_entry[] = {0x2d,0xe9,0xf3,0x41,0x29,0x4d,0xb5,0xf8,0x42,0x71};
    g_autofree char *power_rom = NULL;
    gsize power_rom_size = 0;
    uint32_t hook = 0;
    if (g_file_get_contents(rom_path,&power_rom,&power_rom_size,NULL) && power_rom_size == 65536)
        hook = ldl_le_p((uint8_t *)power_rom + 0x68b0);
    uint32_t app_bytes = ldl_le_p(app + 24);
    if ((hook & 1) && hook >= 0x8001 && hook < 0x10000 && app_bytes <= 0x1a0000 - 512 &&
        app_bytes >= 0xb40da && !memcmp(app + 0xb40d0, capacity_entry, sizeof(capacity_entry))) {
        memcpy(app + 0xb40d0, "\xdf\xf8\x00\xf0", 4);
        stl_le_p(app + 0xb40d4, hook);
        uint32_t sum = 0;
        for (uint32_t i = 512; i + 4 <= app_bytes + 512; i += 4) sum += ldl_le_p(app + i);
        stl_le_p(app + 28, ~sum);
        stl_le_p(app + 32, 0);
        sum = 0;
        for (unsigned i = 0; i < 512; i += 4) sum += ldl_le_p(app + i);
        stl_le_p(app + 32, ~sum);
    }
    /* Register CPU reset without reloading the initial application over virtual OTA writes. */
    armv7m_load_kernel(ARM_CPU(first_cpu), NULL, 0x10000000, 0x200000);
}

static void wp1_probe_class(MachineClass *mc)
{
    mc->desc = "WP1 startup research probe (not a hardware-compatible emulator)";
    mc->init = wp1_probe_init;
    mc->default_cpu_type = ARM_CPU_TYPE_NAME("cortex-m4");
}
DEFINE_MACHINE("wp1-startup-probe", wp1_probe_class)













