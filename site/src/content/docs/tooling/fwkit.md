---
title: fwkit CLI
description: Command reference for the offline firmware container toolkit.
---

`fwkit` is the offline half of the project: it parses the firmware containers, rebuilds them
byte-for-byte, and applies targeted edits. It never talks to a watch.

```bash
uv run fwkit --help
```

In the reference tables, `<file>`, `<image>` and similar names are placeholders,
not literal shell arguments. Replace each with your path, and quote paths with
spaces. Use `uv run fwkit COMMAND --help` for a command’s complete arguments.

## AOTA container

The observed WP1 11.0.0.57 package stores its nested AOTA and SDFS resources
without compression. Rebuilds preserve that encoding; compressed WP2/WP3
partitions retain their existing encoding. The builder refreshes the body CRC
at header offset `0x18`, covering bytes from `0x400` to the data-end offset at
`0x14`, excluding any trailing AGPS bytes.


| Command | Purpose |
|---|---|
| `fwkit info <image>` | Header, entry table, per-entry sizes and CRC status |
| `fwkit verify <image>` | Header CRC and every entry CRC |
| `fwkit unpack <image> <dir>` | Header, `ota.xml`, AGPS trailer and each partition |
| `fwkit pack <dir> <image>` | Rebuild an image from an unpacked directory |

## SDFS filesystem

| Command | Purpose |
|---|---|
| `fwkit sdfs-list <image>` | File table of an SDFS partition |
| `fwkit sdfs-extract <image> <dir>` | Extract all files |
| `fwkit sdfs-pack <dir> <image>` | Rebuild from a directory |
| `fwkit edit-sdfs <image> <partition> <name> <input> <out>` | Replace one file inside a partition of an AOTA image |

`fwkit.sdfs.pad_to(image, size)` rebuilds an SDFS image and pads it to the
requested file length while refreshing `total_size` and the body checksum.
This can preserve the stock image length; it does not resize the physical
partition. See [SDFS capacity](/devices/cmf-watch-pro-2/formats/sdfs/#capacity)
for the distinction between payload, image and partition sizes.

## RES strings and pictures

| Command | Purpose |
|---|---|
| `fwkit res-list <resfile>` | Strings in a RES table |
| `fwkit res-set <resfile> <key> <value> -o <out>` | Replace one string |
| `fwkit pic-list <resfile>` | Pictures and their codecs |
| `fwkit pic-decode <resfile> <index> <png>` | Decode a picture to PNG |
| `fwkit pic-set <resfile> <index> <png> -o <out>` | Replace a picture from PNG |
| `fwkit edit-res <image> <partition> <resfile> <key> <value> <out>` | Replace a string inside an AOTA image |
| `fwkit edit-pic <image> <partition> <resfile> <index> <png> <out>` | Replace a picture inside an AOTA image |

For WP1 ARGB8888 pictures, `pic-decode` preserves transparency in the PNG,
and `pic-set` and `edit-pic` preserve it when importing the replacement.
RGB565 and JPEG pictures remain opaque. Changing a picture codec or model is
not an automatic part of replacement.

## STY scene bundles

| Command | Purpose |
|---|---|
| `fwkit sty-info <file>` | Header and scene table |
| `fwkit sty-nodes <file>` | Nodes of the bundle |
| `fwkit sty-tree <file> <scene>` | Node tree of one scene |
| `fwkit sty-add-scene <file> ...` | Add a scene with fresh node ids |
| `fwkit sty-del-scene <file> ...` | Remove a scene and compact records |
| `fwkit sty-set-pic <file> ...` | Repoint an image node at another picture |
| `fwkit edit-sty-pic <image> ...` | Repoint a node inside an AOTA image |

## AJS animations

| Command | Purpose |
|---|---|
| `fwkit ajs-info <file>` | Record layout, frame count, fps and tiles |
| `fwkit ajs-extract <file> <dir>` | Extract frames as JPEG |
| `fwkit ajs-repack <dir> -o <file>` | Rebuild from JPEG frames |
| `fwkit ajs-set-frame <file> <index> <jpeg> -o <out>` | Replace a single frame |

## WFDL watch faces

| Command | Purpose |
|---|---|
| `fwkit wf-info <file>` | Package header and structure |
| `fwkit wf-res <file>` | Resource list with indices |
| `fwkit wf-tree <file>` | TLV node tree |
| `fwkit wf-unpack <file> <dir>` | Header, tree, resources and raw LZ4 blocks |
| `fwkit wf-set-res <file> <index> <png> -o <out>` | Replace one resource from PNG |
| `fwkit wf-build <base> <out> --resources <dir>` | Rebuild, replacing `NNN_*.png` |

For the rectangular Watch Pro (first generation), select `--device wp1` when
rebuilding or replacing a watch-face resource:

```bash
uv run fwkit wf-build default1.wfc rebuilt.wfc --device wp1
```

`wf-build` and `wf-set-res` use a 502-pixel resource dimension limit for WP1.
This accommodates the 410 × 502 images in its stock 11.0.0.57 faces. The default
remains `wp2`, with a 480-pixel limit; `wp3` retains that limit too. Selecting a
model does not convert a face to another watch or establish installation
compatibility. The four bundled WP1 faces were verified offline for checksums,
resource decoding and byte-identical reconstruction; transfer and on-watch
rendering remain unverified.

## app.bin

| Command | Purpose |
|---|---|
| `fwkit act-info <app>` | ACTH header fields |
| `fwkit app-scene-refs <app>` | Scene-id references in the app image |
| `fwkit app-patch-scene <app> ...` | Rewrite a scene-id literal and rebuild the header |
| `fwkit edit-app <image> <addr> <hex> <out>` | Patch bytes at a virtual address in `app.bin` and rebuild `TEMP` |

## Conventions

- Check an unchanged rebuild against the original image before relying on a parser for a new firmware version. Byte-identical AOTA rebuilds were verified on the reference builds for [Watch Pro 2](/devices/cmf-watch-pro-2/formats/aota/) and [Watch 3 Pro](/devices/cmf-watch-pro-3/formats/).
- Formats are documented per device in the device section; the layouts differ between
  firmware generations.
- `tooling/tests/selftest.py` runs the round-trip checks:

```bash
uv run python tooling/tests/selftest.py dumps/binaries/firmware/JX402_V1.0.0.73.bin
```

The selftest requires a firmware image supplied locally; the published dumps under
`dumps/binaries/` work as well.
