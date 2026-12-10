---
title: Watch 3 Pro support and verification
description: Results for stock firmware 1.0.1.77, separated by offline, desktop, browser and physical testing.
---

These results apply to stock firmware **1.0.1.77**, board **jx402_08**.
Desktop results below used Windows. A passing emulator test establishes
behavior with simulated hardware, not physical device compatibility.

## Firmware and display

| Area | Verified result | Limit |
|---|---|---|
| Package tools | Reference AOTA and seven SDFS archives rebuilt byte-for-byte. | Changes need their own checks; parser success does not prove boot. |
| Stock boot | Desktop and browser reach the launcher and accept touch and crown input. | The emulator supplies a compatibility ROM and prepared storage. |
| Browser storage | The hosted emulator completed an automatic save, restored it after closing and reopening the tab, and reached the stock UI. | Retention of specific passcodes and optical history was not part of this test. |
| Stock faces | All seven normal stock faces and picker transitions were checked in Windows QEMU and the browser. | Always-on variants and every animation state were not covered. |
| Custom app | Browser application and package imports booted test images; desktop booted an installed graphics test app. | Use an image built for the selected model. |
| Passcodes | Browser tests covered numeric and gesture setup, off-wrist locking, rejected wrong entries and successful unlock. | Browser reload retention remains unverified. |

## Sensors, sound and factory tests

| Area | Recorded result | Limit |
|---|---|---|
| Touch | Desktop drawing and touch-grid tests responded to simulated input. | Does not establish physical touch-controller timing. |
| Crown | Desktop factory encoder test accepted presses and both rotation directions. | Full matched desktop/browser factory coverage is incomplete. |
| Motion | Desktop level, tilt and gyro tests responded to supplied values. | No physical calibration or sensor-noise validation. |
| Light | Desktop stock test displayed supplied lux and recorded a pass. | Shared controls alone do not establish identical browser results. |
| GPS | Desktop stock factory screen updated between simulated coordinate pairs. | No satellite acquisition or radio test. |
| Optical | Stock calculated heart rate and blood oxygen from raw synthetic samples and displayed history on desktop and browser. | Retention of optical history across a browser reload remains unverified. |
| Speaker and microphone | Desktop speaker/aging tests captured non-silent output; Windows microphone capture supplied PCM to the guest. | No completed four-hour aging run or complete browser microphone parity. |
| Motor | Desktop stock motor tests produced logged on/off transitions. | Browser vibration strength depends on the host device. |

The factory screens include operator-selected PASS buttons. A manually selected
PASS is not an independent hardware measurement. Full, partial and finished-unit
sequences, manufacturing radio modes and extended aging still need complete runs.

## Updates and recovery

A small app-and-resources package completed stock virtual Bluetooth transfer,
validation and reboot. The host installed the captured payload into virtual flash,
and the resulting app rendered. See [OTA coverage](/emulator/ota-recovery/#watch-3-pro-update-coverage)
for the distinction between guest validation and the host installer.

Full stock resource updates, interrupted-update recovery and automatic payload
extraction from arbitrary Watch 3 Pro NAND snapshots remain unverified.
Physical OTA, physical bootloader recovery and end-to-end Nothing X pairing
are not established by these tests. Local setup that opens the watch face is
not account pairing.

## Physical Bluetooth

One retail unit on stock 1.0.1.77, tested from Windows 11 with
`tools/cmf_watch.py` while the phone's Bluetooth was off. These are physical
results for this unit only.

| Area | Recorded result | Limit |
|---|---|---|
| Discovery | The watch advertises as `CMF Watch 3 Pro-XXXX`. | The default name filter matched only Watch Pro 2 before this change; `--address` works on any version. |
| AT shell | `info` returned version, serial, name, PID `335bbd62`, battery voltage, NTC temperature and accelerometer values without a pairing handshake. | While the watch is not connected to a phone, any nearby client can read these values. |
| Pairing | The Watch Pro 2 handshake succeeded on the first attempt, including the client name `CMF Watch Pro 2`. Reconnecting with the stored authkey also succeeded. | End-to-end Nothing X behavior after the PC pairing was not recorded. |
| `specs` | `0x8005` started a history push that ended with `0x0005` payload `02`; see [Data sync frames](/devices/cmf-watch-pro-3/data-sync/). | `0x907F` with an empty payload produced no `0xA07F` reply; static analysis shows the handler expects a single `00` byte. |
| Watch-face install | `wf-flash` appended a 110,181-byte FMC catalog face (`old_wf_id = 0`). The watch returned finish `1` and displayed the face, including its always-on variant. | Checked by eye on one face; animation timing was not measured. |
| `0xA055` dial list | Before the install: header `01 01 07 0e` and 7 ids. After: `01 07 08 0e` and 8 ids, with the appended id last. Byte 2 is the count and byte 3 reads 14. | Byte 3 is assumed to be capacity; the watch was not filled to confirm it. Byte 1 changed from 1 to 7, the appended dial's index, but its meaning is unconfirmed. Unlike Watch Pro 2, the appended dial is listed. |

## Physical storage collection

A complete XTX-device capture contributed by [ypx13](https://github.com/ypx13) contains 4 MiB NOR and 246 MiB logical NAND. All 2,048 NOR pages and 125,952 logical-NAND pages match their saved hashes and exported binaries; both exports match their manifests. The logging-restoration markers are clear. This verifies the supplied capture's consistency, not an atomic factory-state image or every device variant.

Both `udisk` and `res_f` parse as single-table FAT16 volumes. The stock OTA SDFS resource images match their captured regions byte-for-byte and pass archive/file checksum checks. The public [Storage Explorer](/storage-explorer/watch-pro-3/) uses reviewed boundaries, filesystem geometry and stock inventories; personal files and captured free-space totals are excluded.

The 256 MiB NAND main capacity follows the chip-ID lookup. Physical block management, OOB, endurance and feature ownership of every reserved region remain outside this validation. See [Storage and collection](/devices/cmf-watch-pro-3/storage/) for the full evidence and region functions.

Stock 1.0.1.77 disk and mount code maps `res_f` (file ID 15) to `/NAND2:`. Recorder code creates files in its `recording` directory, maintains `manage.info` and checks that volume's free space. The physical capture corroborates the directory and index. This is separate from the `/NAND:` app-storage volume; see the [storage trace](/devices/cmf-watch-pro-3/storage/#res_f) for code locations and limits.

The storage audit identifies 15 configured binary-record areas in `dstorage`, distinct factory/factory-writable/user NVRAM stores, separate NOR/NAND diagnostic backends and a checksum-valid captured recovery image. [Storage relationships and unresolved roles](/devices/cmf-watch-pro-3/storage/#how-stock-features-connect-to-storage) distinguish proven consumers from erased-but-unclassified reservations.
