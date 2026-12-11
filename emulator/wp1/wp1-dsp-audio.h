#ifndef WP1_DSP_AUDIO_H
#define WP1_DSP_AUDIO_H

#include "wp1-dsp-ring.h"

enum {
    WP1_DSP_SHARED_CPU = 0x01068000,
    WP1_DSP_SHARED_BYTES = 0x8000,
    WP1_DSP_SHARED_WORD = 0x40044000,
    WP1_DSP_CPU_MAIL = 0x2000,
    WP1_DSP_MAIL = 0x2010,
    WP1_DSP_INFO = 0x2020,
    WP1_DSP_BUSY = 0x10000,
    WP1_DSP_ACK = 0x1000000,
    WP1_DSP_DONE = 0x2000000,
    WP1_DSP_REPLY = 0x4000000,
    WP1_DSP_FAIL = 0x8000000,
    WP1_DSP_TABLE = 0x17000,
    WP1_DSP_DECODER = 0x17040,
    WP1_DSP_CLIPS = 11,
};

typedef struct WP1DspClip {
    const uint8_t *encoded, *pcm;
    unsigned bytes, samples;
} WP1DspClip;

typedef struct WP1DspAudio {
    QEMUTimer *timer;
    uint8_t shared[WP1_DSP_SHARED_BYTES];
    char *storage;
    WP1DspClip clips[WP1_DSP_CLIPS];
    unsigned phase, candidates, bytes, consumed, samples, offset, output_rate;
    uint32_t command, input, output_ring, decoder_ring, session, fence;
    bool mix_configured, audio_enabled, session_open, initialized, begun;
    uint64_t playback_base;
    bool decoder, output, stream_end, done;
} WP1DspAudio;

static bool wp1_dsp_range(unsigned offset, unsigned bytes)
{
    return offset <= WP1_DSP_SHARED_BYTES && bytes <= WP1_DSP_SHARED_BYTES - offset;
}

static unsigned wp1_dsp_word_offset(uint32_t word)
{
    if (word < WP1_DSP_SHARED_WORD || word - WP1_DSP_SHARED_WORD >= WP1_DSP_SHARED_BYTES / 2)
        return UINT32_MAX;
    return (word - WP1_DSP_SHARED_WORD) * 2;
}

static bool wp1_dsp_load_clips(WP1DspAudio *dsp, const char *path)
{
    g_autofree char *bytes = NULL;
    size_t length;
    if (!g_file_get_contents(path, &bytes, &length, NULL) || length > 2 * 1024 * 1024)
        return false;
    g_autofree char *digest = g_compute_checksum_for_data(G_CHECKSUM_SHA256, (uint8_t *)bytes, length);
    if (strcmp(digest, "8995b8cb552059bcf548491b03696aeed026321f32401e9395f202cde7854742") ||
        length < 12 || memcmp(bytes, "WP2ACT\x01\0", 8) || ldl_le_p(bytes + 8) != WP1_DSP_CLIPS)
        return false;
    const uint8_t *p = (uint8_t *)bytes + 12;
    length -= 12;
    for (unsigned i = 0; i < WP1_DSP_CLIPS; i++) {
        if (length < 8)
            return false;
        unsigned encoded = ldl_le_p(p), samples = ldl_le_p(p + 4);
        if (!encoded || !samples || encoded > length - 8 || samples > (length - 8 - encoded) / 2)
            return false;
        dsp->clips[i] = (WP1DspClip){p + 8, p + 8 + encoded, encoded, samples};
        length -= 8 + encoded + samples * 2;
        p += 8 + encoded + samples * 2;
    }
    if (length)
        return false;
    dsp->storage = g_steal_pointer(&bytes);
    return true;
}

#endif
