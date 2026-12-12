#ifndef WP1_WEB_BRIDGE_H
#define WP1_WEB_BRIDGE_H
#include "qapi/qapi-commands-char.h"

static void wp1_web_command(WP1Probe *s, const char *line)
{
    g_auto(GStrv) parts = g_strsplit_set(line, " \t\r\n", -1);
    const char *args[5];
    unsigned count = 0;
    int64_t numbers[3] = {0};
    for (unsigned i = 0; parts[i]; i++) {
        if (!*parts[i]) continue;
        if (count == G_N_ELEMENTS(args)) return;
        args[count++] = parts[i];
    }
    if (count < 2) return;
    bool sensor = !strcmp(args[0], "sensor");
    unsigned first = sensor ? 2 : 1;
    if (count <= first || count - first > 3) return;
    for (unsigned i = first; i < count; i++) {
        char *end;
        errno = 0;
        numbers[i - first] = g_ascii_strtoll(args[i], &end, 10);
        if (errno || end == args[i] || *end) return;
    }
    int64_t x = numbers[0], y = numbers[1], down = numbers[2];
    if (!strcmp(args[0], "snapshot") && count == 2 && x > 0 && x <= UINT32_MAX) {
        g_autofree char *directory = g_path_get_dirname(s->web_input);
        g_autofree char *nor = g_build_filename(directory, "storage.nor", NULL);
        g_autofree char *nand = g_build_filename(directory, "storage.nand", NULL);
        g_autofree char *reply = g_build_filename(directory, "storage.ack", NULL);
        bool ok = g_file_set_contents(nor, memory_region_get_ram_ptr(&s->nor), 0x2000000, NULL) &&
                  g_file_set_contents(nand, "", 0, NULL);
        g_autofree char *ack = g_strdup_printf("%"PRId64" %s", x, ok ? "ok" : "error");
        g_file_set_contents(reply, ack, -1, NULL);
    } else if (!strcmp(args[0], "power") && count == 3 && x >= 0 && x <= 100 && (y == 0 || y == 1)) {
        s->battery_percent = x;
        object_property_set_int(s->web_machine, "battery-mv", x <= 69 ? 3300 + 700*x/69 : 4000 + 350*(x-69)/31, &error_abort);
        object_property_set_int(s->web_machine, "charger-present", y, &error_abort);
    } else if (!strcmp(args[0], "touch") && count == 4 &&
        x >= 0 && x < 410 && y >= 0 && y < 502 && (down == 0 || down == 1)) {
        if (s->web_touch && !down && s->web_motion_seen) {
            s->web_deferred_release = true;
            return;
        }
        s->web_input_wait = down != s->web_touch;
        if (s->web_touch && down) s->web_motion_seen = true;
        s->web_x = x;
        s->web_y = y;
        s->web_touch = down;
        wp1_touch_event(s, (x * 32767 + 408) / 409, (y * 32767 + 500) / 501, 0,
                        down | (s->power_key ? 2 : 0));
        if (s->web_input_wait) s->web_input_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 50000000;
    } else if (!strcmp(args[0], "button") && count == 2 && (x == 0 || x == 1)) {
        s->web_input_wait = x != s->power_key;
        wp1_touch_event(s, (s->web_x * 32767 + 408) / 409, (s->web_y * 32767 + 500) / 501,
                        0, s->web_touch | (x ? 2 : 0));
        if (s->web_input_wait) s->web_input_deadline = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 80000000;
    } else if (!strcmp(args[0], "time") && count == 3 &&
               x >= 946684800 && x <= 4985971199LL && y >= -50400 && y <= 50400) {
        GDateTime *date = g_date_time_new_from_unix_utc(x + y);
        if (date) {
            int year = g_date_time_get_year(date);
            if (year >= 2000 && year <= 2127) {
                s->regs[0xc014/4] = 0;
                s->regs[0xc018/4] = g_date_time_get_second(date) |
                    (g_date_time_get_minute(date)<<8) | (g_date_time_get_hour(date)<<16);
                s->regs[0xc01c/4] = g_date_time_get_day_of_month(date) |
                    (g_date_time_get_month(date)<<8) | ((year-2000)<<16);
                s->rtc_epoch = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
            }
            g_date_time_unref(date);
        }
    } else if (sensor && count == 3) {
        const char *name = args[1];
        int64_t value = numbers[0];
        static const char *const names[] = {
            "accel-x-mg", "accel-y-mg", "accel-z-mg", "battery-mv",
            "charger-present", "charge-current-ma", "ntc-adc", "mic-amplitude",
            "soc-temperature-adc", "optical-ppg0", "optical-ppg1",
            "optical-proximity", "optical-bio", "optical-revision",
            "optical-clear-events", "gps-latitude-e7", "gps-longitude-e7",
            "gps-altitude-m", "gps-fix",
        };
        for (unsigned i = 0; i < G_N_ELEMENTS(names); i++) {
            if (!strcmp(name, names[i])) {
                Error *err = NULL;
                object_property_set_int(s->web_machine, name, value, &err);
                if (err) error_report_err(err);
                break;
            }
        }
    }
}

static void wp1_web_tick(void *opaque)
{
    WP1Probe *s = opaque;
    if (s->web_input && qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) >= s->web_input_deadline) {
        FILE *f = fopen(s->web_input, "rb");
        if (f) {
            if (!fseek(f, 0, SEEK_END) && ftell(f) < s->web_offset) {
                s->web_offset = 0;
                s->web_discard = false;
            }
            if (!fseek(f, s->web_offset, SEEK_SET)) {
                char line[256];
                s->web_input_wait = false;
                s->web_motion_seen = false;
                s->web_deferred_release = false;
                for (unsigned i = 0; i < 128 && fgets(line, sizeof(line), f); i++) {
                    long previous_offset = s->web_offset;
                    bool complete = strchr(line, '\n') != NULL;
                    if (!complete && strlen(line) < sizeof(line) - 1 && !s->web_discard) break;
                    s->web_offset = ftell(f);
                    if (complete && !s->web_discard) wp1_web_command(s, line);
                    if (s->web_deferred_release) {
                        s->web_offset = previous_offset;
                        break;
                    }
                    s->web_discard = !complete;
                    if (s->web_input_wait) break;
                }
            }
            fclose(f);
            g_autofree char *ack = g_strconcat(s->web_input, ".ack", NULL);
            g_autofree char *position = g_strdup_printf("%ld", s->web_offset);
            g_file_set_contents(ack, position, -1, NULL);
        }
    }
    if (s->web_uart) {
        Error *err = NULL;
        g_autofree char *text = qmp_ringbuf_read("wp1-web-uart", 32768, true, DATA_FORMAT_UTF8, &err);
        if (err) {
            error_report_err(err);
            g_clear_pointer(&s->web_uart, g_free);
        } else if (text && *text) {
            g_string_append(s->web_uart_text, text);
            if (s->web_uart_text->len > 100000)
                g_string_erase(s->web_uart_text, 0, s->web_uart_text->len - 100000);
            g_file_set_contents(s->web_uart, s->web_uart_text->str, s->web_uart_text->len, NULL);
        }
    }
    if (s->web_audio_dirty && s->web_audio && s->web_frame) {
        g_autofree char *directory = g_path_get_dirname(s->web_frame);
        g_autofree char *path = g_build_filename(directory,"speaker.pcm",NULL);
        if (g_file_set_contents(path,(char *)s->web_audio->data,s->web_audio->len,NULL)) s->web_audio_dirty=false;
    }
    if (s->web_frame) {
        wp1_panel_present(s);
        uint32_t hash = 2166136261u;
        for (unsigned i = 0; i < 410 * 502; i++) hash = (hash ^ s->panel_pixels[i]) * 16777619u;
        if (!s->web_frame_ready || hash != s->web_hash) {
            static const char header[] = "P6\n410 502\n255\n";
            size_t size = sizeof(header) - 1 + 410 * 502 * 3;
            g_autofree char *data = g_malloc(size);
            memcpy(data, header, sizeof(header) - 1);
            for (unsigned i = 0; i < 410 * 502; i++) {
                uint32_t pixel = s->panel_pixels[i];
                data[sizeof(header) - 1 + i * 3] = pixel >> 16;
                data[sizeof(header) + i * 3] = pixel >> 8;
                data[sizeof(header) + 1 + i * 3] = pixel;
            }
            if (g_file_set_contents(s->web_frame, data, size, NULL)) {
                s->web_hash = hash;
                s->web_frame_ready = true;
            }
        }
    }
    timer_mod(s->web_timer, qemu_clock_get_ms(QEMU_CLOCK_REALTIME) + 33);
}

static void wp1_web_init(WP1Probe *s, MachineState *machine)
{
    s->web_frame = g_strdup(g_getenv("QEMU_WP1_FRAME"));
    if (s->web_frame) s->web_audio = g_byte_array_new();
    s->web_input = g_strdup(g_getenv("QEMU_WP1_INPUT"));
    s->web_machine = OBJECT(machine);
    s->web_uart = g_strdup(g_getenv("QEMU_WP1_UART_LOG"));
    if (s->web_uart) s->web_uart_text = g_string_new(NULL);
    if (s->web_frame || s->web_input || s->web_uart) {
        s->web_timer = timer_new_ms(QEMU_CLOCK_REALTIME, wp1_web_tick, s);
        timer_mod(s->web_timer, qemu_clock_get_ms(QEMU_CLOCK_REALTIME) + 33);
    }
}
#endif
