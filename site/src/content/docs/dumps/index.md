---
title: Data index
description: Manifests, downloadable firmware images and redacted notes published with this project.
---

This section holds the artifacts behind the research: firmware images, manifests with hashes
and structure, and redacted notes.

## Downloadable images

The repository stores the images with Git LFS. Follow [Setup](/getting-started/setup/)
to fetch a specific file, or use a direct download below. A tools-only checkout can
leave the LFS files as pointers.

### Watch Pro stock firmware 11.0.0.57

- Size: 13,449,288 bytes
- SHA-256: `0ae464afecb3aa125724b2dfa37fa4a93aa8fc54c06b7be313024d713523362f`
- Board: `ats3085c_jx_watch_ext_nor_max`, as recorded in the OTA XML
- [Download original OTA](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/wp1/11.0.0.57/stock-ota.bin) · [Manifest and hashes](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/manifests/firmware-wp1-11.0.0.57.json) · [Firmware structure](/devices/cmf-watch-pro/firmware/)

The [WP1 artifact folder](https://github.com/fmctools/cmf-watch-utils/tree/main/dumps/binaries/wp1/11.0.0.57)
also contains the unchanged application, five SDFS filesystem payloads and four
stock watch faces. The [resource inventory](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/analysis/wp1/11.0.0.57/resource-inventory.json)
lists all 84 filesystem entries with offsets, sizes and hashes. Offsets are
relative to the named image, not physical flash addresses.

```sh
git lfs pull --include="dumps/binaries/wp1/11.0.0.57/**" --exclude=""
uv run fwkit verify dumps/binaries/wp1/11.0.0.57/stock-ota.bin
```

This is an original update package, not a complete device flash dump. It includes
the original AGPS trailer but no bootloader or personal device capture. Passing
checksums does not establish safe installation on physical hardware. Watch Pro
**11.0.0.57** and Watch Pro 2 **1.0.0.57** are different firmware versions for
different models.

### `JX402_V1.0.0.73.bin` (stock factory firmware)

- Size: 56,903,752 bytes
- SHA-256: `30903fc8ce6db4f8860bb554366635db3d2bcbb2d43827b3b50fbbac22b59353`
- Contents: the unmodified image shipped for the CMF Watch Pro 2 (`JX402`), firmware 1.0.0.73
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.73.bin) ·
  [manifest](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/manifests/firmware-1.0.0.73.json)

### `JX402_w3pro_V1.0.1.77.bin` (stock firmware)

- Board and version: `jx402_08`, `1.0.1.77`
- Size: 45,069,312 bytes
- SHA-256: `cf381188eb5fe26a14047a03697e68b58785bdcd01c4baf8703d4624650c6352`
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_w3pro_V1.0.1.77.bin) · [Device profile](/devices/cmf-watch-pro-3/)

```text
git lfs pull --include=dumps/binaries/firmware/JX402_w3pro_V1.0.1.77.bin --exclude=""
```

### `JX402_V1.0.0.57.bin` (rollback target)

- Size: 56,065,096 bytes
- SHA-256: `cd4574f1f9fa31106e3a0490a12069adf5a99c59cf0e4d7f52d58be60cd55716`
- Contents: firmware 1.0.0.57 for the same board, rebuilt from extracted parts
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.57.bin) ·
  [manifest](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/manifests/firmware-1.0.0.57.json)

### `JX402_V1.0.0.73_badapple9.bin` (rebuilt proof of concept)

- Size: 54,117,960 bytes
- SHA-256: `4933e593d14bef6f013db5f6d0a9760e36aaff63f052cf83a2dc54696ccff1ff`
- Contents: historical stock animation experiment, replacing a sport warm-up in `res_e`. This is separate from the source-built [Bad Apple firmware](/devices/cmf-watch-pro-2/guides/bad-apple/).
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.73_badapple9.bin)

### `app_073.bin` (application image for 1.0.0.73)

- Size: 2,465,920 bytes
- SHA-256: `30e7978c39d8fb79b825c7ebf69b4377d214e9cc6739a52f06dbb5ff7f13b490`
- Contents: `app.bin`, extracted from the `TEMP` partition of the 1.0.0.73 image
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/app/app_073.bin)

### `app_057.bin` (application image for 1.0.0.57)

- Size: 2,445,440 bytes
- SHA-256: `26fbe34c10343949fec53575021e8ab559e33aff13b6efa9974a34ae33ca1399`
- Contents: `app.bin`, extracted from the `TEMP` partition of the 1.0.0.57 image
- [Download](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/app/app_057.bin)

From an existing checkout, fetch just the application image:

```bash
git lfs pull --include="dumps/binaries/app/app_073.bin"
```

The proof-of-concept image contains third-party animation frames. See [Legal and attribution](/about/legal/) for licensing and redistribution boundaries.

## Manifests

[`manifests/firmware-1.0.0.73.json`](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/manifests/firmware-1.0.0.73.json)
records the size, SHA-256, header fields and per-entry CRC status of the stock image, plus the
published binaries. It serves as the reference for checking that a locally obtained image
matches the structure the tooling was written against:

```bash
uv run fwkit info dumps/binaries/firmware/JX402_V1.0.0.73.bin
uv run fwkit verify dumps/binaries/firmware/JX402_V1.0.0.73.bin
```

## Structural facts

Stock image `1.00_2509131556`, board `jx402_01_3089c`, 56,903,752 bytes:

| Entry | Offset | Stored | Raw | Notes |
|---|---|---|---|---|
| `ota.xml` | 0x400 | 1,832 | – | version and board metadata |
| `TEMP.bin` | 0xC00 | 1,317,084 | 2,492,928 | contains `app.bin` |
| `res.bin` | 0x142600 | 6,978,004 | 10,137,792 | RES string and picture pools |
| `fonts.bin` | 0x7EA000 | 7,813,200 | 9,513,344 | fonts |
| `res_e.bin` | 0xF5DA00 | 39,237,168 | 58,777,088 | SDFS with the `.ajs` animations |
| `sdfs_k.bin` | 0x34C9200 | 310,872 | 524,096 | system data |

Every partition is derivable from the image:

```bash
uv run fwkit unpack dumps/binaries/firmware/JX402_V1.0.0.73.bin work/aota
```

## Rollback target

The `1.0.0.57` image is a reconstructed older reference for offline comparison.
It is not a verified physical downgrade or recovery procedure. It carries the same board string (`jx402_01_3089c`) and the same
partition layout as the `1.0.0.73` image, and its application reports `1.0.0.57`.

| Property | Value |
|---|---|
| AOTA version string | `1.00_2408181820` |
| Size | 56,065,096 bytes |
| SHA-256 | `cd4574f1f9fa31106e3a0490a12069adf5a99c59cf0e4d7f52d58be60cd55716` |
| Provenance | Rebuilt from the unpacked parts with `tooling/rebuild_aota.py`; the header CRC and every entry CRC match the recorded metadata, and the result is byte-identical to earlier local rebuilds of the same image |
| Manifest | [`manifests/firmware-1.0.0.57.json`](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/manifests/firmware-1.0.0.57.json) |

Two caveats apply. The image is a reconstruction from extracted parts rather than a vendor
download, and the hardware downgrade remains unverified. Use the offline check below to
inspect the archive. See [Recovery & boot modes](/devices/cmf-watch-pro-2/internals/recovery/)
for the limits of using an older image as a recovery target.

```bash
uv run fwkit verify dumps/binaries/firmware/JX402_V1.0.0.57.bin
```

The version argument of INIT2 is a build value used by the updater, not the version string of
the image. The value that worked for `1.0.0.73` is `0100005a`.

## Analysis output

| Path | Contents |
|---|---|
| `analysis/functions.txt` | Every function found in `app.bin` with its address range |
| `analysis/function_map.tsv` | Function list with the size and flags used during the analysis |
| `analysis/strings.txt` | String table of the application image |
| `analysis/string_xrefs.txt` | Cross-references from strings to code |
| `analysis/blocks.txt` | Block inventory |
| `analysis/decomp/` | 231 decompiled function listings produced by the Ghidra scripts |
| `analysis/ghidra/` | Run logs of the Ghidra analysis sessions |

These files carry the knowledge extracted from the application image. They are regenerated with
the scripts under `tooling/ghidra_scripts/` against `dumps/binaries/app/app_073.bin`.

## Run logs and traces

| Path | Contents |
|---|---|
| `logs/ota_badapple9.log` | The OTA client log of the successful transfer, up to the commit prompt |
| `logs/ota_badapple9b.log` | The follow-up transfer that carried the end acknowledgement |
| `logs/ota_py.log`, `logs/ota_mod.log`, `logs/ota_mod3.log`, `logs/ota_pwned.log` | Earlier attempts, including the failed ones |
| `traces/sync_frames.json` | Captured notification frames used to map the protocol |

Device identifiers, the pairing secret and the authkey are replaced with placeholders in every
published log. The redaction tool is `tooling/redact.py`; it reads the identifiers from a local,
git-ignored map (`internal/redactions.json`) so that the values themselves are never committed.

## Samples

| Path | Contents |
|---|---|
| `samples/bt_watch.sty` | A STY scene bundle, extracted from the resource partition |
| `samples/watchfaces/wf1.bin` | A WFDL watch-face package, the sample used in the dial editing guide |
| `samples/*.png` | Pictures decoded from the picture resources, showing the codecs in output |

## Redacted notes

- [`ota-flash-run.md`](https://github.com/fmctools/cmf-watch-utils/blob/main/dumps/ota-flash-run.md) —
  the shape of a successful flash log with device identifiers removed.

## Personal data

The logs use placeholder identifiers. Keep raw captures and device-owned identifiers out of documentation changes. The firmware manifests identify builds with file hashes.
