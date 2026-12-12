---
title: Troubleshooting
description: Diagnose experimental Watch Pro emulator setup, input, app and graphics problems.
---

## Language or QR screen appears

This is expected when booting the unmodified setup flow. For UI testing, use
`--watch-face-preview` on desktop or a prepared UI-preview application in the
browser. This enters the initialized launcher cache without completing pairing.
It does not enable normal Nothing X pairing or authorize physical operations.

## The screen is black

Press the side button once and allow the guest to resume. If it remains black,
expand the Watch log and check for a fatal error. A missing frame, an asleep
panel and a crashed guest have different causes; a black screenshot alone cannot
distinguish them. If the emulator reports a crash, use its Restart action and
retain the failing run's logs before starting a new session.

## Swipes open the picker or do not navigate

Confirm that the normal launcher cache was initialized. Opening only clock view
16 bypasses required setup. Use the current WP1 runtime and preview builder
together. Short browser events also need the guest-time input queue; an older
runtime can lose them even when the page's controls are current.

## Browser reports cross-origin isolation is required

Run `emulator/web/serve.py` and open its HTTP URL. Opening the HTML as a local
file or using a server without isolation headers will not provide the runtime's
required shared memory. Reload after replacing a staged runtime; keep its JS,
WASM, worker and build profile from the same build.

## Apps firmware does not start

Select matching Watch Pro firmware and a W1LD loader in the Apps firmware preset.
The page can include these files when staged with `--apps-app` and
`--apps-loader`, or accept compatible local uploads. WP2/WP3 firmware and loaders
are not interchangeable with these experimental Watch Pro files.

## Startup pauses at a reboot message

The published image is initialized during preparation and checked for a boot
without the setup reboot. Manually staged blank storage and a stock factory reset
can still request that reboot. Keep the page open while its restart message is
shown. If you are preparing a page for others, follow
[prepared storage](../emulator/#prepared-storage-and-restart) so each user does
not have to repeat initialization.

## Custom Apps entry is missing

Use the matching application patch and select the watch's Default app-list mode.
The stock grid currently has no Custom Apps tile. A correct loader file alone
cannot add a menu entry to an unpatched stock application.

## An app is not listed or does not launch

Check its model-specific build, canvas API minor, code size, checksum and entry
point. Icon pixels require a valid standard descriptor and an entry after the
icon prefix. The experimental runner does not implement the complete current
WP2/WP3 SDK. Review the [app support table](../apps/#supported-api) before treating
an unsupported service as an emulator crash.

## Battery, heart rate or oxygen does not match a control

The browser percentage control uses a checked stock capacity hook. Desktop raw
voltage inputs still pass through stock filtering and retained estimates. Raw
optical values feed a driver path, not a direct result setter. Changing those
inputs does not prove or prescribe a particular heart-rate or oxygen reading.
See [simulation boundaries](../emulator/#simulation-boundaries).

## GPS does not update immediately

The stock receiver has a boot-time shutdown path. Wait for it to finish before
a factory test. Rapid re-enable while shutdown is pending remains unreliable;
restarting the receiver repeatedly can hide the original failure.

## Graphics look wrong near corners

Use a bright full-screen grid to distinguish screen clipping from artwork.
Desktop and browser should use the geometry generated from
`emulator/wp1/frame-geometry.json`. Black stock backgrounds can hide an incorrect
mask. The geometry follows artwork and is not a physical panel measurement.

## Reporting a reproducible problem

Include the firmware version, runtime build identity, selected boot preset,
action sequence, screenshot and Watch/QEMU logs. State whether it occurs after
a fresh boot or only after another action. Do not share personal flash dumps,
pairing secrets or notification contents. Keep the run directory when a failure
occurs so logs are not replaced by the next session.
