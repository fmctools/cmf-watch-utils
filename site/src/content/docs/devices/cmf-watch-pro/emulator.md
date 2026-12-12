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
python emulator/wp1/prepare.py --image /path/to/stock-wp1.bin --output build/wp1-fixture
```

The fixture builder checks the reference package hash, extracts the supplied
resources unchanged and creates a synthetic 32 MiB NOR layout. It does not
supply a physical bootloader or reconstruct a measured physical flash map.
`--writable-mib 4` adds a synthetic writable volume when app or recording tests
need it. Without that option, do not assume writable app storage exists.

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

The browser uses the existing WP2/WP3 control layout. Its Stock and Custom
firmware choices are model-specific. The optional Apps preset appears only
when staging also receives matching `--apps-app` and `--apps-loader` files.
Custom firmware expects an extracted ACTH application, not an entire OTA file.
Selected files remain visible; **Apply and restart** carries those selections
through a one-use boot draft. This is not proof of automatic persistent virtual
watch-storage support on WP1.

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
| Battery and charger | Battery ADC, filtering and charge control | Displayed percentage can lag voltage changes |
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
