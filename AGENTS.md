# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.

## Mission

Maintain and extend CMF Watch Utils, the open tooling and documentation set for CMF watches:
parse and rebuild the firmware containers, talk to a device over BLE (authentication, shell
and AT commands, watch-face upload, firmware OTA), test firmware in QEMU, and document findings per device.

## Hard rules

1. **No device writes without explicit approval from the repository owner.** Read-only BLE
   commands (`scan`, `info`, `ota-state` and known read-only AT queries) are acceptable.
   Physical OTA negotiation requires approval, including stock `--dry-run`,
   stock `--stop-after-a040`, and Actions OTA with `--address`.
2. No `Interceptor.attach` on Dart AOT (`libapp.so`); it crashes the target.
3. No blanket killing of Python processes; only the specific process that was started.
4. No firmware binaries, vendor resources, watch-face or animation media, or personal data in
   commits — except the published dumps under `dumps/binaries/`, which are tracked with Git
   LFS. Personal data means MAC address, serial number, pairing secret, authkey, session key,
   GPS tracks and notification contents.
5. Preserve the stock CMF OTA sequence. INIT2 goes to the OTA characteristic, and the end
   acknowledgement is mandatory.
6. Comments in code are added only on request. The surrounding style is matched.
7. Windows PowerShell has no `&&`; commands are chained with `; if ($?) { ... }`. There is no
   `rg`, `head` or `tail`; `Select-String` and `Select-Object` are used instead.

## Repository map

```text
src/cmf_watch_utils/     packaged CLI, stock BLE and Actions OTA
src/cmf_watch_utils/emu/ model profiles, runner, H4 transport and recovery
src/cmf_watch_utils/storage/ guarded capture, NAND identity and offline previews
emulator/               QEMU machine, compatibility ROM, NAND reader and build recipe
tests/                  synthetic emulator and OTA checks
tooling/src/fwkit/      image/AOTA, SDFS, RES, STY, AJS, WFDL, pictures, LZ4
tooling/tests/          selftest.py (needs a firmware image)
tooling/ghidra_scripts/ Ghidra analysis helpers
tools/cmf_watch.py      BLE CLI: scan/pair/info/AT/dials/OTA
tools/ota_client.py     full AOTA OTA client
tools/spp_ota.py        SPP/RFCOMM experiments
tools/rfcomm.py         RFCOMM helper
tools/maputil.py        address/offset helpers
site/                   Astro Starlight documentation
site/src/content/docs/  documentation content, organised per device
dumps/                  manifests, downloadable images, redacted notes
```

Documentation layout:

```text
docs/index.mdx               project home and device matrix
docs/about/                  project-wide documentation
docs/getting-started/        host setup and first steps
docs/contributing/           shared firmware analysis workflow
docs/tooling/                fwkit and BLE tool references
docs/emulator/               emulator setup, boot, OTA and recovery
docs/devices/<model>/        protocol, formats, internals, guides for one device
docs/ai/                     agent-facing briefings
docs/dumps/                  manifests and downloadable images
```

## Environment

- Python 3.12+, uv workspace at the repository root: `uv sync`.
- CLI: `uv run fwkit <cmd>`; tools: `uv run python tools/cmf_watch.py <cmd>`.
- Documentation: `cd site && pnpm install && pnpm dev`; build: `pnpm build`.
- Physical BLE and QEMU firmware integration were tested on Windows. The emulator also has Linux and macOS build targets.
- Binaries under `dumps/binaries/` are Git LFS objects. A tools-only clone can skip LFS downloads.

## Established facts for the CMF Watch Pro 2

- AOTA: 0x400-byte header, 32-byte entries at 0x200, LZMA chunk streams, nested partitions
  (`TEMP.bin`, `res.bin`, `fonts.bin`, `res_e.bin`, `sdfs_k.bin`).
- SDFS: `sdfs.bin` magic, 0x20-byte header, 32-byte entries, 0x40 alignment, `sum32`
  checksums (not CRC32).
- Stock `res_e.bin` image length is **58,777,088 B**; named payloads total
  58,776,014 B. The verified NAND reservation is **64 MiB**. The difference
  is not writable FAT free space or verified safe expansion capacity.
- App: `app.bin` at base `0x10000000`, Thumb-2, ACTH header.
- BLE: MTU 23; payload frames are AES-CBC (fixed IV) with a CRC32-LE tail.
- Authentication: `authkey = sha256(r1||r2||secret)[:16]`,
  `session = sha256(nonce||authkey)[:16]`.
- OTA: `0x9052` → `A052 01`; `0x9040` **on `...ff01`** → `A040`; the watch pulls `A042`;
  the answer is `0x9042`; on `A041` the end is `0x9041` with payload `A5`.
- Watch faces: delete and append is the reliable update path.
- `.ajs`: 240×240 JPEG frames, fps byte `+0x07` (0 means 25); `9.ajs` is sport type 22, 8 s.
- The bootloader is not part of the AOTA image; no universal recovery has been proven.

These values are specific to firmware `1.0.0.73` on board `JX402`. Other devices and builds
are re-derived rather than assumed, and are documented in their own section.

## Emulator and Actions OTA

- The browser emulator has routes at `/emulator/watch-pro/`, `/emulator/watch-pro-2/` and `/emulator/watch-pro-3/`. Watch Pro is experimental; consult its device-specific scope. Use the browser for stock or
  custom firmware boot, watch faces, inputs, sensors and audio. Use desktop QEMU
  for Watch Pro 2 virtual Bluetooth OTA and modeled recovery. The bundled Bad Apple demo
  uses playback timing and is unsuitable as a guest timing reference.
- The browser page has its own HTML head in `emulator/web/index.html`.
  Verify its metadata and assets in the published build as well as the Astro site.
- Start with `uv run cmf-watch-utils emu profiles` and `emu preflight --image FILE`.
  `wp2-stock` and `wp2-onboarding` use JX402 stock `1.0.0.73`.
  The `wp3-stock` profile uses `jx402_08` stock `1.0.1.77`
  and a synthetic storage layout, with a separate verified WP2 package as the
  virtual NAND writer. For a boot, provide the project-built ATS3089C QEMU, the matching
  compatibility ROM and local virtual flash. Use `emu prepare-fixtures` to create flash
  from the reference AOTA, pinned NAND ID file and Arm GDB, or import existing fixtures.
- `emu ota` uses loopback H4 with an isolated controller. Use synthetic pairing
  data for stock. `emu pair-fixture` exports a paired NOR from a fresh stock guest.
  Negotiation is the default, and `--transfer` sends data to the guest.
- `ota actions --image FILE` is offline without an address. An address enables
  physical negotiation and can enter the watch's update screen. Both an explicit
  address and `--flash` are required to transfer to hardware. The Actions client
  expects standalone app/SDFS AOTA with outer TEMP and no CMF trailer.
- Report package preflight, guest boot, peer image validation and post-reset boot
  separately. Stock virtual OTA verified reset, TEMP read from captured virtual
  NAND, modeled install and boot. Actions verified guest validation. Crown + charger
  verified host-modeled stock rescue from a broken virtual app. These tests leave
  physical boot ROM, bootloader, recovery BLE and electrical failure modes unverified.
- Boot testing needs no phone, root or host BLE adapter. The separate Nothing X lab
  used a local binding fixture. Keep virtual flash, device state and lab credentials
  out of commits and published logs.

## Known unknowns

- ACTH checksum fields `+0x1C` / `+0x20` and `+0x0C = 0x62`.
- `.sty` type-2 `+0x18` font and style encoding.
- `album.cfg`, the `.wfdl` header byte `+0x17`, several SPP opcodes.
- `0xA055` capacity byte against the actual slot count (WP2 reports 7, WP3 1.0.1.77 reports 14;
  neither filled to capacity). WP2 omits side-loaded dial ids; WP3 listed an appended one.
- The UART recovery path is unverified.

## Working rules for changes

1. Format work proves a byte-identical round-trip before any edit.
2. Protocol work starts offline or on a virtual transport. Live device writes require approval.
3. The `fwkit` CLI output stays stable; the existing `cmd_*` plus argparse pattern is
   followed.
4. Documentation pages carry `title` and `description` frontmatter, and internal links use
   `/<page>/`. `pnpm build` in `site/` must pass with no broken links.
5. A new device gets its own section under `docs/devices/<model>/`, its own sidebar group and
   its own entry in the device matrix and the header switcher. Shared tooling stays
   device-agnostic.

## Verification

```bash
uv run --locked python -m unittest discover -s tests -v
uv run --locked cmf-watch-utils emu profiles
uv run fwkit verify dumps/binaries/firmware/JX402_V1.0.0.73.bin
uv run python tooling/tests/selftest.py dumps/binaries/firmware/JX402_V1.0.0.73.bin
cd site && pnpm build
```

## PII policy

The placeholder MAC is `AA:BB:CC:DD:EE:FF`. Real MAC addresses, serial numbers, pairing
secrets, authkeys, session keys, GPS tracks and notification contents are stripped from logs,
screenshots, issues and commits. `tools/.watch_state.json` is gitignored and never published.


## Documentation evidence and current emulator scope

Use current code and recorded results when changing support claims. Explain
inputs before commands, define model-specific terms, and keep historical run
sizes in the evidence archive. Troubleshooting belongs under Getting started;
do not describe emulator recovery as a physical recovery procedure.

Watch Pro 2 and Watch 3 Pro fixture preparation generates stock texture indexes.
Watch Pro has a separate experimental ATS3085C runtime and NOR-only fixture layout;
use its device-specific emulator guide rather than the WP2/WP3 NAND commands.
Watch 3 Pro has a verified small app/SDFS virtual OTA transfer, guest reset and
host-modeled install. Automatic extraction from arbitrary WP3 NAND snapshots,
physical recovery and full factory-test parity remain unverified. See the
site's OTA and recovery page for the precise boundary.

Documentation changes follow `site/src/content/docs/ai/documentation.md`, including
reader scenarios, evidence boundaries, link preservation and local verification.

Storage Explorer is generated from reviewed, value-free metadata in
`tools/storage_explorer/` to `site/public/storage-explorer/watch-pro-2/`.
Run `python tools/storage_explorer/build.py` after changing its sources or data.
Normal site builds need no firmware, private dump, device connection or Python
generation step. Keep partition purpose separate from captured contents and
clean-stock free-space claims. See the WP2 storage reference for evidence limits.

## Storage collection

- Keep raw dumps, capture databases and hardware logs outside the repository.
- `storage probe` checks a targeted firmware/hardware profile; do not bypass
  it for another chip or firmware. The profile is not a whole-firmware hash.
- NAND capture requires explicit log-writeback consent. If interrupted, check
  `runtimeLogRestoreRequired` and use `storage restore-log` before leaving the
  device. Restoring runtime logging does not require a firmware flash or reset.
- A bounded physical sample tests its sampled pages only. Do not describe an
  incomplete capture as a complete physical dump or a factory-state image.
- Generate private previews into a separate new directory with `storage preview`.
  Do not regenerate the published WP2 reference from a personal device capture.
- Document hardware findings without addresses, personal filenames or raw values.

- WP3 uses a separate experimental profile. Its cache and logger flag offsets
  differ from WP2. Stock-code and QEMU checks do not establish physical WP3
  geometry or manufacturer. Preserve that scope in exports and documentation.
- NAND tags preserve the raw cached word and lookup provenance. Do not infer
  manufacturer from model names, or capacity from a manufacturer label.
- Old WP2 manifests must remain readable and resumable when optional tags are
  added; identity labels must not silently replace chip/mapping/code checks.

### Guided storage collection

The beginner entry point is `cmf-watch-utils storage collect`. Keep model
selection separate from firmware and chip validation: an advertisement alone
does not establish capture compatibility. Retain explicit log-writeback consent,
watch-bound resume checks and runtime-log recovery before further capture.
Progress belongs on stderr; JSON results belong on stdout. A sample capture
must not be presented as a full dump or a complete Storage Explorer.

### WP3 storage reference evidence

A physical XTX WP3 1.0.1.77 capture contains 4 MiB NOR and 246 MiB logical NAND; all saved-page hashes and exported binaries were verified. The main-array 256 MiB figure follows the documented chip ID, not a raw physical capture. The stock OTA resource images match the captured SDFS regions. Both `udisk` and `res_f` are single-table FAT16 volumes; the SDK storage service currently reports `/NAND:` only. Do not combine capacities or infer app access to `res_f`.

`tools/storage_explorer/data.wp3.json` is reviewed public metadata, not a personal dump preview. Rebuild both public models with `python tools/storage_explorer/build.py`; preserve WP2 links and reference data. Keep contributor credit to [ypx13](https://github.com/ypx13) for physical-device dumps and collection validation in the WP3 docs and reference downloads. Raw dumps, private filenames, capture databases and captured free-space values are excluded.

WP3 storage relationships: `dstorage` has 15 stock binary-record areas totalling 1.875 MiB; its remaining 128 KiB is outside that table, not verified free. NOR IDs 6/7/8 select distinct factory/factory-writable/user NVRAM stores. Keep NOR panic-log snapshots, NAND runtime logs and crash memory separate. `res_g`, `big_data` and NOR `reserved` were erased in the supplied capture but remain unclassified; do not call them unused. The full map and evidence are in the WP3 storage reference.
