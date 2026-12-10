# CMF Watch 3 Pro storage reference

Firmware: 1.0.1.77. Analysis date: 2026-12-10.

Stock OTA resources and verified physical-device partition boundaries; not a factory-state dump.
Filesystem nodes show formatted capacity, not personal file allocations or factory free space.
The main NAND capacity follows the documented chip identity; physical management blocks and OOB were not collected.
Logical NAND offsets are not physical NAND addresses. Areas represent byte sizes, not physical adjacency.
A partition name or erased region does not establish safe reuse or SDK access.

## Contributors

- [ypx13](https://github.com/ypx13): Physical-device NOR and logical-NAND dumps and collection validation.

Stock package SHA-256: cf381188eb5fe26a14047a03697e68b58785bdcd01c4baf8703d4624650c6352.

## Regions

### Watch 3 Pro

272629760 bytes. WP3 1.0.1.77 storage reference. Partition boundaries and filesystem geometry come from a verified XTX device capture; resource inventories come from the stock OTA. Personal files and free-space totals are excluded.

Verification: Stock package and physical logical-NAND/NOR capture evidence.

Contributor: ypx13 — https://github.com/ypx13; physical-device dumps and collection validation

### Watch 3 Pro / NAND

268435456 bytes. XTX XT26G02D ID lookup. Spare/OOB bytes are outside this main-area total.

Verification: Main capacity from documented chip identity; not a raw physical dump.

Manufacturer: XTX

Cached driver ID: 0x3200320b

Documented device lookup: XT26G02D

Capacity basis: Documented chip identity; physical main array not directly acquired

### Watch 3 Pro / NAND / Logical NAND

257949696 bytes.

Verification: Complete driver-exported capture verified.

### Watch 3 Pro / NAND / Logical NAND / fw0_temp

3670016 bytes. Temporary update staging on NAND. Staged bytes are not an installed-app budget; the staging contents can change independently of the active application.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [0, 3670016).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k

1048576 bytes. SDFS archive with startup and shutdown resources, ring1 through ring5, alarm and find sounds, and test assets. Asset presence does not establish that every selection is exposed in the stock UI.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [3670016, 4718592).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin

705088 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [3670016, 4375104).

Stock image SHA-256: e186cba95a25eceaea449ef16570a2d6a4074d08b397d1da8813d5e963119950

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / welcome.act

3200 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3670656, 3673856).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / tst.bin

4196 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3673856, 3678052).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / sdfs.txt

10 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3678080, 3678090).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / ring5.act

1162 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3678144, 3679306).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / ring4.act

3520 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3679360, 3682880).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / ring3.act

5694 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3682880, 3688574).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / ring2.act

5164 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3688576, 3693740).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / ring1.act

15556 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3693760, 3709316).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / poweroff.act

3212 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3709376, 3712588).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / logo.sty

204 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3712640, 3712844).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / logo.res

15124 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3712896, 3728020).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / find.act

6532 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3728064, 3734596).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / fcc.bin

37776 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3734656, 3772432).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / di.act

654 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3772480, 3773134).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / alarm.act

22084 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3773184, 3795268).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / aging.act

7470 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3795328, 3802798).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / aeopus.dsp

181476 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3802816, 3984292).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / admusic.dsp

390748 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [3984320, 4375068).

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / sdfs_k.bin / Stock archive tables and padding

1306 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / sdfs_k / Outside supplied stock image

343488 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / dstorage

2097152 bytes. Binary object store, not a FAT filesystem. Stock code configures 15 areas for configuration, health history, GPS, schedules and tracking. Slots describe the format, not live usage. Complete binary field schemas remain unclassified; personal records are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [4718592, 6815744).

Area table: 0x1021f4ec: 15 entries of 36 bytes

Initialization: 0x100b6044; file ID 249

Configured bytes: 1966080 (1.875 MiB)

Outside configured areas: 131072 bytes; reuse unverified

### Watch 3 Pro / NAND / Logical NAND / dstorage / Configuration group 0

32768 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4718592, 4751360).

Type ID: 0

Relative offset: 0x0

Configured slots: 2

Slot stride bytes: 16384

Object bytes: 15920

Role evidence: Default-backed object in data_storage_user_init at 0x100bb23c

### Watch 3 Pro / NAND / Logical NAND / dstorage / Configuration group 1

24576 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4751360, 4775936).

Type ID: 1

Relative offset: 0x8000

Configured slots: 2

Slot stride bytes: 12288

Object bytes: 9264

Role evidence: Default-backed object in data_storage_user_init at 0x100bb23c

### Watch 3 Pro / NAND / Logical NAND / dstorage / Configuration group 2

8192 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4775936, 4784128).

Type ID: 2

Relative offset: 0xe000

Configured slots: 2

Slot stride bytes: 4096

Object bytes: 2544

Role evidence: Default-backed object in data_storage_user_init at 0x100bb23c

### Watch 3 Pro / NAND / Logical NAND / dstorage / Heart-rate records

143360 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4784128, 4927488).

Type ID: 3

Relative offset: 0x10000

Configured slots: 35

Slot stride bytes: 4096

Object bytes: 2328

Role evidence: 0x100bad6c / 0x100badb6

### Watch 3 Pro / NAND / Logical NAND / dstorage / Blood-oxygen records

16384 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4927488, 4943872).

Type ID: 4

Relative offset: 0x33000

Configured slots: 8

Slot stride bytes: 2048

Object bytes: 408

Role evidence: 0x100bae00 / 0x100bae4a

### Watch 3 Pro / NAND / Logical NAND / dstorage / Step records

16384 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4943872, 4960256).

Type ID: 5

Relative offset: 0x37000

Configured slots: 8

Slot stride bytes: 2048

Object bytes: 792

Role evidence: 0x100baf28 / 0x100baf82

### Watch 3 Pro / NAND / Logical NAND / dstorage / Sleep records

28672 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4960256, 4988928).

Type ID: 6

Relative offset: 0x3b000

Configured slots: 14

Slot stride bytes: 2048

Object bytes: 848

Role evidence: Sleep-header writer 0x100b9818; type 6 buffer 0x380139d8

### Watch 3 Pro / NAND / Logical NAND / dstorage / Motion records

65536 bytes. Stock motion_write record area. Complete field schema and whether individual values represent samples or summaries remain unclassified. Reserved slots, not measured used/free bytes.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [4988928, 5054464).

Type ID: 7

Relative offset: 0x42000

Configured slots: 16

Slot stride bytes: 4096

Object bytes: 232

Role evidence: motion_write at 0x100bb528; type 7 store at 0x100bb5f4, buffer 0x380134c0

### Watch 3 Pro / NAND / Logical NAND / dstorage / Exercise heart-rate records

249856 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [5054464, 5304320).

Type ID: 8

Relative offset: 0x52000

Configured slots: 122

Slot stride bytes: 2048

Object bytes: 2024

Role evidence: 0x100b96e8 / 0x100b973a

### Watch 3 Pro / NAND / Logical NAND / dstorage / GPS records

372736 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [5304320, 5677056).

Type ID: 9

Relative offset: 0x8f000

Configured slots: 182

Slot stride bytes: 2048

Object bytes: 2024

Role evidence: 0x100b8900 / 0x100b895a

### Watch 3 Pro / NAND / Logical NAND / dstorage / Stress records

16384 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [5677056, 5693440).

Type ID: 10

Relative offset: 0xea000

Configured slots: 8

Slot stride bytes: 2048

Object bytes: 408

Role evidence: 0x100bae94 / 0x100baede

### Watch 3 Pro / NAND / Logical NAND / dstorage / Step-delta records

16384 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [5693440, 5709824).

Type ID: 11

Relative offset: 0xee000

Configured slots: 8

Slot stride bytes: 2048

Object bytes: 792

Role evidence: 0x100bafd4 / 0x100bb02e

### Watch 3 Pro / NAND / Logical NAND / dstorage / Schedule records

860160 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [5709824, 6569984).

Type ID: 12

Relative offset: 0xf2000

Configured slots: 420

Slot stride bytes: 2048

Object bytes: 1072

Role evidence: 0x100b93f0 / 0x100b9466

### Watch 3 Pro / NAND / Logical NAND / dstorage / Tracking records

65536 bytes. Reserved slots, not measured used/free bytes. Full binary field schema is not decoded.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [6569984, 6635520).

Type ID: 13

Relative offset: 0x1c4000

Configured slots: 16

Slot stride bytes: 4096

Object bytes: 2424

Role evidence: 0x100b8858 / 0x100b88bc

### Watch 3 Pro / NAND / Logical NAND / dstorage / AI coach course records

49152 bytes. Stock AI-coach course object area. This is separate from the useropus ai_rec.opus voice file on /NAND2:. Full fields and phone-side behavior are not established; slots are reservations, not live usage.

Verification: Stock 1.0.1.77 descriptor and partition bounds checked.

Range: nand-logical [6635520, 6684672).

Type ID: 14

Relative offset: 0x1d4000

Configured slots: 96

Slot stride bytes: 512

Object bytes: 224

Role evidence: ai_coach_course_write at 0x100b9358; type 14 store at 0x100b93ac, buffer 0x38011650

### Watch 3 Pro / NAND / Logical NAND / dstorage / Outside configured record areas

131072 bytes. Outside the 15-entry table. Not verified free or safe to reuse.

Verification: Unspecified.

Range: nand-logical [6684672, 6815744).

### Watch 3 Pro / NAND / Logical NAND / font

7340032 bytes. SDFS archive containing sans36.font and emoji28.font. Additional UI fonts are stored in other resource partitions.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [6815744, 14155776).

### Watch 3 Pro / NAND / Logical NAND / font / fonts.bin

6249984 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [6815744, 13065728).

Stock image SHA-256: ce534d86ef3328b169289490f142c96bd56c5a799e5ebdd0ea085305f657159b

### Watch 3 Pro / NAND / Logical NAND / font / fonts.bin / sans36.font

6105804 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [6815872, 12921676).

### Watch 3 Pro / NAND / Logical NAND / font / fonts.bin / emoji28.font

143964 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [12921728, 13065692).

### Watch 3 Pro / NAND / Logical NAND / font / fonts.bin / Stock archive tables and padding

216 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / font / Outside supplied stock image

1090048 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_d

19922944 bytes. SDFS archive containing seven stock .wfc files. Downloaded faces are separate from these built-in resources.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [14155776, 34078720).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin

2478272 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [14155776, 16634048).

Stock image SHA-256: bdba35946bed3dfed5de77a87b83931b0f7b604c0e23343cba7824389e234766

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local824.wfc

139793 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [14156032, 14295825).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local823.wfc

158626 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [14295872, 14454498).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local822.wfc

1590607 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [14454528, 16045135).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local821.wfc

87905 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [16045184, 16133089).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local276.wfc

143067 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [16133120, 16276187).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local275.wfc

119721 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [16276224, 16395945).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / local274.wfc

238051 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [16395968, 16634019).

### Watch 3 Pro / NAND / Logical NAND / res_d / res_d.bin / Stock archive tables and padding

502 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_d / Outside supplied stock image

17444672 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_a

16777216 bytes. SDFS archive supplied as res.bin: UI styles, graphics, language strings and many display fonts.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [34078720, 50855936).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin

16080192 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [34078720, 50158912).

Stock image SHA-256: c2e29406e424fe8df29f89d2ca34d37f3cd46aa7e6e9f1d5d8b158625e8e9336

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num88e.font

15504 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34081920, 34097424).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num80m.font

14964 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34097472, 34112436).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num74m.font

12812 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34112448, 34125260).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num74b.font

8484 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34125312, 34133796).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num72el.font

10636 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34133824, 34144460).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num72e.font

10636 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34144512, 34155148).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num70m.font

11672 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34155200, 34166872).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num64el.font

8416 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34166912, 34175328).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num58m.font

8012 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34175360, 34183372).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num56m.font

7628 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34183424, 34191052).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num56el.font

6612 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34191104, 34197716).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num56e.font

6612 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34197760, 34204372).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num48m.font

5688 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34204416, 34210104).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num46m.font

5184 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34210112, 34215296).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num44m.font

4676 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34215296, 34219972).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num42m.font

4240 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34220032, 34224272).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num40m.font

3904 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34224320, 34228224).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num38m.font

3564 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34228224, 34231788).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num36r.font

3244 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34231808, 34235052).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num36m.font

4084 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34235072, 34239156).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num36l.font

2984 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34239168, 34242152).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num34m.font

3316 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34242176, 34245492).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num32m.font

3456 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34245504, 34248960).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num28m.font

2660 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34248960, 34251620).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num26m.font

2020 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34251648, 34253668).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num24r.font

1608 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34253696, 34255304).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num24m.font

1656 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34255360, 34257016).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num20m.font

1148 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34257024, 34258172).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / num18m.font

996 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34258176, 34259172).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm88n57.font

24996 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34259200, 34284196).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm72n57.font

16800 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34284224, 34301024).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm72n.font

16936 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34301056, 34317992).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm56n57.font

10400 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34318016, 34328416).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm48n57.font

7816 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34328448, 34336264).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm48n.font

7792 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34336320, 34344112).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm40n57.font

5244 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34344128, 34349372).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm36n.font

3760 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34349376, 34353136).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm32n57.font

3656 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34353152, 34356808).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm120nb.font

34468 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34356864, 34391332).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / nm104n.font

34340 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34391360, 34425700).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / n44n573.font

6636 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34425728, 34432364).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / mark2.bin

3391 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34432384, 34435775).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / lock.bin

5296 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34435776, 34441072).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font934.font

47424 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34441088, 34488512).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font64r.font

26356 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34488512, 34514868).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font48r.font

18056 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34514880, 34532936).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font48n.font

18996 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34532992, 34551988).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font48m.font

48896 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34552000, 34600896).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font44m.font

27100 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34600896, 34627996).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font44l.font

15544 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34628032, 34643576).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font40r.font

13844 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34643584, 34657428).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font40m.font

21944 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34657472, 34679416).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font38r.font

13120 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34679424, 34692544).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font38m.font

13232 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34692544, 34705776).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font36r.font

381160 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [34705792, 35086952).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font36n.font

13284 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35086976, 35100260).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font36m.font

665924 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35100288, 35766212).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font36l.font

11284 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35766272, 35777556).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font34r.font

11440 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35777600, 35789040).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font34m.font

11596 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35789056, 35800652).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font32r.font

60924 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35800704, 35861628).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font32l.font

9640 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35861632, 35871272).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font30r.font

9492 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35871296, 35880788).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font28r.font

20552 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35880832, 35901384).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font28m.font

126236 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [35901440, 36027676).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font26r.font

7824 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36027712, 36035536).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font24r.font

11168 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36035584, 36046752).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font24m.font

28192 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36046784, 36074976).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font24l.font

6152 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36075008, 36081160).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font20r.font

5036 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36081216, 36086252).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / font18m.font

6924 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36086272, 36093196).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / fnt56el.font

20184 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36093248, 36113432).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.zht

38283 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36113472, 36151755).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.zhc

38965 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36151808, 36190773).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.vi

50832 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36190784, 36241616).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.tr

44795 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36241664, 36286459).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.th

83778 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36286464, 36370242).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.sty

256900 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36370304, 36627204).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.sk

45423 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36627264, 36672687).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.ru

67268 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36672704, 36739972).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.ro

47306 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36740032, 36787338).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.res

12548880 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [36787392, 49336272).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.pt

46203 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49336320, 49382523).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.pl

46025 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49382528, 49428553).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.ko

45287 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49428608, 49473895).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.ja

50955 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49473920, 49524875).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.it

46776 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49524928, 49571704).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.in

76800 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49571712, 49648512).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.id

44255 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49648512, 49692767).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.he

52286 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49692800, 49745086).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.fr

48634 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49745088, 49793722).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.fil

46652 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49793728, 49840380).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.es

47037 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49840384, 49887421).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.eng

41292 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49887424, 49928716).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.de

46607 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49928768, 49975375).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.cz

45099 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [49975424, 50020523).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.bg

64800 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [50020544, 50085344).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / bt_watch.ar

73500 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [50085376, 50158876).

### Watch 3 Pro / NAND / Logical NAND / res_a / res.bin / Stock archive tables and padding

6083 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_a / Outside supplied stock image

697024 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_b

1048576 bytes. SDFS archive containing gnss.patch and font32m.font. This WP3 role differs from the incomplete WP2 res_b reference.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [50855936, 51904512).

### Watch 3 Pro / NAND / Logical NAND / res_b / res_b.bin

782080 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [50855936, 51638016).

Stock image SHA-256: 4d7bb0063d99369c9167c6d81b3f60abfeb2188f27c455cd4e24681246dbab0d

### Watch 3 Pro / NAND / Logical NAND / res_b / res_b.bin / gnss.patch

329050 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [50856064, 51185114).

### Watch 3 Pro / NAND / Logical NAND / res_b / res_b.bin / font32m.font

452856 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [51185152, 51638008).

### Watch 3 Pro / NAND / Logical NAND / res_b / res_b.bin / Stock archive tables and padding

174 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_b / Outside supplied stock image

266496 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_e

48234496 bytes. SDFS archive with 19 .ajs exercise clips. These are exercise guidance assets, not installed watch faces.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [51904512, 100139008).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin

46982016 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nand-logical [51904512, 98886528).

Stock image SHA-256: dcdd075fce97e4b7f6817a678fbd7e973096b1889b968cbda4c93438f752d974

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 9.ajs

3783521 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [51905152, 55688673).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 8.ajs

1515594 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [55688704, 57204298).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 7.ajs

1518372 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [57204352, 58722724).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 6.ajs

2519928 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [58722752, 61242680).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 5.ajs

2247974 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [61242688, 63490662).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 4.ajs

2260747 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [63490688, 65751435).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 3.ajs

2144002 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [65751488, 67895490).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 2.ajs

1610324 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [67895552, 69505876).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 19.ajs

2357535 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [69505920, 71863455).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 18.ajs

3342272 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [71863488, 75205760).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 17.ajs

3272455 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [75205760, 78478215).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 16.ajs

4782183 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [78478272, 83260455).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 15.ajs

2750275 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [83260480, 86010755).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 14.ajs

2668896 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [86010816, 88679712).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 13.ajs

2363605 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [88679744, 91043349).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 12.ajs

2508998 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [91043392, 93552390).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 11.ajs

1483276 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [93552448, 95035724).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 10.ajs

2259683 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [95035776, 97295459).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / 1.ajs

1590997 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nand-logical [97295488, 98886485).

### Watch 3 Pro / NAND / Logical NAND / res_e / res_e.bin / Stock archive tables and padding

1379 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_e / Outside supplied stock image

1252480 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_f

114819072 bytes. Stock voice-recording volume: single-table FAT16 with 4 KiB clusters, mounted at /NAND2:. The recorder creates files under /NAND2:/recording and reads/writes its manage.info index. The useropus service also uses /NAND2:/ai_rec.opus. This is separate from the app/loader /NAND: volume. The map shows formatted capacity, not an empty volume or measured free space; personal recordings and captured usage totals are excluded. These verified uses do not establish exclusive ownership or safe reuse by apps.

Verification: Physical-device FAT16 geometry and recording-directory structure; stock 1.0.1.77 disk, mount and recorder code traced.

Range: nand-logical [100139008, 214958080).

Filesystem: FAT16

FAT copies: 1 (no redundant table)

Sector bytes: 512

Cluster bytes: 4096

Clusters: 27968

Stock mount: /NAND2:

Disk binding: 0x100f5910 selects storage 2, file ID 15, and registers NAND2 via structure 0x38001f2c

Mount registration: 0x1015810c; disk/mount tables at 0x102307c4 and 0x102307e0

Recording capture: 0x100ec8e4 creates the recording directory if needed and a timestamped output stream

Recording index: 0x100ed368 reads manage.info; 0x100ed40c rewrites it

Recording free-space check: 0x100e15d4 queries /NAND2: through 0x10158214

useropus path: 0x100ec794 uses /NAND2:/ai_rec.opus

Capture corroboration: The FAT16 directory structure contains recording and manage.info; personal filenames and contents excluded

Stock application SHA-256: 815a21fc80aa39411d9911a65a6ee09be45498c5482712bf306bc7af908a9a3f

### Watch 3 Pro / NAND / Logical NAND / res_f / File-data capacity

114556928 bytes. Formatted recording-volume cluster capacity. Used/free allocation and personal recording filenames are not displayed.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_f / Filesystem metadata and volume remainder

262144 bytes.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_g

6291456 bytes. Named resource reservation. Captured bytes were erased, but the complete feature ownership, future update use and safe reuse are not established. This capture is entirely FF here. No assignment was identified in the checked FAT-disk setup, object-area table or log setup. This does not exclude indirect, optional, bootloader or OTA-driven use.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [214958080, 221249536).

### Watch 3 Pro / NAND / Logical NAND / runtimel

2097152 bytes. NAND runtime-log store, file ID 250. Stock setup opens it separately from NOR logbuf and a RAM channel. NAND reads can flush dirty log pages; the collector pauses/restores logging with explicit consent. Private logs are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [221249536, 223346688).

Log setup: 0x10159768; ID 250 at 0x101597b0

Backend setup: 0x10159984

### Watch 3 Pro / NAND / Logical NAND / big_data

2097152 bytes. Named data reservation. Captured bytes were erased; its record format and feature ownership remain unverified. It is not labelled free file storage. This capture is entirely FF here. No assignment was identified in the checked FAT-disk setup, object-area table or log setup. This does not exclude indirect, optional, bootloader or OTA-driven use.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [223346688, 225443840).

### Watch 3 Pro / NAND / Logical NAND / udisk

32505856 bytes. Single-table FAT16 filesystem with 2 KiB clusters. Live loader storage statistics cover /NAND:. App packages and loader files use this writable mount. Other FAT volumes must not be combined with its free-space figure.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [225443840, 257949696).

Filesystem: FAT16

FAT copies: 1 (no redundant table)

Sector bytes: 512

Cluster bytes: 2048

Clusters: 15744

### Watch 3 Pro / NAND / Logical NAND / udisk / File-data capacity

32243712 bytes. Formatted cluster capacity. No personal file inventory or clean-stock free-space measurement is included.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / udisk / Filesystem metadata and volume remainder

262144 bytes.

Verification: Unspecified.

### Watch 3 Pro / NAND / FTL-managed capacity (not captured)

10485760 bytes. Difference between chip main capacity and logical capacity. Physical locations, mapping records, bad blocks and pool allocation were not collected on WP3. It is not a contiguous usable tail.

Verification: Unspecified.

### Watch 3 Pro / NOR

4194304 bytes. Separate system flash. Complete raw-mapped export verified.

Verification: Unspecified.

### Watch 3 Pro / NOR / fw0_boot

4096 bytes. Primary boot reservation with an ACTHHTCA header. The normal OTA does not provide it. Its compact format must not be checked with application-only image rules; complete boot-header validation and fallback behavior remain unverified.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [0, 4096).

### Watch 3 Pro / NOR / fw0_para

4096 bytes. Primary parameter reservation containing the CRC32-protected Actions partition table (ACPT), including storage identifiers, offsets, sizes and file IDs.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4096, 8192).

### Watch 3 Pro / NOR / fw1_boot

4096 bytes. Second boot-code reservation in the partition table. Erased captured bytes do not establish that it is unnecessary or safe to reuse. This capture is entirely FF here; boot selection and fallback semantics remain unverified.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [8192, 12288).

### Watch 3 Pro / NOR / fw1_para

4096 bytes. Second parameter reservation. Its name and table entry establish a reserved role, not a verified alternate-boot recovery path. This capture is entirely FF here; boot selection and fallback semantics remain unverified.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [12288, 16384).

### Watch 3 Pro / NOR / fw0_rec

131072 bytes. Separate recovery reservation, absent from the normal stock OTA. The captured ACTH image has a 512-byte header and 96472-byte payload; both additive checksums pass. This validates captured bytes, not physical recovery.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [16384, 147456).

Captured image: 512-byte header plus 96472-byte payload

Validation: Both sum32 checksums passed; no physical recovery test

### Watch 3 Pro / NOR / fw0_sys

3452928 bytes. Executable stock application updated by TEMP.bin. Stored image bytes, reserved capacity and runtime RAM usage are different quantities.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [147456, 3600384).

### Watch 3 Pro / NOR / reserved

409600 bytes. Named NOR reservation. No general file-storage interface or safe reuse has been established. This capture is entirely FF here. No assignment was identified in the checked FAT-disk setup, object-area table or log setup. This does not exclude indirect, optional, bootloader or OTA-driven use.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [3600384, 4009984).

### Watch 3 Pro / NOR / fw0_sdfs

65536 bytes. SDFS archive supplied as sdfs.bin: default, user and extended configuration assets plus microphone and Bluetooth configuration tables. These are stock package files, not current personal settings.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4009984, 4075520).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin

24960 bytes.

Verification: Stock OTA image and SDFS checksums verified; matches capture.

Range: nor-physical [4009984, 4034944).

Stock image SHA-256: e34426d2573a57825b8e7fd56fad5044a4b856b64c66c4977e06f8a0a599ef77

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / usrcfg.bin

16 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4010304, 4010320).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / sdfs.txt

10 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4010368, 4010378).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / extcfg.bin

16 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4010432, 4010448).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / defcfg.bin

205 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4010496, 4010701).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / cfg_mic.bin

528 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4010752, 4011280).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / bt_rf.bin

2896 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4011328, 4014224).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / bt_pth.bin

15384 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4014272, 4029656).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / bttbl.bin

3306 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4029696, 4033002).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / alcfg.bin

1860 bytes.

Verification: Stock SDFS file checksum valid; matches captured resource image.

Range: nor-physical [4033024, 4034884).

### Watch 3 Pro / NOR / fw0_sdfs / sdfs.bin / Stock archive tables and padding

739 bytes. Archive structure, not writable file space.

Verification: Unspecified.

### Watch 3 Pro / NOR / fw0_sdfs / Outside supplied stock image

40576 bytes. Partition headroom with unverified stock-state contents; not filesystem free space.

Verification: Unspecified.

### Watch 3 Pro / NOR / nvram_fa

4096 bytes. Distinct NVRAM store, not a proven redundant copy. Stock setup selects file ID 6 separately from the other factory region and user region. Complete keys, reset rules and override precedence remain unclassified; personal values are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4075520, 4079616).

Stock setup: 0x1011edb8 selects IDs 6, 8 and 7 into separate contexts

Context: 0x38002378

### Watch 3 Pro / NOR / nvram_fa

8192 bytes. Distinct NVRAM store, not a proven redundant copy. Stock setup selects file ID 7 separately from the other factory region and user region. Complete keys, reset rules and override precedence remain unclassified; personal values are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4079616, 4087808).

Stock setup: 0x1011edb8 selects IDs 6, 8 and 7 into separate contexts

Context: 0x380023b0

### Watch 3 Pro / NOR / nvram_us

8192 bytes. User NVRAM store, selected by file ID 8 separately from the factory and factory-writable stores. This key/value layer is separate from FAT files and dstorage records. Personal values are excluded; complete key schemas and reset rules remain unclassified.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4087808, 4096000).

Stock setup: 0x1011edb8; ID 8 at 0x1011edcc

Context: 0x380023e8

### Watch 3 Pro / NOR / logbuf

16384 bytes. NOR store, file ID 251. A gated startup path copies 16 KiB from SRAM into it as a panic-log snapshot. The log subsystem also opens it as a backend. It is separate from NAND runtimel and the crash store; private log contents are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4096000, 4112384).

Snapshot setup: 0x101598d8; ID 251 lookup at 0x101598f8

RAM copy: 0x10159920-0x10159956; 16384 bytes from 0x30011900

Log setup: 0x10159768 opens IDs 251 and 250 separately

### Watch 3 Pro / NOR / coredump

81920 bytes. Crash store, file ID 253, separate from runtime logs. It may contain process memory and personal information. Complete dump-field decoding and physical recovery behavior are not established.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4112384, 4194304).

Stock setup: 0x10115ba0; ID 253 at 0x10115bbe
