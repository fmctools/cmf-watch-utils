#ifndef WP1_DSP_RING_H
#define WP1_DSP_RING_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define WP1_DSP_RING_DESCRIPTOR_SIZE 24u
#define WP1_DSP_COMMAND_HEADER_SIZE 12u

typedef struct WP1DspRing {
    uint8_t *descriptor, *data;
    uint32_t head, length, capacity;
} WP1DspRing;

typedef struct WP1DspCommand {
    uint16_t id, sequence;
    uint32_t fence, size;
} WP1DspCommand;

static inline uint32_t wp1_dsp_load32(const uint8_t *bytes)
{
    return bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

static inline void wp1_dsp_store32(uint8_t *bytes, uint32_t value)
{
    for (unsigned i = 0; i < 4; ++i) {
        bytes[i] = value >> (8 * i);
    }
}

static inline bool wp1_dsp_ring_open(WP1DspRing *ring, uint8_t *descriptor,
                                     size_t descriptor_bytes, uint8_t *memory,
                                     uint32_t memory_base, size_t memory_bytes)
{
    if (descriptor_bytes < WP1_DSP_RING_DESCRIPTOR_SIZE) {
        return false;
    }
    uint32_t head = wp1_dsp_load32(descriptor);
    uint32_t length = wp1_dsp_load32(descriptor + 4) - head;
    uint32_t capacity = wp1_dsp_load32(descriptor + 8);
    uint32_t mask = wp1_dsp_load32(descriptor + 12);
    uint32_t address = wp1_dsp_load32(descriptor + 16);
    uint32_t offset = address - memory_base;

    if (!capacity || length > capacity || address < memory_base ||
        offset > memory_bytes || capacity > memory_bytes - offset ||
        mask != ((capacity & (capacity - 1)) == 0 ? capacity - 1 : 0)) {
        return false;
    }
    *ring = (WP1DspRing){descriptor, memory + offset, head, length, capacity};
    return true;
}

static inline bool wp1_dsp_ring_peek(const WP1DspRing *ring, uint32_t start,
                                     uint8_t *bytes, uint32_t size)
{
    if (start > ring->length || size > ring->length - start) {
        return false;
    }
    uint32_t index = (ring->head % ring->capacity + (uint64_t)start) % ring->capacity;
    uint32_t first = ring->capacity - index;
    if (first > size) {
        first = size;
    }
    memcpy(bytes, ring->data + index, first);
    memcpy(bytes + first, ring->data, size - first);
    return true;
}

static inline bool wp1_dsp_ring_consume(WP1DspRing *ring, uint32_t size)
{
    if (size > ring->length) {
        return false;
    }
    ring->head += size;
    ring->length -= size;
    wp1_dsp_store32(ring->descriptor, ring->head);
    return true;
}

static inline bool wp1_dsp_ring_command(const WP1DspRing *ring, WP1DspCommand *command)
{
    uint8_t bytes[WP1_DSP_COMMAND_HEADER_SIZE];
    if (!wp1_dsp_ring_peek(ring, 0, bytes, sizeof(bytes))) {
        return false;
    }
    uint32_t id_sequence = wp1_dsp_load32(bytes);
    uint32_t size = wp1_dsp_load32(bytes + 8);
    if ((size & 1) || size > ring->length - sizeof(bytes)) {
        return false;
    }
    *command = (WP1DspCommand){id_sequence, id_sequence >> 16,
                              wp1_dsp_load32(bytes + 4), size};
    return true;
}

#endif
