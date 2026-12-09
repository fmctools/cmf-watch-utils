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

2097152 bytes. Persistent device-data reservation used by stock data storage. The full record schema and ownership of every stored field remain unclassified; personal history is excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [4718592, 6815744).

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

114819072 bytes. Single-table FAT16 filesystem with 4 KiB clusters. Volume structure and allocation bounds are verified. Assignment of this volume to every stock feature or a supported app SDK mount is not established. Capacity is not automatically available to apps.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [100139008, 214958080).

Filesystem: FAT16

FAT copies: 1 (no redundant table)

Sector bytes: 512

Cluster bytes: 4096

Clusters: 27968

### Watch 3 Pro / NAND / Logical NAND / res_f / File-data capacity

114556928 bytes. Formatted cluster capacity. No personal file inventory or clean-stock free-space measurement is included.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_f / Filesystem metadata and volume remainder

262144 bytes.

Verification: Unspecified.

### Watch 3 Pro / NAND / Logical NAND / res_g

6291456 bytes. Named resource reservation. Captured bytes were erased, but the complete feature ownership, future update use and safe reuse are not established.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [214958080, 221249536).

### Watch 3 Pro / NAND / Logical NAND / runtimel

2097152 bytes. Persistent runtime diagnostic-log reservation. NAND reads can flush already-dirty log pages; the collector pauses and restores runtime logging with explicit consent.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nand-logical [221249536, 223346688).

### Watch 3 Pro / NAND / Logical NAND / big_data

2097152 bytes. Named data reservation. Captured bytes were erased; its record format and feature ownership remain unverified. It is not labelled free file storage.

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

4096 bytes. Primary boot-code reservation. The normal OTA package does not provide this bootloader; its physical recovery behavior is not established by the logical dump.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [0, 4096).

### Watch 3 Pro / NOR / fw0_para

4096 bytes. Primary parameter reservation containing the CRC32-protected Actions partition table (ACPT), including storage identifiers, offsets, sizes and file IDs.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4096, 8192).

### Watch 3 Pro / NOR / fw1_boot

4096 bytes. Second boot-code reservation in the partition table. Erased captured bytes do not establish that it is unnecessary or safe to reuse.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [8192, 12288).

### Watch 3 Pro / NOR / fw1_para

4096 bytes. Second parameter reservation. Its name and table entry establish a reserved role, not a verified alternate-boot recovery path.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [12288, 16384).

### Watch 3 Pro / NOR / fw0_rec

131072 bytes. Recovery-code reservation. It is separate from the normal application and is not supplied by this stock OTA package. Recovery on physical hardware is not proven by dump validation.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [16384, 147456).

### Watch 3 Pro / NOR / fw0_sys

3452928 bytes. Executable stock application updated by TEMP.bin. Stored image bytes, reserved capacity and runtime RAM usage are different quantities.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [147456, 3600384).

### Watch 3 Pro / NOR / reserved

409600 bytes. Named NOR reservation. No general file-storage interface or safe reuse has been established.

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

4096 bytes. Factory configuration reservation. Two entries share this label but have different offsets and file IDs. The complete record schema and redundancy rules are not established.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4075520, 4079616).

### Watch 3 Pro / NOR / nvram_fa

8192 bytes. Factory configuration reservation. Two entries share this label but have different offsets and file IDs. The complete record schema and redundancy rules are not established.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4079616, 4087808).

### Watch 3 Pro / NOR / nvram_us

8192 bytes. Persistent user-settings reservation. Individual records and secrets are excluded from this reference.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4087808, 4096000).

### Watch 3 Pro / NOR / logbuf

16384 bytes. Diagnostic log-buffer reservation. Internal record values are excluded.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4096000, 4112384).

### Watch 3 Pro / NOR / coredump

81920 bytes. Reserved crash-dump storage. It may hold memory from a failed run and must be treated as potentially private.

Verification: CRC-valid physical-device ACPT boundary; role evidence stated separately.

Range: nor-physical [4112384, 4194304).
