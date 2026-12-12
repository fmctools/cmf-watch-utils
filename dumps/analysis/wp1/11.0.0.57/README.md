# Watch Pro stock reference: 11.0.0.57

The original OTA and extracted files are in `dumps/binaries/wp1/11.0.0.57/`.
Their SHA-256 hashes and sizes are recorded in
`dumps/manifests/firmware-wp1-11.0.0.57.json`.

The OTA contains a nested `TEMP.bin` with `app.bin` and `sdfs.bin`, plus
`res.bin`, `fonts.bin`, `res_b.bin` and `sdfs_k.bin`. The extracted application
and filesystems are unchanged. Four `.wfc` watch faces are copied directly
from `res.bin`. The complete original OTA retains its AGPS trailer.

`resource-inventory.json` lists all 84 SDFS files with their containing image,
offset, size, SHA-256 and checksum result. Inventory offsets are relative to
that image. AOTA entry offsets in the manifest are relative to their named
container. Neither list is a physical flash partition table.

Outer and nested AOTA header, data and entry checksums pass. All 84 SDFS file
checksums pass. These checks establish container integrity, not physical
installation safety. This is a stock update package, not a complete NOR or
NAND dump; it does not supply the device bootloader or personal device state.

## Reproduce extraction

Install the project using the repository setup instructions and fetch the
reference with Git LFS:

```sh
git lfs pull --include="dumps/binaries/wp1/11.0.0.57/**" --exclude=""
uv run fwkit verify dumps/binaries/wp1/11.0.0.57/stock-ota.bin
```

The `fwkit.image.Image` API reads the outer AOTA. Use `decompressed("TEMP.bin")`
with `fwkit.aota.parse` to enumerate its nested entries. Other filesystem
payloads are available through `decompressed(NAME)`. `fwkit.sdfs.parse` lists
each payload's files; `Entry.data(image)` returns the unchanged file bytes.
Compare each result with the manifest and inventory before using it.

Watch Pro firmware **11.0.0.57** is a different model and version from
Watch Pro 2 firmware **1.0.0.57**. Their images are not interchangeable.
