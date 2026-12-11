---
title: CMF Watch Pro
description: Firmware format and experimental emulation findings for the first-generation CMF Watch Pro.
---

The first-generation Watch Pro is a separate target from Watch Pro 2 and Watch
3 Pro. Its reference package is `11.0.0.57`. Offline resource tooling can inspect
this package, but a working parser does not establish firmware installation,
app-loader or recovery compatibility.

## Reference package

| Property | Evidence |
|---|---|
| Board identifier | `ats3085c_jx_watch_ext_nor_max` in the stock OTA XML |
| Platform identifier | ATS3085C in the supplied package name and board identifier |
| Version string | `1.00_2411272044` |
| Package length | 13,449,288 bytes |
| Application | ACTH container, mapped at `0x10000000` |
| Display | 410 × 502 pixels in stock panel transfers and full-size watch-face images |
| Motion sensor | STK8321 descriptor, address `0x1f`; stock transactions use I2CMT0 |
| Optical sensor | VC9202 descriptor, address `0x33`; stock transactions use I2CMT1 |

Package SHA-256:

```text
0ae464afecb3aa125724b2dfa37fa4a93aa8fc54c06b7be313024d713523362f
```

Sensor names and addresses describe the examined firmware. They are not a
physical inspection of every hardware revision.

## Offline formats

The outer package contains `TEMP.bin`, `res.bin`, `fonts.bin`, `res_b.bin` and
`sdfs_k.bin`, followed by an AGPS trailer. `TEMP.bin` is an uncompressed nested
AOTA container; the resource partitions are uncompressed SDFS images. This
differs from the compressed reference WP2/WP3 packages.

Both AOTA containers pass their header, body and entry checksums. All 84 SDFS
files pass their file checksums. Rebuilding the unchanged package is
byte-identical. See the [fwkit reference](/tooling/fwkit/) for inspection and
rebuild commands.

Four stock watch faces are present in `res.bin`: Square, Type, Widgets and
Dial_Activity. Their `.wfc` files use the existing WFDL structure. All four pass
header/resource checksums and unchanged reconstruction; their 132 image
resources decode successfully. Widgets and Dial_Activity include 410 × 502
images, so use `--device wp1` when rebuilding them. This selects a resource size
limit, not an automatic conversion between watch models.

### Picture resources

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

## Experimental emulation

A development QEMU model reaches the stock logo, language selection and pairing
screen. The tested side-button path resumes the panel and touch controller from
sleep, after which a normal touch confirms the language. A local simulated
Bluetooth connection discovers 11 GATT services and 25 characteristics and
reads standard device information.

These results do not establish normal companion pairing, physical radio
behavior or complete emulation. The optional UI preview enters the stock
launcher cache without completing Bluetooth pairing. Stock watch-face swipes
use this cache to access neighboring screens; opening the clock view alone
does not initialize that navigation. The stock accelerometer
initialization and repeating DMA reads run against a simulated STK8321 with
adjustable acceleration. Battery voltage is also adjustable; the stock driver
still applies its own filtering and saved estimate.
The VC9202 model supports configuration, reset, oscillator timing, raw sample
FIFO and GPIO interrupts. With an explicitly synthetic revision and event-clear
policy, the stock factory screens display injected proximity and BIO values.
This does not establish accurate heart-rate or oxygen measurement. Unsupported
optical registers return an I2C failure.

The GPS model supplies checksummed NMEA through the stock UART driver. Repeated
factory tests reported distinct synthetic fixes after the boot-time receiver
shutdown completed. Rapid receiver restart remains unverified. Isolated factory
checks cover touch drawing, acceleration, temperature, charging, battery and
motor PWM.

With a writable virtual NOR fixture, the stock microphone diagnostic records
synthetic 32 kHz, 16-bit mono PCM through ADC DMA and saves it to
`/NOR:/record.pcm`. The virtual microphone is silent unless a test explicitly
sets an amplitude for its 1 kHz waveform. Direct stock PCM playback reaches the
QEMU audio backend. A stereo WAV check matched the recorded non-silent samples
on both channels after alignment. DAC digital stop/resume has independent
firmware-free checks; capture edges remain qualified. An optional verified-clip
service also supplies fully matched `aging.act` PCM through the guest DSP output
ring and stock DAC DMA. Two complete Aging clips matched all 59,680 reference
samples on both 16 kHz WAV channels. The service requires an explicitly supplied,
hash-verified local audio bank; unknown clips and unsupported configurations fail.
DSP instruction execution, arbitrary ACT decoding, processing effects, physical
audio fidelity, four-hour Aging completion and complete factory coverage remain
unverified.
The desktop CLI and shared browser interface have opt-in WP1 profiles. They
require a WP1-specific runtime and prepared virtual NOR fixture.
The repository contains an opt-in build path in `emulator/wp1/README.md`;
normal emulator builds do not include it.

## Flash capacity in the stock firmware

Firmware 11.0.0.57 configures one `spi_flash` NOR device with **32 MiB**
(33,554,432 bytes). The device entry at `0x10149bc0` points to its configuration
at `0x10153f6c`:

| Field | Value |
|---|---|
| Page count | 8,192 |
| Bytes per page | 4,096 |
| Configured chip size | `0x02000000` (32 MiB) |
| Erase-page size | 4,096 bytes |

These values are read from the pinned stock application, not inferred from
its download size or the emulator. No NAND device is registered in that
firmware's device table. Shared OTA code contains `spinand` and `/NAND:` strings;
those strings alone do not establish that the board has NAND.

This verifies the firmware configuration. Physical chip identity, capacity and
any board variants still require a read-only chip-ID check or inspected hardware.
The emulator's `0x1940ef` response is synthetic and cannot verify the watch's
manufacturer. A physical NAND capacity of zero has not been independently proven.

## Storage and recovery limits

The OTA package does not contain the physical bootloader or a complete physical
storage map. The development emulator uses a synthetic NOR layout to place the
supplied stock resources. Its 32 MiB capacity matches the stock firmware configuration above, but its
partition reservations and recovery behavior are synthetic and must not be
treated as measurements of a real WP1.

An optional synthetic writable partition allows stock firmware to format and
mount `/NOR:`. A virtual 4 MiB example passed file creation, synchronization,
byte-for-byte reading after restart, and deletion. This demonstrates the guest
filesystem path; it does not establish the writable capacity of a physical
watch. The default resource fixture remains unchanged.

No physical WP1 update, rollback or recovery has been verified by this work.
Do not apply the WP2 or WP3 loader, firmware patches or storage collector to WP1
based on the shared Actions platform alone.

## Experimental app execution

An emulator-only stock application patch adds a separate Custom Apps view and
loads a checked W1LD package from `/NOR:/W1LOAD.BIN`. App packages use sixteen
8.3 filenames, `/NOR:/W1A00.BIN` through `/NOR:/W1A15.BIN`, on the synthetic
writable FAT12 volume. Firmware and loader packages are separate so a loader can
be replaced without rebuilding the stock application patch.

The current runner supports a bounded canvas API 1.0 subset: drawing rectangles
and legacy 16-pixel-cell text, presenting frames, elapsed time, touch input and
returning from an app. It uses a separate app thread and two frame buffers.
Unsupported SDK services are not provided. The sixteen-slot and 16 KiB code
limits are software limits of this experiment, not measured hardware limits.

Explicit Tic Tac Toe and Snake ports have run in QEMU. Repeated launches and
side-button exits, restart with retained files, and missing, truncated or
corrupt loader recovery have separate checks. This does not establish general
FMC app compatibility, physical installation or recovery safety.

Stock UI checks cover all four bundled watch faces, nineteen main screen
entries and thirty-six additional entries. Entry checks do not cover every
conditional state or complete feature workflow. Arithmetic, stopwatch controls,
alarm setup entry, directional watch-face navigation and display sleep/wake
have additional interaction checks. Sensor simulation is subject to the
measurement limits above.
