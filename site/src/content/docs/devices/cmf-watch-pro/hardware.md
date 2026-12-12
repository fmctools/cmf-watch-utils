---
title: Hardware and storage
description: Firmware-verified Watch Pro components, configured flash capacity and physical verification limits.
---

These findings apply to the examined Watch Pro 11.0.0.57 application. A driver
compiled into firmware is evidence of software support; it does not identify
every component fitted to every production revision.

## Components

| Component | Observed evidence | What remains unverified |
|---|---|---|
| Platform | ATS3085C package name and `ats3085c_jx_watch_ext_nor_max` board identifier | Physical chip marking and board revisions |
| Display | 410 × 502 transfers and full-screen resources | Exact panel supplier and physical corner radius |
| Touch | CST820 and CHSC1716 driver paths | Which controller is fitted to each revision |
| Motion | STK8321 at I²C address `0x1f`, using I2CMT0 | Physical calibration and production variants |
| Optical | VC9202 at I²C address `0x33`, using I2CMT1 | Measurement accuracy and physiological algorithm behavior |
| GPS | `gps_3352` / `ag3352` stock paths, UART2 and power control | Physical receiver identity and rapid restart behavior |
| Flash | Registered `spi_flash` device with 32 MiB configuration | Manufacturer, measured chip capacity and physical partition map |
| Audio | PMUDAC_0, ADC/DAC DMA and stock DSP service paths | Complete codec support and physical audio fidelity |

The stock device table also registers UART0, UART2, GPIO banks, DMA, I2C_0,
I2CMT0, I2CMT1, timers and battery ADC support. A `sim_flash` name is present;
its name is not evidence of a separate physical flash chip.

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

## Display shape and frames

The official display specification confirms 1.96 inches, 410 × 502 pixels and
332 PPI. It does not give a manufacturing drawing or corner radius.
[CMF display specification](https://support.cmf.tech/hc/en-us/articles/18398820586513-Watch-Pro-display-specifications).

The emulator uses an aperture measured from the four supplied frame artworks.
All four colors have the same measured aperture. On the 1144 × 1144 artwork,
its bounds are approximately x=331.46, y=278.84, width=480.10 and height=589.76
pixels. Separate fitted arcs preserve the small differences between corners;
the equivalent radius is approximately 120 display pixels.

This is artwork-derived geometry, not a measurement of the physical panel.
`emulator/wp1/frame-geometry.json` records the measurements and their basis.
`emulator/wp1/generate_frame_geometry.py` generates desktop mask rows, browser
clipping and export geometry from that definition. Regenerate these together
when updating a frame. A bright grid makes incorrect corners visible; black
watch-face backgrounds are insufficient for checking clipping.

## Comparing models

WP1 has a rectangular 410 × 502 display and a side button. WP2/WP3 crown input,
round-screen layout, NAND reservations and loader addresses must not be reused
without checking the WP1 implementation. Shared container and resource tooling
can still be useful, provided its bounds and formats match the package.
