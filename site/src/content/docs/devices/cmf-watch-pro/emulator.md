---
title: Emulator setup and validation
description: Build and use the experimental Watch Pro desktop and browser emulators, with their verified boundaries.
---

WP1 is an opt-in experimental target. Use a WP1-enabled runtime and the pinned
11.0.0.57 package. A normal WP2/WP3 runtime does not include this machine.
These steps operate on virtual files and do not connect to a physical watch.

## Browser preview

[Open Watch Pro](/emulator/watch-pro/) in a recent desktop Chrome or Edge. The
stock watch face starts automatically. The first visit prepares the browser
worker and reloads once; virtual files stay in the browser. Use the model menu
to switch between watches. This preview has the experimental boundaries listed
below; it does not pair with or update a physical watch.

## Prepare a local session

Follow the [repository setup](/getting-started/setup/) first. You also need an
ARM bare-metal GCC toolchain, the Actions SDK used by the emulator ROM builder,
and the emulator build prerequisites in the repository's emulator README.
Run commands from the repository root. Replace example input paths with your
own files; use a fresh output directory for each preparation or run.

```sh
python emulator/build.py --component qemu --experimental-wp1 --work-dir build/wp1 --output-dir dist/wp1 --sdk-root /path/to/action_technology_sdk
python emulator/wp1/build-rom.py --sdk-root /path/to/action_technology_sdk --output build/wp1-rom
python emulator/wp1/prepare.py --image /path/to/stock-wp1.bin --writable-mib 4 --format-writable --output build/wp1-fixture
```

The fixture builder checks the reference package hash, extracts the supplied
resources unchanged and creates a synthetic 32 MiB NOR layout. It does not
supply a physical bootloader or reconstruct a measured physical flash map.
`--writable-mib 4 --format-writable` adds an empty, formatted synthetic writable
volume for app or recording tests. Stock settings are initialized separately by
the browser preparation step. Without `--writable-mib`, do not assume
writable app storage exists. Omit `--format-writable` to exercise the stock
format path instead of initializing the filesystem on the host.

## Desktop

```sh
uv run cmf-watch-utils emu run --profile wp1-stock --fixtures build/wp1-fixture --rom build/wp1-rom/probe-rom.bin --qemu /path/to/wp1-enabled-qemu-system-arm --watch-face-preview --output runs/wp1
```

On Windows, select the runtime's executable and make its required DLLs available.
Use `--runtime-dir` when the runtime libraries are in a separate directory.
A graphical run needs Tcl/Tk; `--wish` selects its executable when it is not on PATH.

`--watch-face-preview` enters the initialized stock launcher cache for UI tests.
Omit it to inspect stock setup screens. This preview does not complete companion
pairing and does not create an authorized physical watch connection.

Touch and swipe the screen normally. The control to the right is the WP1 side
button, not a rotary crown. The shared panel provides frame visibility, PNG
capture, simulation controls, watch logs and motor logs. The virtual RTC follows
host time at startup. Charger input defaults to disconnected.

## Browser

Stage the same verified inputs with a WP1-enabled WASM build:

```sh
python emulator/web/stage-wp1.py --nor build/wp1-fixture/nor.bin --app build/wp1-fixture/app.bin --watch-face-preview --rom build/wp1-rom/probe-rom.bin --runtime /path/to/wp1-wasm --output build/wp1-web
python emulator/web/serve.py build/wp1-web --port 8191
```

Open `/emulator/watch-pro/` on the server. Use the supplied server: the runtime
requires cross-origin isolation and cannot run correctly from `file://` or an
ordinary server without the required response headers.

The staging flag prepares the pinned stock application and its checksums automatically.
Omit it to preserve the supplied setup flow; do not use it on an already patched
application.

The browser uses the shared WP2/WP3 control layout. Stock, Custom firmware and
Apps firmware use model-specific inputs. Custom firmware accepts a Watch Pro
AOTA package or an extracted ACTH application. Apps firmware requires matching
Watch Pro firmware and loader files, either staged with the page or uploaded
locally. Selected files remain visible; **Apply and restart** carries those
selections through a one-use boot draft. Config provides persistent virtual
watch storage as described below.

## Prepared storage and restart

Published scripts, runtime and fixtures share a content-versioned asset directory so cached files from different builds cannot be mixed.

The published browser image contains storage initialized by stock firmware during
preparation. Preparation boots a fresh synthetic watch, retains its settings and
history-store initialization, and verifies a second clean boot without the setup
reboot. The firmware, fonts, resource files and partition map stay unchanged.
No personal watch capture is used.

A new browser session, another face selection or a reset to the bundled image
starts from that initialized baseline. Users do not each repeat the initialization
reboot. Automatic saving then preserves their own emulator settings and history.
A factory reset requested inside stock firmware can still initialize storage and
restart normally.

If staging fresh files manually, initialize them before sharing the browser page:

```sh
uv run --locked --with playwright==1.55.0 python emulator/web/initialize_wp1.py build/wp1-web --channel chrome
```

Use an installed Chromium channel; `msedge` selects Edge on Windows. The command
accepts only the pinned fresh stock fixture and writes a value-free verification
report beside its manifest. It rejects existing saves, captures and changes to
protected firmware/resource regions. The publication preparation command runs
this step automatically.

When deliberately testing blank storage or factory reset, the watch can pause at
`system reboot, type 0x0!` while waiting for its watchdog reset. The page keeps its
restart message visible until stock startup finishes. A fatal exception or runtime
error needs its own diagnosis; that log line alone is not a fault report.

## Input timing

Touch states remain visible for at least 50 ms of guest time. Button states
remain visible for 80 ms. The stock on/off-key driver samples every 20 ms and
filters three samples; a short host click must survive enough guest polls,
especially when WASM runs slower than real time. Holding a host event for a
fixed number of browser frames does not provide that guarantee.

## Simulation boundaries

| Input | Stock path exercised | Limit |
|---|---|---|
| Acceleration | STK8321 range/configuration and repeating DMA | Acceleration, not a separate gyroscope |
| Battery and charger | Percentage selection uses a checked stock capacity hook; raw ADC inputs remain available to desktop tests | A custom application may use its own voltage calculation |
| Optical samples | VC9202 configuration, FIFO and interrupts | Raw samples are not prescribed HR/SpO2 values |
| Proximity/BIO | Factory optical readouts | Synthetic revision/event-clear policy |
| GPS | Checksummed NMEA through stock UART and power control | Rapid re-enable during pending shutdown remains unreliable |
| Temperature | Factory NTC/SoC ADC paths | Synthetic readings, not calibration measurements |
| Motor | PWM activity and motor log | No physical motor response |
| Microphone | Synthetic 1 kHz signal through ADC DMA | No host microphone capture |

There is no verified direct heart-rate or oxygen-result injection equivalent to
WP2. Do not report correct physiological measurement merely because a factory
screen changes when raw input changes.

## Audio

With writable virtual storage, the stock microphone diagnostic records synthetic
32 kHz, 16-bit mono PCM to `/NOR:/record.pcm`. It defaults to silence. Explicitly
set the microphone amplitude to generate a deterministic 1 kHz test waveform.
Direct stock PCM playback reaches the QEMU audio backend; aligned non-silent
samples have matched on both captured channels.

A separate opt-in, hash-checked clip service exercises the observed Aging ACT
path. Two complete clips matched all 59,680 reference samples on both 16 kHz
channels. Unknown clips and unsupported configurations fail. The service is not
an arbitrary ACT decoder, DSP emulator, effect processor or proof of physical
speaker fidelity. Packaged CLI audio options remain restricted until their
complete integration is verified.

## Validation and failure reports

All four bundled faces, 19 main stock screen entries and 36 further entries have
local coverage. Separate interaction checks cover arithmetic, stopwatch control,
alarm setup entry, watch-face navigation and sleep/wake. An entry capture does
not establish every conditional state or a complete feature workflow.

Firmware-free checks can be repeated without a vendor image:

```sh
python -m unittest discover -s tests -p 'test_wp1*.py' -v
```

Set `CMF_WP1_QEMU` to the experimental executable first and provide its runtime
libraries on PATH; otherwise emulator-dependent tests skip. Read the reported
skip reasons rather than counting skipped tests as passes. See
[troubleshooting](../troubleshooting/) for useful logs and recovery within the
emulator.

## Browser controls and downloads

The browser uses the same Config, Display, Power and Orientation controls as
Watch Pro 2 and Watch 3 Pro. Battery level is a percentage. Drag the 3D model
or use its arrow keys to change acceleration; use the exact axis inputs when
needed. Watch Pro has no emulated gyroscope or ambient-light device.

Config controls download caching, remembered settings and automatic watch
storage. Saves contain this emulator's NOR; there is no emulated NAND. A save
belongs to the same firmware, apps and face selection. Reopening starts the
watch again and restores its flash contents. It does not resume a running app.
Use Save now for an immediate checkpoint and Clear saved data to remove a
selected category. Browser clearing can still remove local data.

The FMC pickers request entries published for Watch Pro. An empty firmware or
app catalog does not mean packages for another watch are compatible. Load a
local Watch Pro AOTA package under Custom firmware, or choose its extracted
application image. The original stock package enters the same UI preview when
loaded this way. Other custom applications retain their own startup behavior.
Apps firmware accepts compatible local Watch Pro firmware, its matching loader
and removable app packages; full WP2/WP3 SDK compatibility is not implied.

FMC faces and local face files replace the first stock face in virtual storage.
Resources can extend beyond the display when the face clips or transforms them.
The installer checks resource sizes, compression, checksums and available
virtual space. If needed, it relocates the synthetic resource partition into a
free range without changing fonts or other partitions. This is an emulator
operation, not a supported physical-watch storage layout or flashing method.

A share link can select a compatible FMC face with `?watchface=ID` and firmware
with `?firmware=ID`. Selections appear in the corresponding controls. Local
uploads stay on the computer and are not included in a share link.

Watch sound plays PCM produced by the guest DAC; complete stock ACT decoding
remains unverified. Optical sensor signals provide a repeating test pulse and
simulated contact. Successful stock heart-rate and oxygen measurements and
history are not established by that mode. Direct result injection is not
available in this profile.

The browser fixture uses the shared empty-volume formatter before its first
boot. Preparation requires a new directory and never formats an existing user
volume.
