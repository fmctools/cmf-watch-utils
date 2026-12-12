---
title: Firmware structure
description: Watch Pro AOTA containers, ACTH application checks, resource placement and patch boundaries.
---

## Reference identity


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

## Package hierarchy

```text
Stock OTA package (AOTA)
├── ota.xml          package metadata and payload checksums
├── TEMP.bin         nested AOTA
│   ├── ota.xml
│   ├── app.bin      ACTH application
│   └── sdfs.bin     embedded filesystem resources
├── res.bin          SDFS resource filesystem
├── fonts.bin        SDFS font filesystem
├── res_b.bin        SDFS resource filesystem
├── sdfs_k.bin       SDFS resource filesystem
└── AGPS trailer     data after the AOTA payload region
```

The nested application is 1,685,632 bytes. Its SHA-256 is:

```text
c1575158e9c741dffedbf7b4ecdf2372036f0616521d10a5433feb29f8a280f1
```

The examined nested TEMP.bin and resource images are uncompressed. Do not assume
the compression used by WP2/WP3 reference packages also applies to WP1.

## Container checks

The outer and nested AOTA containers have header, body and per-entry checksums.
XML metadata must agree with rebuilt payload sizes and checksums. Updating only
a table entry or only the XML leaves an inconsistent package.

In the reference image, the AGPS region begins at byte 12,206,592. The trailer
is 1,242,696 bytes, with a declared payload of 1,242,672 bytes after its 24-byte
header. Preserve the original trailer when testing a rebuild; its presence is
not interchangeable with WP3's trailer rules.

The outer header board string is truncated to `ats3085c_jx_watch_ext_no`, while
the XML uses `ats3085c_jx_watch_ext_nor_max`. Do not reject this verified stock
image merely because those two strings are not identical.

An unchanged rebuild is byte-identical. An application-only experimental rebuild
has also passed independent outer/nested checksum, entry and XML checks, while
preserving resource payloads and AGPS bytes. These are offline format checks,
not a verified physical update or complete virtual OTA transfer.

## ACTH application

The application maps at `0x10000000`. Its first 512 bytes contain the ACTH header;
the vector table follows at offset `0x200`. The pinned image starts with stack
pointer `0x01002d40` and reset vector `0x100a491d`.

| Header offset | Meaning in the examined image |
|---|---|
| `0x18` | Declared application body length after the 512-byte header |
| `0x1c` | Complement of the 32-bit body word sum |
| `0x20` | Header checksum field |

The original declared body span is `0x19b4a0`. The complete extracted file has
480 further bytes outside that span. Validate the declared span; treating every
byte after the header as the original body incorrectly rejects this stock image.
A rebuilt image must set a consistent body length and both checksums.

## Stock UI organization

Stock views are registered in 24-byte records. The reference table at
`0x10037198..0x10037be8` contains 110 records. The launcher initializes a cache
of neighboring views used for watch-face swipes. Entering the clock directly
without initializing that cache does not reproduce normal navigation.

The experimental app patch retains those records, changes the App List handler
and adds private view 240. Its bounded child-count wrappers keep the stock
20-element resource arrays from indexing an appended custom row. The public
WP2/WP3 model IDs and stock resources remain separate from this experiment.

## What the OTA does not provide

The OTA is not a complete flash dump. It does not establish physical bootloader
contents, reserved areas, factory data, pairing records or a recovery route.
The emulator compatibility ROM supplies selected ROM functions; it is not a
dump of the watch's ROM. See [hardware and storage](../hardware/) and
[experimental apps](../apps/) before interpreting emulator results.

## Reference downloads

The [Data index](/dumps/#watch-pro-stock-firmware-110057) provides the original
stock OTA, extracted application and filesystems, four stock watch faces, and
a manifest with hashes. The resource inventory records file offsets within
each image; it does not describe physical flash addresses.
