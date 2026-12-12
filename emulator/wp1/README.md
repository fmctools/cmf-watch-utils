# Experimental Watch Pro emulator

This is an incomplete model for stock Watch Pro firmware 11.0.0.57. It reaches
language selection and the pairing screen. It is not a WP1 app-loader release,
a physical recovery tool, or a supported replacement for the WP2/WP3 profiles.

The machine source lives in this directory. The normal emulator build excludes
it. To include it, use the existing emulator build prerequisites and a separate
build directory:

```sh
python emulator/build.py --component qemu --experimental-wp1 --work-dir build/wp1 --output-dir dist/wp1 --sdk-root /path/to/action_technology_sdk
```

Changing between normal and experimental configurations requires a fresh build
directory. The experimental archive has a `-wp1-research` suffix. Its executable
also includes the existing WP2/WP3 machine; their normal build configuration is
unchanged. The experimental machine name is `wp1-startup-probe`.

## Firmware-free register tests

After building the experimental executable, set `CMF_WP1_QEMU` to its absolute
path and run:

```sh
python -m unittest discover -s tests -p test_wp1_peripherals.py -v
```

The 24 register tests create temporary synthetic memory images; they do not
require vendor firmware, a watch or a Bluetooth controller. Without the
variable, the tests are skipped. Runtime DLLs must be on PATH on Windows.
These tests check the implemented register behavior, not a complete stock boot.

## Compatibility ROM and virtual storage

An ARM bare-metal GCC toolchain must be on PATH. `--arm-prefix` can specify its
prefix, including a directory. Both commands require a new output directory and
refuse to overwrite existing fixtures.

```sh
python emulator/wp1/build-rom.py --sdk-root /path/to/action_technology_sdk --output build/wp1-rom
python emulator/wp1/prepare.py --image /path/to/stock-wp1.bin --output build/wp1-fixture
```

`prepare.py` accepts only the reference package SHA-256 documented in the WP1
device page. It creates `nor.bin`, `app.bin` and `layout.json`. The 32 MiB NOR
capacity matches the stock firmware configuration (8,192 pages of 4 KiB at
application address 0x10153f6c). The partition layout remains synthetic; it does
not establish physical chip identity, bootloader contents or partition reservations. Resource payloads remain unchanged. No
Bluetooth or physical device operations occur in either command.

The ROM builder records source hashes in `probe-rom-manifest.json`. It uses
`emulator/rom/format.c` and the Actions SDK's Apache-2.0 `sw_math.c`. Most ROM
entry points remain unimplemented and trap rather than pretend to succeed.

For a headless research run:

```sh
qemu-system-arm -M wp1-startup-probe -L build/wp1-rom -bios build/wp1-fixture/nor.bin -kernel build/wp1-fixture/app.bin -display none -monitor stdio -serial none -icount shift=3,align=on,sleep=on -D wp1.log
```

These paths are examples relative to the repository root. Run the executable
produced by the experimental build, not an unrelated system QEMU. Initial
storage setup can cause several guest reboots. Flash changes live in emulator
memory; this command does not automatically save them between processes.

## Verified boundaries

- Stock logo, language picker, language confirmation and pairing screen render.
- Touch, language-list swipe, side-button wake and deep-sleep resume have local
  checks. This watch uses a side button; WP2 crown behavior is not assumed.
- Firmware-free peripheral tests cover timers, ADC, USB-disconnected state,
  I2C/DMA bounds, accelerometer reads, optical FIFO and GPIO interrupt edges,
  and DSP memory windows.
  DAC DMA, FIFO refill interrupts, 32/48 kHz drain timing, reload and stop
  have synthetic tests. Direct stock PCM playback is described below.
- A firmware-free ARM guest exercises graphics ROM calls, alpha endpoints,
  pixel order, fixed-point trigonometry, point/area rotation and the legacy
  eight-argument rotation-configuration ABI. All eleven graphics slots have
  implementations, including clipped RGB565/ARGB8888 rotation and bilinear
  interpolation. Reference behavior comes from the legacy SDK; matching the
  physical WP1 ROM pixel-for-pixel remains unverified.
- A simulated Bluetooth controller exposes the stock GATT services. That is
  not normal companion pairing or physical radio validation.
- Guest reset preserves virtual flash and the tested RTC retention registers.
  Complete physical reset and power-domain behavior remain unverified.

Runtime QMP properties on `/machine` control the simulated inputs:

| Property | Unit and range | Default |
| --- | --- | --- |
| `accel-x-mg`, `accel-y-mg`, `accel-z-mg` | Milligravity, -16000 to 16000 | 0, 0, 1000 |
| `battery-mv` | Millivolts, 2500 to 4500 | 4100 |
| `charger-present` | External power connected, 0 or 1 | 0 |
| `charge-current-ma` | Charge current in mA, 0 to 256; gated by guest charge enable | 0 |
| `ntc-adc` | Raw 14-bit ADC count, 0 to 16383 | 6000 |
| `mic-amplitude` | Peak signed PCM amplitude for a synthetic 1 kHz triangle, 0 to 32767 | 0 |
| `soc-temperature-adc` | Raw 12-bit ADC count, 0 to 4095 | 2504 |
| `optical-ppg0`, `optical-ppg1` | Raw optical samples, 0 to 4095 | 0 |
| `optical-proximity` | Raw proximity, 0 to 255 | 0 |
| `optical-bio` | Raw BIO count, 0 to 65535 | 0 |
| `optical-revision` | Synthetic revision register; -1 means absent | -1 |
| `optical-clear-events` | Experimental read-clears-events policy, 0 or 1 | 0 |
| `gps-latitude-e7` | Latitude in degrees × 10000000, ±900000000 | 125666667 |
| `gps-longitude-e7` | Longitude in degrees × 10000000, ±1800000000 | 452000000 |
| `gps-altitude-m` | Metres, -1000 to 100000 | 12 |
| `gps-fix` | Synthetic fix valid, 0 or 1 | 1 |

Use `qom-set` to change a value and `qom-get` to read it. Invalid values are
rejected without changing the previous input. Inputs survive guest reset within
the same process; they are not saved to a host configuration file. Accelerometer
samples respect the stock range register and saturate at the signed 12-bit
limits. This models acceleration, not a gyroscope or a physical calibration.
Battery voltage passes through the stock driver's filtering and saved estimate;
the watch's displayed percentage need not change immediately.

The VC9202 model provides identity, configuration, reset, nominal oscillator
timing, raw FIFO samples and GPIO63 interrupt delivery. Revision and event-clear
policies remain experimental. Under synthetic revision 0x25 with event clearing,
stock factory readouts show the injected proximity and BIO values. Accurate
heart-rate and oxygen measurements have not been established. These inputs are
sensor samples, not heart-rate or oxygen values.
Unsupported optical reads NACK. The stock helper
can ignore that error and print stale buffer contents, so a log value alone is
not evidence that a register was implemented.

The GPS model supplies checksummed GGA/GSV sentences through UART2 and IRQ24,
with GPIO-controlled power and configurable synthetic location. Register and
interrupt tests pass. Repeated untraced stock factory runs obtain a fix after
the initial stock receiver shutdown completes. Rapid re-enable
while that shutdown is pending remains unreliable. Receiver version replies and
assistance-data commands are not fabricated.

Isolated factory checks exercise LCD patterns, touch, acceleration, charger
state, NTC, battery readouts, and motor PWM activity. With the optional writable
NOR fixture, the stock microphone diagnostic records 32 kHz, 16-bit mono PCM to
`/NOR:/record.pcm` through emulated ADC DMA. Capture defaults to silence.
Set `mic-amplitude` explicitly to generate a deterministic 1 kHz triangle for
testing. Capture uses only simulated input. Host microphone access is absent.
Stock recording, PCM persistence and direct PCM output have local validation.
The current compatibility ROM fixes the earlier stream-allocation null fault.
DSP instruction execution remains unimplemented. An opt-in, bounded verified-clip
service supports the observed ACT path described below.

The initialized stock launcher and all four bundled faces have local desktop
and browser checks. Complete factory coverage, virtual OTA installation/rollback,
full app-loader compatibility and physical recovery remain unverified. The reference OTA does not contain a physical bootloader. Do not use
the synthetic fixture as an image to flash to a watch.

To run the firmware-free graphics guest, set `CMF_WP1_ROM` to the generated
`probe-rom.bin`, keep `CMF_WP1_QEMU` set, and run:

```sh
python -m unittest discover -s tests -p test_wp1_rom.py -v
```

The guest build uses `arm-none-eabi-` from PATH, or the prefix supplied in
`CMF_ARM_PREFIX`. It checks all alpha values and memory sentinels, including a
single source pixel at the end of PSRAM to detect reads beyond image bounds.

## Direct PCM audio validation

Stock microphone recording and its direct PCM player have local guest checks.
The synthetic microphone defaults to silence. Set `mic-amplitude` explicitly
from 0 to 32767 for the 1 kHz test waveform. This is not a host microphone.

The DAC model supports the observed mono signed 16-bit 16/32 kHz playback and
48 kHz boot configuration. Unsupported configurations stop with an error.
Use a generated compatibility ROM from the current `build-rom.py`; its explicit
synthetic audio ABI identity is metadata for the implemented guest interface,
not a measured physical ROM identity.

Host audio is opt-in. Set `QEMU_WP1_AUDIODEV=wp1` in the process environment and
pass a QEMU backend, for example:

```sh
-audiodev wav,id=wp1,path=playback.wav,out.frequency=32000,out.channels=2
```

The stereo WAV validation matched 92,928 non-silent samples from the stock
recording on each channel after alignment. A forced-mono WAV backend summed
both channels and doubled amplitude; no gain compensation was added to the
guest model. Capture edges remain qualified. Clearing DAC digital enable bit 0
pauses queued output; re-enabling it resumes on a fresh deadline. Firmware-free
checks cover this independently of FIFO reset. PCM success is not A2DP support.

## Verified ACT clip service

The machine can emulate the observed WP1 command, mixer and output-ring path for
fully matched stock ACT clips. This service consumes actual guest encoded bytes
and supplies their verified 16 kHz mono PCM to the guest output ring; the stock
audio track then submits DAC DMA. It does not execute DSP instructions or decode
arbitrary ACT input. Unknown input and unsupported configurations stop the service
without reporting stream completion.

Enable it explicitly with `QEMU_WP1_VERIFIED_ACT_BANK` pointing to a local
`stock-audio.bin` produced by `emulator/prepare-stock-audio.py`. The bank must have
SHA-256 `8995b8cb552059bcf548491b03696aeed026321f32401e9395f202cde7854742`.
The bank's WP2 reference resources are usable only where full guest byte identity
matches; WP1-specific clips are not silently replaced. No bank is bundled here.
Keep `QEMU_WP1_AUDIODEV=wp1` and use this capture backend for ACT playback:

```sh
-audiodev wav,id=wp1,path=act-playback.wav,out.frequency=16000,out.channels=2
```

Stock speaker diagnostics and ordinary factory Aging navigation both played
`aging.act`. Two complete Aging clips each matched all 59,680 reference samples
on both WAV channels after alignment, with no host backlog drops or service
errors. The first capture begins 11 samples before the aligned reference.
The guest still logs a processor-pool initialization warning; processing effects,
arbitrary ACT clips, physical speaker fidelity and four-hour Aging completion
remain unverified. The default microphone input remains silence.

## UI preview navigation

The packaged `--watch-face-preview` mode changes four guarded UI-routing
instructions in the pinned application and rebuilds both ACTH checksums. It
enters the stock launcher cache instead of pushing the clock as a standalone
view. The cache owns the adjacent Quick Settings, notifications and widget
screens. Bluetooth authentication and pairing records are not changed.

The renderer supports RGB565 coverage blending in direct-display composition.
LCD starts that select the display engine wait for its pixels; stale DMA
registers are not consumed for that source. Firmware-free checks cover alpha
clipping, RGB565 output and transfer completion.

These are emulator checks. They do not establish physical firmware installation
or complete stock-screen coverage.


### Side-button input timing

The stock 11.0.0.57 on/off-key device at `0x10149e00` points to runtime data
at `0x1801b818`. QEMU readback after normal initialization reports a 20 ms
poll interval and a sample filter count of three at data offset `0x44`.
The callback at `0x10133d5a` increments the counter at offset `0x45`,
compares it with that filter count, and reports only a stable state.

The browser bridge therefore preserves each side-button transition for 80 ms
of guest time. A 50 ms pulse can end before all three samples, particularly
while an app is rendering. Touch transitions retain their separate 50 ms guard.
These are emulator input timings for the pinned firmware, not hardware latency
measurements.

## Frame geometry and app menu

The desktop and browser share artwork-derived screen and case measurements in
`frame-geometry.json`. Run `python emulator/wp1/generate_frame_geometry.py` after
updating them; the regression test checks that generated masks stay synchronized.
This geometry is not a physical panel measurement. Use a bright grid when checking
corners, including exported PNGs and all frame colors.

The experimental app entry uses the stock normal/selected font resources and its
text-cache refresh path. Merely setting a different font property does not refresh
the stock text cache. The appended row has its own bounded focus update so stock
20-element resource arrays are not indexed as though they contain 21 elements.
Image and label backing memory is released on a subsequent GUI timer iteration,
after synchronous object-tree deletion completes. Native menu thumbnails are
released after their objects are deleted and before app execution begins.

See the WP1 device documentation for hardware, package formats, setup, app limits
and troubleshooting. Experimental app success does not establish physical OTA
or general WP2/WP3 SDK compatibility.

## Shared browser controls

The hosted browser uses shared range styling, 3D orientation geometry, download
cache and watch-storage controls. `power PERCENT CHARGER` selects an exact stock
percentage through a guarded capacity trampoline. Its original instructions
and context literal were checked in stock 11.0.0.57; the override is emulator
only. Unmatched application code keeps its original battery getter.

`snapshot TOKEN` writes the virtual NOR, an empty NAND payload and an acknowledgement
beside the input file. Shared IndexedDB storage accepts the WP1 32 MiB NOR/zero
NAND shape separately from WP2/WP3, preserving their existing save format.
The PCM bridge exports the actual DAC samples with the shared sample-rate,
sequence and epoch header. It does not imply complete stock ACT decoding.

FMC entries are filtered by `device="watch_pro"`. Firmware and face inputs are
validated before changing a copy of virtual storage. Face installation preserves
all files except the chosen first face, and can move the synthetic `res_a` region
into a free range. It does not alter the physical-device storage evidence.

For browser and app tests, prepare writable storage with
`--writable-mib 4 --format-writable`. This initializes an empty synthetic FAT
volume using the shared fixture formatter. It avoids formatting through the
guest on first boot. Omit `--format-writable` when testing the stock format path.
Existing user volumes are never formatted by this preparation step.

Browser publication prepares an initialized stock baseline using
`emulator/web/initialize_wp1.py`. It runs stock initialization once, keeps only
settings/history/filesystem changes, restores protected firmware inputs, and
verifies a second clean boot without the setup reboot before updating the staged
NOR and manifest. `prepare-wp1.py` invokes it automatically with Playwright;
raw desktop fixtures remain available for factory-initialization tests.
