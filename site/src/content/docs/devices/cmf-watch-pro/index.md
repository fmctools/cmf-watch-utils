---
title: CMF Watch Pro
description: First-generation Watch Pro hardware, firmware formats, emulator setup and experimental app support.
---

Watch Pro is a separate target from Watch Pro 2 and Watch 3 Pro. The examined
reference firmware is **11.0.0.57**. Its rectangular display, side-button input,
firmware addresses and storage configuration require model-specific support.

**[Open the Watch Pro browser emulator](/emulator/watch-pro/)**

## Start here

- [Emulator setup and validation](emulator/) — prepare a local desktop or browser session.
- [Hardware and storage](hardware/) — components, configured capacity and measured versus unverified details.
- [Firmware structure](firmware/) — package hierarchy, application checks and patch boundaries.
- [Resources and watch faces](resources/) — pictures, fonts, bundled faces and audio formats.
- [Experimental apps and loader](apps/) — supported APIs, package bounds and menu behavior.
- [Troubleshooting](troubleshooting/) — setup, display, input and app failures.

## Support status

| Area | Verified scope | Remaining boundary |
|---|---|---|
| Offline firmware tooling | Checksums and byte-identical unchanged rebuild | Physical installation and recovery |
| Resource decoding | 84 SDFS files, 1,184 pictures, four WFDL faces | Every runtime rendering operation |
| Stock UI emulation | Four faces, sampled stock screens and interaction checks | All conditional states and long-running features |
| Sensor models | Stock driver/factory paths with synthetic input | Physical calibration and HR/SpO2 result accuracy |
| Apps | Explicit canvas API 1.0 ports, repeated launch/exit and error recovery | Complete current SDK and general store-app compatibility |
| Storage | 32 MiB firmware configuration and synthetic writable fixture | Physical chip identity and complete flash map |
| OTA and recovery | Offline rebuilt-container checks | Full WP1 virtual OTA and physical rollback |

## Reference package

The board identifier is `ats3085c_jx_watch_ext_nor_max`; the supplied package
is 13,449,288 bytes. The application maps at `0x10000000`, and stock transfers
use a 410 × 502 display. See [firmware identity and hashes](firmware/#reference-identity)
for the exact reference and evidence boundaries.

## Offline formats

The package uses nested AOTA, ACTH and uncompressed SDFS payloads. Its picture
archive has extended-length entries that differ from the examined WP2 archive.
See [firmware structure](firmware/) and [resource formats](resources/).

### Picture resources

The stock archive contains RGB565 and ARGB8888 pictures. Preserve alpha and the
extended payload length when decoding. The [picture reference](resources/#picture-resources)
describes the validated representation.

## Experimental emulation

Use a WP1-enabled runtime and prepared fixture. The shared desktop/browser UI
keeps the existing WP2/WP3 structure and offers only the applicable WP1 controls.
The UI preview skips setup by entering the stock launcher cache; it does not
complete companion pairing. See the [emulator guide](emulator/).

## Flash capacity in the stock firmware

The reference firmware configures 32 MiB NOR. No NAND device is registered in
its device table; physical NAND absence has not been independently established.
See [flash evidence](hardware/#flash-capacity-in-the-stock-firmware).

## Storage and recovery limits

Virtual partition reservations and recovery behavior are synthetic. They are
not a measured physical map or a verified rollback route. The OTA does not
supply a full physical bootloader dump. See [storage limits](hardware/#storage-and-recovery-limits).

## Experimental app execution

The model-specific patch adds a Custom Apps view and loads a separate checked
loader. Sixteen app slots and a 16 KiB code allowance are experimental software
bounds. Standard app icons have a separate allowance. See [app support](apps/)
for compatible packages, lifecycle checks and unsupported services.
