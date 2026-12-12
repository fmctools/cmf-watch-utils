<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./og_banner_dark_transparent.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./og_banner_transparent.svg" />
    <img src="./og_banner_transparent.svg" alt="CMF Watch Utils" width="640" />
  </picture>
</p>

<h1 align="center">CMF Watch Utils</h1>

<p align="center">
  Tooling and documentation for <b>CMF Watch Pro, Watch Pro 2 and Watch 3 Pro</b> — firmware container
  toolkit, BLE tooling, a QEMU emulator preview and reverse-engineering notes.
</p>

<p align="center">
  <a href="https://cmf.arnv.dev/"><img alt="Docs" src="https://img.shields.io/badge/docs-cmf.arnv.dev-FB471F?style=for-the-badge&logo=readthedocs&logoColor=white" /></a>
  <a href="https://cmf.arnv.dev/devices/cmf-watch-pro-2/"><img alt="CMF Watch Pro 2" src="https://img.shields.io/badge/device-CMF%20Watch%20Pro%202-black?style=for-the-badge" /></a>
  <a href="https://github.com/fmctools/cmf-watch-utils/actions"><img alt="CI" src="https://github.com/fmctools/cmf-watch-utils/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="https://github.com/fmctools/cmf-watch-utils/actions"><img alt="Pages" src="https://github.com/fmctools/cmf-watch-utils/actions/workflows/pages.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue?style=for-the-badge" /></a>
  <a href="https://github.com/fmctools/cmf-watch-utils"><img alt="Stars" src="https://img.shields.io/github/stars/fmctools/cmf-watch-utils?style=for-the-badge" /></a>
  <a href="https://github.com/fmctools/cmf-watch-utils"><img alt="Forks" src="https://img.shields.io/github/forks/fmctools/cmf-watch-utils?style=for-the-badge" /></a>
</p>

<p align="center">
  <a href="https://cmf.arnv.dev/"><strong>Read the documentation</strong></a> ·
  <a href="https://cmf.arnv.dev/llms.txt"><code>llms.txt</code></a> ·
  <a href="https://github.com/arnav-kr">Arnav Kumar</a> ·
  <a href="https://arnv.dev">arnv.dev</a>
</p>

---

> [!WARNING]
> Unofficial interoperability project. Not affiliated with or endorsed by Nothing / CMF.
>
> Firmware modification can permanently damage a device — read the
> [limitations](https://cmf.arnv.dev/devices/cmf-watch-pro-2/limitations/) before flashing
> anything.

## What it does

| Area | Result |
|---|---|
| AOTA / SDFS / RES / STY / WFDL / AJS parse and rebuild | verified offline, byte-identical round-trips |
| BLE authentication, shell/AT, watch-face upload | verified on Watch Pro 2 hardware |
| Stock CMF firmware OTA | verified on Watch Pro 2 hardware and over virtual BLE |
| Actions SDK OTA | offline validation and full virtual transfer through image acceptance |
| Watch Pro QEMU | Experimental desktop/browser stock preview on 11.0.0.57, with touch, side-button and modeled sensor inputs. See [WP1 scope](https://cmf.arnv.dev/devices/cmf-watch-pro/emulator/). |
| Watch Pro 2 QEMU | stock, onboarding, Bad Apple and Tilt Mouse booted to the panel on Windows |
| Watch 3 Pro QEMU | stock 1.0.1.77 boots in the browser and on desktop. See the [device profile](https://cmf.arnv.dev/devices/cmf-watch-pro-3/). |
| Watch Pro 2 virtual recovery | stock OTA reset and staged install booted Bad Apple. Modeled crown + charger restored stock after app corruption |

[Bad Apple firmware](https://github.com/fmctools/firmware-wp2-badapple)
is an example of building a custom Zephyr app for this watch. The
[Bad Apple case study](https://cmf.arnv.dev/devices/cmf-watch-pro-2/guides/bad-apple/)
explains how the player fits the watch's storage and memory.

## Install

Install Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). The workspace
uses Python 3.12 or later. Use the commands for your shell in the
[setup guide](https://cmf.arnv.dev/getting-started/setup/) to clone without large downloads,
then run:

```text
uv sync --locked
uv run cmf-watch-utils emu profiles
```

The [requirements table](https://cmf.arnv.dev/getting-started/requirements/) shows which
optional dependencies each task needs. Git LFS is needed only for fetching the firmware
through Git. The downloads below also have direct links.

## Contents

- [What it does](#what-it-does)
- [Install](#install)
- [Use](#use)
- [Emulator and Actions OTA](#emulator-and-actions-ota)
- [Downloads](#downloads)
- [Layout](#layout)
- [Documentation](#documentation)
- [Stock OTA protocol requirements](#stock-ota-protocol-requirements)
- [Testing](#testing)
- [Attribution](#attribution)
- [License](#license)

## Use

Download the reference firmware using the setup guide before running the offline
examples. Run commands from the repository root. On Watch Pro 2 `info` requires pairing;
a Watch 3 Pro on 1.0.1.77 answered it without pairing. BLE tooling (`wf-dials`, `wf-flash`) and
the offline unit tests have been verified on macOS (`aarch64`) against Watch Pro 2 `1.0.0.73`.
Start with `scan` and follow the [BLE guide](https://cmf.arnv.dev/tooling/ble-tools/).

```bash
# offline: parse and verify a firmware image
uv run fwkit info   dumps/binaries/firmware/JX402_V1.0.0.73.bin
uv run fwkit verify dumps/binaries/firmware/JX402_V1.0.0.73.bin
uv run fwkit unpack dumps/binaries/firmware/JX402_V1.0.0.73.bin work/aota

# BLE, read-only first
uv run python tools/cmf_watch.py scan
uv run python tools/cmf_watch.py info
uv run python tools/cmf_watch.py ota-state --duration 5
```

## Storage captures

Start the guided collector from the repository root:

~~~sh
uv run cmf-watch-utils storage collect
~~~

It finds the watch, checks compatibility, offers a quick test or full collection,
and resumes unfinished work. Full collections produce an offline Storage Explorer.
Live progress includes transfer speed and ETA.

The advanced `cmf-watch-utils storage` commands provide guarded NOR/logical-NAND capture, resume,
offline verification, NAND identification and separate Storage Explorer previews.
WP2 has bounded physical validation; the experimental WP3 profile is verified
against stock firmware and QEMU, without physical WP3 validation. See the
[storage dump guide](https://cmf.arnv.dev/tooling/storage-dumps/) for supported
hardware, log-writeback consent and capture limits. Generated previews do not
replace the published storage research.

## Emulator and Actions OTA

```bash
uv run cmf-watch-utils emu profiles
uv run cmf-watch-utils emu preflight --image local/update.bin
uv run cmf-watch-utils ota actions --image local/actions-update.bin
```

These commands run offline. The profiles are `wp2-stock` and `wp2-onboarding`
for Watch Pro 2 stock `1.0.0.73`, and `wp3-stock` for Watch 3 Pro stock `1.0.1.77`. Booting needs the project QEMU build, its
compatibility ROM, host runtime libraries and prepared local NOR/NAND fixtures with a NAND ID
sidecar. Use `emu prepare-fixtures` to generate these locally from the stock package and
pinned NAND ID table with an Arm-capable GDB. The interactive viewer also needs Tcl/Tk `wish`. Virtual BLE OTA needs a loopback H4
controller such as Netsim. Ordinary emulator use needs no watch, phone or BLE adapter.

The stock OTA client remains at `tools/ota_client.py`. Actions OTA uses a separate service
and expects a standalone app/SDFS AOTA with an outer `TEMP.bin` and no CMF trailer.
An explicit BLE address enables negotiation on hardware, which can show the update screen.
Physical transfer also requires `--flash`. The `emu ota` command stays on loopback.

The verified recovery flow used QEMU's compatibility ROM and a host model to check the
OTA reset, install staged app/SDFS data and restore a broken virtual app. The physical boot
chain and real crown + charger recovery remain unverified. The Windows runtime was tested.
Linux and macOS are build targets whose runtime integration remains unverified.

- [Emulator setup and commands](https://cmf.arnv.dev/emulator/)
- [Actions OTA reference](https://cmf.arnv.dev/tooling/actions-ota/)
- [Recovery evidence and limits](https://cmf.arnv.dev/devices/cmf-watch-pro-2/internals/recovery/)

## Downloads

Open the browser emulator for [Watch Pro](https://cmf.arnv.dev/emulator/watch-pro/), [Watch Pro 2](https://cmf.arnv.dev/emulator/watch-pro-2/) or [Watch 3 Pro](https://cmf.arnv.dev/emulator/watch-pro-3/). All three cache downloads and restore saved watch storage by default. The [browser guide](https://cmf.arnv.dev/emulator/browser-guide/) covers FMC catalogs, supported apps, share links and reset controls. For native builds, see the [emulator build guide](emulator/README.md).

The repository stores images with Git LFS. Use Git LFS to fetch them from a checkout or download
individual files below.

| File | Size | SHA-256 (first 16) | Description |
|---|---:|---|---|
| [`JX402_V1.0.0.73.bin`](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.73.bin) | 56.9 MB | `30903fc8ce6db4f8` | Stock factory firmware, `1.0.0.73` |
| [`JX402_V1.0.0.57.bin`](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.57.bin) | 56.1 MB | `cd4574f1f9fa3110` | Reconstructed older firmware; physical downgrade unverified |
| [`JX402_V1.0.0.73_badapple9.bin`](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/firmware/JX402_V1.0.0.73_badapple9.bin) | 54.1 MB | `4933e593d14bef6f` | Rebuilt image with the animation proof of concept |
| [`app_073.bin`](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/app/app_073.bin) | 2.4 MB | `30e7978c39d8fb79` | `app.bin` from the `1.0.0.73` image |
| [`app_057.bin`](https://media.githubusercontent.com/media/fmctools/cmf-watch-utils/main/dumps/binaries/app/app_057.bin) | 2.4 MB | `26fbe34c10343949` | `app.bin` from the `1.0.0.57` image |

Manifests with full hashes and per-entry CRC status:
[`firmware-1.0.0.73.json`](dumps/manifests/firmware-1.0.0.73.json) ·
[`firmware-1.0.0.57.json`](dumps/manifests/firmware-1.0.0.57.json)

## Layout

```text
tooling/src/fwkit/       format toolkit (AOTA, SDFS, RES, STY, AJS, WFDL, pictures, LZ4)
tooling/tests/           selftest.py, needs a firmware image
tooling/ghidra_scripts/  Ghidra analysis helpers
tooling/redact.py        removes device identifiers from logs before publishing
src/cmf_watch_utils/     packaged BLE, OTA and emulator CLI
src/cmf_watch_utils/emu/ model profiles, QEMU runner, viewer and recovery model
emulator/                QEMU machine, compatibility ROM, NAND reader and build recipe
tests/                   synthetic protocol and emulator checks
tools/cmf_watch.py       existing BLE CLI entry point
tools/ota_client.py      existing stock CMF OTA entry point
tools/spp_ota.py         SPP / RFCOMM experiments
tools/rfcomm.py          RFCOMM helper
tools/maputil.py         address and offset helpers
tools/legacy/            the original standalone unpack, decompress and xref scripts
tools/experiments/       one-off probes that established the pairing and OTA behaviour
site/                    Astro Starlight documentation site
dumps/                   firmware images, analysis output, logs, traces and samples
```

The documentation is organised per device, so new models can be added without duplicating the
tooling:

```text
site/src/content/docs/
  index.mdx               project home and device matrix
  about/                  project-wide documentation
  getting-started/        host setup and first steps
  tooling/                fwkit, BLE and Actions OTA references
  emulator/               browser and desktop setup, virtual OTA and limits
  devices/<model>/        protocol, formats, internals and guides for one device
  ai/                     agent-facing briefings
  dumps/                  manifests and downloadable images
```

## Documentation

```bash
cd site
pnpm install --frozen-lockfile
pnpm dev
```

Run these commands with Node.js 22.22 or later and pnpm 12. The local preview is at
<http://localhost:4321/>. The published site is <https://cmf.arnv.dev/>.

Key pages:

- [CMF Watch Pro 2](https://cmf.arnv.dev/devices/cmf-watch-pro-2/) — device profile and page map
- [Verified status](https://cmf.arnv.dev/devices/cmf-watch-pro-2/status/)
- [AOTA OTA flow](https://cmf.arnv.dev/devices/cmf-watch-pro-2/protocol/ota/)
- [Flash guide](https://cmf.arnv.dev/devices/cmf-watch-pro-2/guides/ota-flash/)
- [Bad Apple case study](https://cmf.arnv.dev/devices/cmf-watch-pro-2/guides/bad-apple/)
- [Dumps and downloads](https://cmf.arnv.dev/dumps/)
- [Roadmap and devices](https://cmf.arnv.dev/about/roadmap/)
- [Troubleshooting](https://cmf.arnv.dev/getting-started/troubleshooting/)
- [Agent context](https://cmf.arnv.dev/ai/context/)

For AI agents: [`/llms.txt`](https://cmf.arnv.dev/llms.txt) lists every page, and
[`/llms-full.txt`](https://cmf.arnv.dev/llms-full.txt) contains the full text.

## Stock OTA protocol requirements

These rules describe the stock CMF protocol.

1. INIT2 (`0x9040`) is written to the **OTA characteristic** `...ff01`. Sending it on `CMD_W`
   with a valid session can reboot the watch and drop the link.
2. The watch pulls data; the exact ranges it requests are served. Offsets are not monotonic.
3. On `0xA041`, `0x9041` with payload `A5` is sent. Without that end acknowledgement the
   update stays staged and is never committed.

## Testing

```bash
uv run --locked python -m unittest discover -s tests -v
uv run python tooling/tests/selftest.py dumps/binaries/firmware/JX402_V1.0.0.73.bin
cd site
pnpm build
```

## Star History

<a href="https://www.star-history.com/?repos=fmctools%2Fcmf-watch-utils&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=fmctools/cmf-watch-utils&amp;type=date&amp;theme=dark&amp;legend=top-left" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=fmctools/cmf-watch-utils&amp;type=date&amp;legend=top-left" />
    <img src="https://api.star-history.com/chart?repos=fmctools/cmf-watch-utils&amp;type=date&amp;legend=top-left" alt="Star History Chart" />
  </picture>
</a>

## Contributors

See the [contributing guide](CONTRIBUTING.md) for local setup, emulator smoke tests, and what to include in a pull request.

<a href="https://github.com/fmctools/cmf-watch-utils/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=fmctools/cmf-watch-utils" alt="Contributors" />
</a>

See the [full contributor graph](https://github.com/fmctools/cmf-watch-utils/graphs/contributors).

## Attribution

- [Arnav Kumar](https://github.com/arnav-kr) — [arnv.dev](https://arnv.dev)
- The watch-face upload behaviour was informed by the AGPL-3.0
  [`fmctools/fmc`](https://github.com/fmctools/fmc) project.
- Bad Apple is a copyrighted work; no animation frames are published in the documentation.
  The proof-of-concept image contains them, so the redistribution terms of that work apply to
  that file.

## License

AGPL-3.0. See [`LICENSE`](LICENSE) and
[Legal & attribution](https://cmf.arnv.dev/about/legal/).
