# Storage Explorer

Editable sources for `/storage-explorer/watch-pro-2/`, `/storage-explorer/watch-pro-3/` and their portable downloads.
The reviewed `data.json` contains reference metadata and aggregate evidence, not
firmware bytes, raw dumps, installed apps or personal record values. Stock
firmware version and package hash identify the resource inventory. Captured
device observations are kept separate from stock package contents.

From the repository root, rebuild with Python 3.12 or later:

```sh
python tools/storage_explorer/build.py
```

Alternatively, use the project's Python environment:

```sh
uv run --locked python tools/storage_explorer/build.py
```

The script uses only the Python standard library. It validates hierarchy sums,
IDs and explicit address bounds and writes the page and four reference downloads
to the corresponding `site/public/storage-explorer/watch-pro-2/` and
`site/public/storage-explorer/watch-pro-3/` directories. SVG and PNG posters are generated
in the browser. No watch connection, private dump, firmware extraction, network
request or vendor SDK is required to regenerate the site files. Normal Astro
builds copy the committed generated files and do not invoke Python.

Update sources here and regenerate the public files together. Do not hand-edit
generated HTML. Keep verification limits and evidence provenance when changing
labels; a known partition purpose does not establish factory contents, free
space or safe reuse. The JSON schema and Markdown come from
`reference_exports.py` and share the same hierarchy as the interactive page.

Lilex is distributed under SIL OFL 1.1; its license is in `assets/Lilex-OFL.txt`
and embedded in the HTML. Other downloadable files contain metadata only.

## Verification

From the repository root:

```sh
python -m unittest discover -s tests -p test_storage_explorer.py -v
```

The tests cover physical/logical accounting, all partition ranges and purposes,
the writable-storage evidence boundary, the captured resource-checksum warning,
and the distinction between exercise animations and watch faces. After a UI
change, also build the site, follow the storage-docs link to the explorer and
back, test Map/List and search, check narrow-screen layout, and exercise all
download formats. Open the downloaded HTML offline and check navigation and
re-export without network access.

## Separate previews from captured dumps

The packaged CLI reuses this viewer without changing `data.json` or the public
reference. Its output directory must be new or empty:

```sh
uv run cmf-watch-utils storage preview --nor ../captures/nor.bin --nand ../captures/nand.bin --output ../captures/preview --label "WP2 capture"
```

Completed collector directories are also accepted. Inputs must match a supported
storage profile: WP2 1.0.0.73 or experimental WP3 1.0.1.77, each currently using
4 MiB NOR and a supported 123 or 246 MiB logical NAND geometry. The generator reads
the supplied partition table, validates filesystem structures and records
source hashes and address spaces. It does not assume factory contents or
classify erased gaps as free file space. Unsupported hardware needs its own
verified profile. File names are omitted unless `--file-names` is supplied.

See `site/src/content/docs/tooling/storage-dumps.mdx` for capture, resume,
logging restoration and sharing limits. The capture preview has its own
metadata/download schema version; the existing stock reference remains separate.

Physical WP2 validation uses bounded captures and explicit interruption
and resume. It does not turn a partial capture into a full image: `preview`
requires complete inputs. Whole-read retries are bounded and visible, and
NAND cache headers remain checked before and after reading the payload.
Use saved complete inputs to test exports separately from an ongoing capture.

Capture metadata supports WP2 and the experimental stock-WP3 profile. Model
identification follows checked NOR code; capture manifests from another model
are rejected. WP3 previews use WP3 titles, links and download filenames.
NAND manufacturer/device tags come from capture metadata, retain the raw ID
and lookup source, and remain unknown for raw files lacking identification.
The WP3 geometry and chip identity used in QEMU are model values, not physical
WP3 measurements. Never substitute them into the published WP2 reference.

## Watch 3 Pro reference

`data.wp3.json` records reviewed WP3 1.0.1.77 XTX partition boundaries and FAT16 geometry plus stock OTA resource inventories. It excludes personal filenames, installed apps, captured usage/free-space totals, device identifiers and raw dump hashes. Physical-device dumps and collection validation were contributed by [ypx13](https://github.com/ypx13). The same standard-library build generates both model routes and all portable reference downloads.

Stock SDFS images were compared byte-for-byte with their captured resource regions before their stock filenames were included. Physical NAND management blocks and OOB were not acquired. The 10 MiB profile difference is not a contiguous free tail. Stock WP3 disk setup maps file ID 15 (`res_f`) to `NAND2`; the mount loop exposes `/NAND2:`. Recorder code uses its recording directory and management index, and the useropus service uses `ai_rec.opus`. This is recording capacity, not additional `/NAND:` app space. Code locations and remaining limits are documented in the WP3 storage page; personal recording names and allocations stay excluded.

The WP3 reference also shows the 15 configured binary-record areas inside `dstorage` and its 128 KiB remainder outside that table. Slots are format reservations, not current usage or available files. NVRAM IDs 6, 7 and 8 have distinct factory/factory-writable/user roles; NOR log snapshots, NAND runtime logs and crash storage remain separate. The storage page tracks unresolved consumers and schemas explicitly.
