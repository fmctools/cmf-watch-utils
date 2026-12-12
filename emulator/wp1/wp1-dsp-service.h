#ifndef WP1_DSP_SERVICE_H
#define WP1_DSP_SERVICE_H

static uint8_t *wp1_dsp_info(WP1Probe *s)
{
    return (uint8_t *)memory_region_get_ram_ptr(&s->heap_sram) + WP1_DSP_INFO;
}

static uint8_t *wp1_dsp_mail(WP1Probe *s)
{
    return (uint8_t *)memory_region_get_ram_ptr(&s->heap_sram) + WP1_DSP_MAIL;
}

static void wp1_dsp_notify(WP1Probe *s, unsigned id, uint32_t arg, uint32_t detail)
{
    uint8_t *mail = wp1_dsp_mail(s);
    stl_le_p(mail + 4, s->dsp.session);
    stl_le_p(mail + 8, arg);
    stl_le_p(mail + 12, detail);
    stl_le_p(mail, id | WP1_DSP_BUSY);
    s->regs[0x3014 / 4] |= 1;
    qemu_set_irq(s->dsp_irq, 1);
}

static void wp1_dsp_reset(WP1Probe *s)
{
    WP1DspAudio *d = &s->dsp;
    timer_del(d->timer);
    d->phase = d->candidates = d->bytes = d->consumed = d->samples = d->offset = d->output_rate = 0;
    d->decoder = d->output = d->stream_end = d->done = false;
    d->fence = d->session = 0;
    d->input = d->command = d->output_ring = d->decoder_ring = UINT32_MAX;
    d->mix_configured = d->audio_enabled = false;
    d->session_open = d->initialized = d->begun = false;
    s->regs[0x3014 / 4] &= ~3u;
    qemu_set_irq(s->dsp_irq, 0);
    qemu_set_irq(s->dsp_buffer_irq, 0);
}

static void wp1_dsp_fail(WP1Probe *s, const char *reason)
{
    qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP service stopped: %s\n", reason);
    stl_le_p(wp1_dsp_info(s) + 4, 1);
    s->dsp.phase = 0;
    timer_del(s->dsp.timer);
}

static bool wp1_dsp_ring(WP1Probe *s, unsigned offset, WP1DspRing *ring)
{
    if (!wp1_dsp_range(offset, WP1_DSP_RING_DESCRIPTOR_SIZE))
        return false;
    return wp1_dsp_ring_open(ring, s->dsp.shared + offset,
                             WP1_DSP_SHARED_BYTES - offset, s->dsp.shared,
                             WP1_DSP_SHARED_CPU, WP1_DSP_SHARED_BYTES);
}

static bool wp1_dsp_consume(WP1Probe *s, WP1DspRing *ring, unsigned bytes)
{
    if (!wp1_dsp_ring_consume(ring, bytes))
        return false;
    return address_space_write(&address_space_memory,
             WP1_DSP_SHARED_CPU + (ring->descriptor - s->dsp.shared),
             MEMTXATTRS_UNSPECIFIED, ring->descriptor, 4) == MEMTX_OK;
}

static bool wp1_dsp_command(WP1Probe *s, const WP1DspCommand *command,
                             const uint8_t *data)
{
    WP1DspAudio *d = &s->dsp;
    unsigned id = command->id, size = command->size;
    unsigned function = size >= 4 ? ldl_le_p(data) : UINT32_MAX;
    qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP command id=%u seq=%u size=%u function=%u\n",
                  id, command->sequence, size, function);
    uint8_t *runtime = (uint8_t *)memory_region_get_ram_ptr(&s->dsp_dtcm) + WP1_DSP_DECODER;
    if (id == 1 && size == 12 && !d->session_open && ldl_le_p(data) == 1 &&
        ldl_le_p(data + 4) && (ldl_le_p(data + 8) & 0x21) == 0x21) {
        d->session = ldl_le_p(data + 4);
        d->session_open = true;
    } else if (id == 32 && size == 2 && !lduw_le_p(data) && d->session_open && !d->initialized) {
        d->decoder = false;
        d->initialized = true;
    } else if (id == 33 && !size && d->initialized) {
        d->begun = true;
    } else if (id == 34 && !size && d->initialized) {
        d->decoder = d->output = false;
        d->session_open = d->initialized = d->begun = false;
    } else if (id == 288 && size >= 8 && d->initialized) {
        unsigned config = ldl_le_p(data + 4);
        qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP configuration function=%u selector=%u\n", function, config);
        if (function == 0 && config == 1 && size == 48 &&
            !lduw_le_p(data + 8) && lduw_le_p(data + 10) == 8 && lduw_le_p(data + 12) == 1 &&
            lduw_le_p(data + 14) == 16 && ldl_le_p(data + 16) == 16000 &&
            !ldl_le_p(data + 24) && ldl_le_p(data + 32) == 16000 &&
            ldl_le_p(data + 36) == 16000 && ldl_le_p(data + 40) == 1 && ldl_le_p(data + 44) == 1) {
            unsigned input = wp1_dsp_word_offset(ldl_le_p(data + 20));
            if (!wp1_dsp_range(input, WP1_DSP_RING_DESCRIPTOR_SIZE) ||
                !wp1_dsp_range(wp1_dsp_word_offset(ldl_le_p(data + 28)), WP1_DSP_RING_DESCRIPTOR_SIZE))
                return false;
            memcpy(runtime, data + 8, 40);
            memset(runtime + 40, 0, 24);
            stl_le_p(runtime + 40, 160);
            stl_le_p(runtime + 44, 1);
            d->input = input;
            d->decoder_ring = ldl_le_p(data + 28);
            d->candidates = (1u << WP1_DSP_CLIPS) - 1;
            d->bytes = d->consumed = d->offset = d->samples = d->output_rate = 0;
            d->stream_end = d->done = false;
        } else if (function == 0 && config == 22 && size == 8) {
            d->stream_end = true;
        } else if (function == 5 && config == 7 && size == 24 &&
                   !ldl_le_p(data + 12) && !ldl_le_p(data + 16) && !ldl_le_p(data + 20)) {
            d->output_ring = wp1_dsp_word_offset(ldl_le_p(data + 8));
            if (!wp1_dsp_range(d->output_ring, 24))
                return false;
        } else if (function == 5 && config == 10 && size == 16 &&
                   !ldl_le_p(data + 8) && !ldl_le_p(data + 12)) {
        } else if (function == 5 && config == 6 && size == 36 &&
                   ldl_le_p(data + 8) == 1 && ldl_le_p(data + 12) == 0x1010627d &&
                   ldl_le_p(data + 16) == d->decoder_ring && !ldl_le_p(data + 20) &&
                   !ldl_le_p(data + 24) && !ldl_le_p(data + 28) && !ldl_le_p(data + 32)) {
            d->mix_configured = true;
        } else if (function == 5 && config == 6 && size == 36 && !ldl_le_p(data + 8)) {
            d->mix_configured = false;
        } else if (function == 0 && config == 11 && size == 16 &&
                   ((ldl_le_p(data + 8) == 0x00010001 && ldl_le_p(data + 12) == 0x006403e8) ||
                    (!ldl_le_p(data + 8) && !ldl_le_p(data + 12)))) {
            d->audio_enabled = ldl_le_p(data + 8) & 1;
        } else {
            return false;
        }
    } else if ((id == 289 || id == 290 || id == 292 || id == 293) && size == 4 &&
               (function == 0 || function == 5) && d->begun) {
        bool enable = id == 289 || id == 293;
        if (!function)
            d->decoder = enable;
        else
            d->output = enable;
    } else {
        return false;
    }
    unsigned active = d->decoder | (d->output << 5);
    stl_le_p(wp1_dsp_info(s) + 8, active);
    stl_le_p(wp1_dsp_info(s) + 28, active);
    return true;
}

static bool wp1_dsp_input(WP1Probe *s, WP1DspRing *ring)
{
    WP1DspAudio *d = &s->dsp;
    uint8_t data[WP1_DSP_SHARED_BYTES];
    unsigned inspected = d->bytes - d->consumed;
    if (inspected > ring->length || !wp1_dsp_ring_peek(ring, 0, data, ring->length))
        return false;
    unsigned fresh = ring->length - inspected;
    for (unsigned i = 0; i < WP1_DSP_CLIPS; i++) {
        WP1DspClip *clip = &d->clips[i];
        if ((d->candidates & (1u << i)) &&
            (d->bytes > clip->bytes || fresh > clip->bytes - d->bytes ||
             memcmp(data + inspected, clip->encoded + d->bytes, fresh)))
            d->candidates &= ~(1u << i);
    }
    if (!d->candidates)
        return false;
    d->bytes += fresh;
    stl_le_p((uint8_t *)memory_region_get_ram_ptr(&s->dsp_dtcm) + WP1_DSP_DECODER + 56, d->bytes);
    unsigned consume = ring->length - (d->done ? 0 : 1);
    if (!wp1_dsp_consume(s, ring, consume))
        return false;
    d->consumed += consume;
    return true;
}

static bool wp1_dsp_play(WP1Probe *s)
{
    WP1DspAudio *d = &s->dsp;
    if (d->done || !d->decoder || !d->output || !d->audio_enabled)
        return true;
    unsigned exact = 0;
    for (unsigned i = 0; i < WP1_DSP_CLIPS; i++)
        if ((d->candidates & (1u << i)) && d->bytes == d->clips[i].bytes)
            exact |= 1u << i;
    if (!exact)
        return true;
    if ((exact & (exact - 1)) || !d->mix_configured)
        return false;
    const WP1DspClip *clip = &d->clips[ctz32(exact)];
    WP1DspRing ring;
    if (!wp1_dsp_ring(s, d->output_ring, &ring) ||
        ((ring.head | ring.length | ring.capacity | ldl_le_p(ring.descriptor + 16)) & 1))
        return false;
    if (!d->samples) {
        d->samples = clip->samples;
        qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP matched encoded=%u source_samples=%u output_ring=%08x\n",
                      clip->bytes, clip->samples, WP1_DSP_SHARED_CPU + d->output_ring);
    }
    unsigned count = MIN((ring.capacity - ring.length) / 2, MIN(256, d->samples - d->offset));
    if (count) {
        unsigned tail = (ring.head + ring.length) % ring.capacity;
        unsigned first = MIN(count * 2, ring.capacity - tail);
        uint32_t address = ldl_le_p(ring.descriptor + 16);
        if (address_space_write(&address_space_memory, address + tail, MEMTXATTRS_UNSPECIFIED,
                                 clip->pcm + 2 * d->offset, first) != MEMTX_OK ||
            address_space_write(&address_space_memory, address, MEMTXATTRS_UNSPECIFIED,
                                 clip->pcm + 2 * d->offset + first, count * 2 - first) != MEMTX_OK)
            return false;
        uint8_t counter[4];
        stl_le_p(counter, ring.head + ring.length + count * 2);
        if (address_space_write(&address_space_memory, WP1_DSP_SHARED_CPU + d->output_ring + 4,
                                 MEMTXATTRS_UNSPECIFIED, counter, 4) != MEMTX_OK)
            return false;
        d->offset += count;
        s->regs[0x3014 / 4] |= 2;
        qemu_set_irq(s->dsp_buffer_irq, 1);
    }
    uint8_t *runtime = (uint8_t *)memory_region_get_ram_ptr(&s->dsp_dtcm) + WP1_DSP_DECODER;
    stl_le_p(runtime + 48, d->offset);
    if (d->offset == d->samples && !ring.length && !count && d->stream_end &&
        !(ldl_le_p(wp1_dsp_mail(s)) & WP1_DSP_BUSY)) {
        stw_le_p(runtime + 62, 2);
        d->done = true;
        wp1_dsp_notify(s, 7, 1, 0);
        qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP PCM consumed by guest samples=%u\n", d->offset);
    }
    return true;
}

static void wp1_dsp_tick(void *opaque)
{
    WP1Probe *s = opaque;
    WP1DspAudio *d = &s->dsp;
    uint8_t *mail = wp1_dsp_mail(s);
    unsigned reply = ldl_le_p(mail);
    if (d->phase == 1 && (reply & WP1_DSP_ACK) && (reply & 0xffff) == 2) {
        d->phase = 2;
        wp1_dsp_notify(s, 1, 0, 0);
    } else if (d->phase == 1 && !(reply & WP1_DSP_BUSY)) {
        wp1_dsp_notify(s, 2, 0, 0);
    } else if (d->phase == 2 && (reply & WP1_DSP_REPLY) && (reply & 0xffff) == 1) {
        unsigned args = wp1_dsp_word_offset(ldl_le_p(mail + 8));
        if (!wp1_dsp_range(args, 16)) {
            wp1_dsp_fail(s, "invalid bootargs");
            return;
        }
        uint8_t boot[16];
        address_space_read(&address_space_memory, WP1_DSP_SHARED_CPU + args, MEMTXATTRS_UNSPECIFIED, boot, sizeof(boot));
        d->command = wp1_dsp_word_offset(ldl_le_p(boot + 4));
        if (!wp1_dsp_range(d->command, 12)) {
            wp1_dsp_fail(s, "invalid command buffer");
            return;
        }
        d->phase = 3;
        qemu_log_mask(LOG_GUEST_ERROR, "WP1 DSP bootargs command=%08x\n", WP1_DSP_SHARED_CPU + d->command);
    }
    if (d->phase == 3) {
        if (address_space_read(&address_space_memory, WP1_DSP_SHARED_CPU, MEMTXATTRS_UNSPECIFIED,
                               d->shared, sizeof(d->shared)) != MEMTX_OK) {
            wp1_dsp_fail(s, "unmapped shared memory");
            return;
        }
        uint8_t *command = d->shared + d->command;
        unsigned desc = ldl_le_p(command + 4) - WP1_DSP_SHARED_CPU;
        WP1DspRing ring;
        if (!wp1_dsp_ring(s, desc, &ring) || ring.capacity > 512) {
            wp1_dsp_fail(s, "invalid command ring");
            return;
        }
        for (unsigned n = 0; n < 32 && !d->fence; n++) {
            WP1DspCommand cmd;
            if (!wp1_dsp_ring_command(&ring, &cmd))
                break;
            uint8_t payload[512];
            if (cmd.size > sizeof(payload) || !wp1_dsp_ring_peek(&ring, 12, payload, cmd.size) ||
                !wp1_dsp_command(s, &cmd, payload)) {
                wp1_dsp_fail(s, "unsupported command or configuration");
                return;
            }
            if (!wp1_dsp_consume(s, &ring, 12 + cmd.size)) {
                wp1_dsp_fail(s, "cannot commit command ring");
                return;
            }
            uint8_t sequence[2];
            stw_le_p(sequence, cmd.sequence);
            address_space_write(&address_space_memory, WP1_DSP_SHARED_CPU + d->command,
                                 MEMTXATTRS_UNSPECIFIED, sequence, 2);
            d->fence = cmd.fence;
        }
        if (d->fence && !(ldl_le_p(mail) & WP1_DSP_BUSY)) {
            wp1_dsp_notify(s, 7, 2, d->fence);
            d->fence = 0;
        }
        if (d->decoder && wp1_dsp_ring(s, d->input, &ring) && ring.length && !wp1_dsp_input(s, &ring)) {
            wp1_dsp_fail(s, "encoded input does not match verified fixture");
            return;
        }
        if (!wp1_dsp_play(s)) {
            wp1_dsp_fail(s, "unsupported or incomplete ACT stream/output");
            return;
        }
    }
    timer_mod(d->timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000);
}

static void wp1_dsp_start(WP1Probe *s)
{
    wp1_dsp_reset(s);
    uint8_t *table = (uint8_t *)memory_region_get_ram_ptr(&s->dsp_dtcm) + WP1_DSP_TABLE;
    memset(table, 0, 24);
    stl_le_p(table, WP1_DSP_DECODER / 2);
    uint8_t *info = wp1_dsp_info(s);
    memset(info, 0, 32);
    stl_le_p(info + 20, WP1_DSP_TABLE / 2);
    stl_le_p(info + 24, 6);
    stl_le_p(wp1_dsp_mail(s), 0);
    s->dsp.phase = 1;
    timer_mod(s->dsp.timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1000000);
    qemu_log_mask(LOG_GUEST_ERROR, "WP1 verified-clip DSP service enabled\n");
}

#endif
