---
title: Experimental apps and loader
description: Watch Pro canvas app support, separate loader packages, native menu behavior and compatibility limits.
---

WP1 app execution is an emulator experiment. The success of a WP2/WP3 app in its
own emulator does not make its binary compatible with WP1. Do not install these
experimental firmware or loader files on a physical WP1.

## Installation layers

```text
Model-specific stock application patch
  └─ Custom Apps view (private view 240)
      └─ /NOR:/W1LOAD.BIN     checked W1LD loader package
          ├─ /NOR:/W1A00.BIN  app slot 0
          ├─ ...
          └─ /NOR:/W1A15.BIN  app slot 15
```

The stock application patch and loader are separate files. Updating the loader
does not require rebuilding the application patch. Its entry is added to the
stock Default app list; the stock grid layout is preserved and currently has
no Custom Apps tile. All original stock view records remain present.

The menu uses stock fonts and native event dispatch. Whole rows are tap targets.
Standard packaged app icons become 64-pixel thumbnails; an app without one uses
an initial. Thumbnail memory is released after deleting the menu objects and
before starting the app.

## Supported API

| Service | Current WP1 behavior |
|---|---|
| Screen geometry | 410 × 502 |
| Drawing | Rectangles and legacy 16-pixel-cell text |
| Presentation | Separate drawing and displayed frame buffers |
| Input | Touch events on the canvas |
| Timing | Elapsed milliseconds |
| Exit | App return and side-button teardown |
| Native LVGL command batches | Unsupported |
| App filesystem API, phone messaging | Unsupported |
| Audio, vibration, battery and wall-clock app services | Unsupported |
| Widgets and widget icon trailers | Unsupported |

Unsupported integer-returning operations return `-95`. Requesting ownership
of the back gesture ends the app with `-95`. Newer API minor versions are rejected.
The app thread is stopped before its UI, stack, image and frame buffers are freed.
Explicit Tic Tac Toe and Snake ports exercise this subset; general store-app
compatibility is not established.

## Package bounds

Apps retain the WP2A envelope with app kind 0 and canvas API minor 0. The code
allowance is 16 KiB. An optional standard WP2I icon prefix has a separate
27,664-byte allowance: a 16-byte descriptor and 96 × 96 RGB565+A8 pixels.
An icon-bearing entry must point after that prefix, inside the executable image.
Malformed dimensions, descriptor fields, checksums and entry points are rejected.
A package without an icon still has the original 16 KiB limit.

These are software bounds for this experiment, not measured physical WP1 limits.
Larger icon-bearing images use the stock image-memory allocator rather than
exhausting the small system heap. Emulator execution and repeated teardown are
checked; physical execution from that memory region remains unverified.

The loader uses kind 1 and a private 32-byte W1LD prefix. It specifies a version,
410 × 502 geometry, a zero 16-bit reserved field, eight stock-application hash
bytes and three odd relative entry offsets. The outer package entry must agree
with the run offset. This private identity is not an assigned public WP1 model ID.

## Browser installation

Stage an Apps profile with matching application and loader files. Select local
WP1-compatible packages, remove unwanted entries, and choose **Boot selection**
or **Apply and restart**. A loader override can be cleared to restore the bundled
loader. Changing selections alone does not modify a running guest.

The installer checks both FAT copies, partition bounds, file chains, allocation
overlap and package checksums before replacing app files. Unrelated files are
preserved, and failures leave the input unchanged. The FAT12 app volume is part
of the synthetic fixture, not a reconstructed physical WP1 filesystem.

## Verification checklist

Check normal launch, touch handling, side-button exit, app return, repeated
launches, reboot with saved virtual files, empty menus and full slot lists.
Also check an old icon-free package, an icon-bearing package, a missing loader,
a truncated loader and a bad checksum. Confirm that errors return to the stock
clock instead of leaving a deleted view on the navigation stack.

Do not infer OTA, recovery or physical installation support from these tests.
