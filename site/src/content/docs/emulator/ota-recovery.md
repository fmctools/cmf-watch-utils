---
title: OTA and recovery
description: Transfer a firmware update between virtual devices and check what happens after reboot.
---

The commands below use Watch Pro 2. Start with [First boot](/emulator/first-boot/).
Watch 3 Pro has a separately verified, narrower update test described below.
This guide uses two
local programs. QEMU runs the virtual watch. Netsim gives it a simulated
Bluetooth radio so the OTA client can talk to it without a physical adapter.

## Simulated Bluetooth

Find `netsimd` in the Android Emulator package. You can run this executable
without creating an Android device or signing in to Nothing X. Open a new
terminal and run:

```text
netsimd --instance 70 --hci-port 17310 --no-cli-ui --no-web-ui
```

Leave that terminal open. Use port `17310` in both QEMU and the OTA client.
If Netsim exits when the guest closes, start it again before the next test.

## Update protocols

- **Stock CMF OTA** uses the original watch app. It needs a synthetic pairing
  secret before it will accept an OTA request.
- **Actions OTA** works with a guest app exposing the Actions SDK OTA service.
  It uses a standalone AOTA file without a CMF trailer and skips stock
  pairing. See [Actions SDK OTA](/tooling/actions-ota/).

Both protocols default to negotiation. The guest responds to the setup
commands, and no firmware bytes are sent. Add `--transfer` to send the
file to the virtual watch.

## Stock pairing

Run the first command in the checkout. In a second terminal run the second
command. It gives the guest a random test secret, saves its virtual storage
to `local/paired-nor.bin`, and closes QEMU.

These examples use the same paths as the first-boot walkthrough. On Windows,
use `runtime/qemu-system-arm.exe` and add
`--runtime-dir "PATH_TO_UCRT64_BIN"` when launching QEMU.

```text
uv run cmf-watch-utils emu run --fixtures fixtures --qemu runtime/qemu-system-arm --rom runtime/compat.bin --headless --hci-port 17310 --qmp-port 17320 --seconds 120 --output runs/pairing
uv run cmf-watch-utils emu pair-fixture --hci-port 17310 --qmp-port 17320 --output local/paired-nor.bin
```

Port `17320` is QEMU's local control connection. The CLI uses it to save
the virtual storage. Keep the exported file local.

For Watch 3 Pro, add `--profile wp3-stock` to both commands and use Watch 3 Pro fixtures. Start a new guest with `emu run --profile wp3-stock --nor local/paired-nor.bin` before negotiating OTA. The stock app loads the synthetic secret into its authentication state during boot.

<span id="stock-update"></span>

## Watch Pro 2 stock update

Run these commands in order, each in a separate terminal. Give the first
command time to start, then start the recovery command before transferring.
Replace `local/stock-protocol-update.bin` with a compatible app/SDFS update.

```text
uv run cmf-watch-utils emu run --fixtures fixtures --qemu runtime/qemu-system-arm --rom runtime/compat.bin --nor local/paired-nor.bin --headless --allow-reboot --ota-snapshot --hci-port 17310 --qmp-port 17320 --seconds 450 --output runs/stage
uv run cmf-watch-utils emu recover --fixtures fixtures --qemu runtime/qemu-system-arm --rom runtime/compat.bin --reader runtime --gdb arm-none-eabi-gdb --qmp-port 17320 --pending-nand runs/stage/nand-staged.bin --output runs/install
uv run cmf-watch-utils emu ota --protocol stock --hci-port 17310 --image local/stock-protocol-update.bin --transfer --output runs/stock-transfer.json
```

The first command starts stock and saves its simulated NAND when stock asks
to reboot. The second waits for that reboot, reads the staged update through
the stock NAND driver, and writes a new `runs/install/nor.bin`. The third
sends the update. Boot the new file with `emu run --nor runs/install/nor.bin`
and a fresh output directory. A panel frame confirms that the installed
app started and drew something.

By default `emu ota` refuses a full Watch Pro 2 image whose resource files
(`res.bin`, `fonts.bin`, `res_e.bin`, `sdfs_k.bin`) differ from stock. Add
`--resources` to send such an image anyway. The guest's own installer then
decides per file: it writes a resource file only when the version in
`ota.xml` differs from the version the running app expects, and skips it
otherwise (`res_ver_check` lines on the UART). After `emu recover` and a
reboot, the boot check compares the installed resource versions with the
new app's table, so a version the app does not expect shows the
"connect to the app to upgrade again" screen instead of the launcher
(`res_chk`/`ver_chk` in `system_app_launch`). Expect a long transfer: the
whole image goes over simulated Bluetooth.

## Watch 3 Pro modeled recovery

Use `emu recover --profile wp3-stock` with Watch 3 Pro fixtures. The emulator can install an extracted `--pending-temp` payload when the supplied virtual NOR contains a valid pending OTA record. With `--crown-held --charger-connected`, it can restore the stock app and resources to a broken virtual NOR. Each operation writes a new NOR file that you can boot in QEMU.

In the Watch 3 Pro OTA test, the stock app received an app/SDFS update over
simulated Bluetooth, validated the TEMP payload and requested an OTA reboot.
The test recovered the exact TEMP bytes from the NAND snapshot and passed
them to the modeled installer along with the pending record captured from
NOR. The installed app drew its test screen on the next boot.

Automatic TEMP extraction with `emu recover --pending-nand` is currently
available for Watch Pro 2. For Watch 3 Pro, use `--pending-temp` with an
extracted payload.

## Verification and limits

- In the Watch Pro 2 stock test, the guest accepted the update, rebooted, and started
  Bad Apple after the emulator installed the staged package. The recorded test
  used a QEMU-only package with an empty AGPS trailer.
- In the Actions test, the guest accepted the image after transfer.
  Post-install boot is a separate check.
- Crown + charger rescue is a separate model. Given a deliberately broken
  virtual app, `emu recover --fixtures fixtures --nor local/broken-nor.bin --crown-held --charger-connected --output runs/rescue`
  restores stock app and resource data. Boot the resulting `nor.bin` to
  check the restore.

The emulator uses a replacement boot handoff. These tests do not establish
whether a real watch will enter recovery with a broken app or recover after
power loss or damage to its boot partitions. See
[Recovery & boot modes](/devices/cmf-watch-pro-2/internals/recovery/).

## Watch 3 Pro update coverage

A desktop QEMU test transferred a small app-and-resources package through the
stock Watch 3 Pro service. Stock validated the staged data, accepted the final
acknowledgement and requested an OTA reboot. The test recovered the exact staged
payload from the saved virtual NAND and checked it against the package. The
host installer applied it to a new virtual flash image, and the installed
application booted and drew its test screen.

The virtual stock transport accepts full WP3 packages with matching stock
resources. The validator checks the header, data and entry CRCs, entry
bounds and the manifest. For these full images the data end at
`0x14` is EOF on WP3. WP2 1.0.0.73 has a separate AGPS trailer outside
the data CRC, so compare its SHA-256 with the original before relying on it.
Both tested WP2 packages had the same trailer. The emulator checks its
magic and declared length. These checks cannot detect a changed payload.
TEMP-only emulator fixtures have separate rules and are unsuitable for
physical installation.

A second test used stock 1.0.1.77 and FMC 1.0.1.77-wp3.1 with the
[Watch 3 Pro storage layout](/storage-explorer/watch-pro-3/). The emulator
models 256 MiB of NAND main data with 246 MiB of logical storage. It uses
a compatible Winbond geometry rather than reproducing the XTX chip exactly.

| Interruption during transfer | Next boot | Retry with the same package |
| --- | --- | --- |
| After 390,747 bytes served | Stock launcher | Transferred 1,955,295 bytes again |
| After 1,564,895 bytes served | Upgrade QR screen after a resource check failed | Transferred 405,327 bytes and returned to the launcher after modeled installation |

Both retries produced the same application and system resource bytes as an
uninterrupted installation. The byte counts describe these runs. They are
not thresholds for recovery. The guest requested selected parts of the OTA
package, so the counts differ from the full download size.

A reverse OTA to stock 1.0.1.77 restored the stock application and booted.
The WP3 loader file remained on the app volume. Returning to stock does
not demonstrate a factory wipe. These tests used the guest OTA service and
a host installer for the final NOR copy. They do not cover loss of power
during that copy, a full NAND rewrite or the physical bootloader.

Automatic extraction from arbitrary Watch 3 Pro NAND snapshots remains unverified.
The test supplied an already extracted payload through `emu recover --pending-temp`.
Do not use the Watch Pro 2 `--pending-nand` walkthrough as a complete Watch 3 Pro
procedure. Select `--profile wp3-stock` when using model-aware commands.

## Application validation before boot

For Watch Pro 2, the desktop and browser launchers validate the
ACTH application header, declared payload length, header and payload checksums,
and boot vectors before starting QEMU. The same checks apply to raw application
files and the application inside a custom NOR image. The browser checks the final
files again after restoring saved watch storage. Encrypted ACTH applications are
not supported. Invalid images are rejected; their checksums are not repaired.

An image can pass its AOTA file CRCs and still fail the application's ACTH checksum.
Both levels must be valid. The built-in display demo includes its own valid ACTH
header and does not require a validation exception.

These additional pre-boot checks currently apply only to Watch Pro 2. Watch 3 Pro
retains its existing upload checks and OTA package validation.

These checks detect malformed boot images. They do not execute the physical
boot ROM or prove that a patch will work on a real watch. Peripheral behavior,
power loss, physical flash faults and hardware recovery still need separate
verification. A successful emulator boot is not clearance to flash a device. Launching
`qemu-system-arm` directly bypasses these launcher checks.
