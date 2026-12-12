---
title: Resources and watch faces
description: Watch Pro SDFS, WFDL faces, picture decoding, fonts and audio boundaries.
---

## Resource filesystems

The outer resource payloads and nested sdfs.bin use SDFS. All 84 files in the
examined package pass their file checksums. Unchanged parsing and rebuilding
are byte-identical. A filesystem archive's size is not the amount of writable
space available to apps on a physical watch.

## Stock faces

The four bundled faces are Square, Type, Widgets and Dial_Activity. Their WFC
files use WFDL. All four pass header/resource checksum checks and unchanged
reconstruction; all 132 referenced images decode.

Widgets and Dial_Activity contain 410 × 502 images. Use the existing WFDL tools'
`--device wp1` setting for the WP1 resource-size limit. This does not convert a
round WP2/WP3 face into a WP1 face or establish on-watch installation support.
The live stock picker and all four selected faces have separate emulator checks.

## Picture resources


The stock `bt_watch.res` contains 1,184 pictures: 993 LZ4-compressed RGB565
images and 191 LZ4-compressed ARGB8888 images. Unlike the examined WP2 picture
archive, its header field at `0x0c` is zero. That field alone cannot distinguish
pictures from string resources; the entry type and name must also be checked.

Each 16-byte entry stores an eight-byte name and an additional length byte.
The full payload length is the low 16-bit length plus that byte shifted left
by 16. One stock picture exceeds 64 KiB, so ignoring the extra byte truncates
it. ARGB8888 pixels are stored little-endian as blue, green, red and alpha;
previews must preserve alpha to avoid colored edges around transparent images.

All pictures decode and the unchanged archive rebuilds byte-for-byte. The same
parser also preserves the examined WP2 and WP3 picture archives. This verifies
the file representation, not every stock screen or hardware graphics operation.

## Fonts

The stock bitmap-font path used by the experimental native menu is
`/NOR:A/font26.font`. The App List has separate loaded normal and selected font
resources. Use those stock descriptors for stock rows; a fallback font with a
similar nominal size can still have different weight, spacing and baseline.

The native menu and the legacy canvas text API are different paths. The current
canvas API renders text on a 16-pixel cell grid; it is not a complete native
text-layout or multilingual input API. Successful image extraction does not
establish complete font shaping, emoji or layout compatibility.

## Audio resources

Raw PCM paths are distinct from compressed ACT clips and Bluetooth audio.
The emulator has verified stock PCM capture/playback and a narrowly bounded,
hash-checked clip service for observed Aging audio. That service supplies known
PCM to the guest DSP output ring; it does not execute the DSP instruction set
or decode arbitrary ACT files. An exported WAV is not verified merely because
an audio player accepts it: compare sample rate, channel order and sample data
against a known stock playback reference.

See [emulator validation](../emulator/#audio) for the exact tested boundaries.

## Tooling

Use the [fwkit reference](/tooling/fwkit/) for container, filesystem, resource
and WFDL inspection. Keep originals unchanged and write rebuilt files to a new
output location. Check unchanged round trips before changing a format parser;
WP1's picture-header and extended-length differences must not regress WP2/WP3.

## Reference downloads

The [Data index](/dumps/#watch-pro-stock-firmware-110057) provides the original
stock OTA, extracted application and filesystems, four stock watch faces, and
a manifest with hashes. The resource inventory records file offsets within
each image; it does not describe physical flash addresses.

## Custom face scenes in the emulator

The stock built-in face files place drawing nodes directly below the WFDL root
(`0x20`). Custom files can place a normal scene inside `0x21`, with a separate
`0x22` always-on scene. These wrappers matter when replacing a built-in slot.

The browser adapter extracts the normal scene for that slot, relocates its
absolute image references and updates the container checksums. Compressed image
bytes remain unchanged. The adapter output was checked against `fwkit` and both
published Watch Pro FMC faces were rendered in QEMU. This slot preview does not
establish always-on-scene compatibility.

Resource dimensions are not necessarily display dimensions: a face can use an
oversized image and clip or rotate it. The browser validates resource bounds
and decompressed sizes separately from the 410 × 502 viewport.
