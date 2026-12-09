from dataclasses import dataclass, replace
import hashlib
import struct
import zlib

from .identity import nand_identity

PROFILE = "wp2-1.0.0.73"
PAGE = 2048
NOR_BYTES = 4 * 1024 * 1024
NAND_BYTES = 123 * 1024 * 1024
PHYSICAL_NAND_BYTES = 128 * 1024 * 1024
RAW_NOR = 0x12000000
CACHE_ITEMS = (0x38025534, 0x38025d3c)
CODE = (
    (0x10000200, 16, "f7a7e6ad6b90d1f362c172416b26a1e58862a817ac98323aa6cfabe0232c5668"),
    (0x1011fd84, 80, "8e5dd0536c033317e5247c5738fedc46f8cee7c9332b726d9de1b5dee64dc575"),
    (0x1011fcb4, 108, "8ccdf5575d200a9e9d9597d2ff5acc3faad5cb322cb5905dc1f91a1a2f53495b"),
    (0x101bfcf8, 48, "684e678305fa944aad174abab19b5431154de19dfbfba46b6fe5b2f94d554971"),
    (0x1014d3a8, 40, "c6b47150c0ddd23c412f50479d401a282d9adc6aabe83bfb551e37c7b7d54f52"),
    (0x101ce91c, 12, "68fe9b3c768b0ff68f49a183f5d0d84003fd91b6a868457644bcd67883039d38"),
)

WP3_PROFILE = "wp3-1.0.1.77"
WP3_CODE = (
    (0x10000200, 16, "ca3b428a86a6ce3b1a76db40def2f0b786412d9a2e566b8bb13e4583b6725e58"),
    (0x100f50dc, 184, "bbc2724eedbd2ce11cf3beff9276efccb7ae88cdfd8881efc0b4f2f945e5aaca"),
    (0x10130a1c, 108, "a87e384b29795d353321c5515e478ad3cd499baf8d3e0aa4c037b160fd9cfe96"),
    (0x10130aec, 80, "963f966f4a88c4e3ec5d9883c6d505970239221b238f268f074cb70adc85c73b"),
    (0x101de632, 48, "f56e9f7f1d5aeed04bcfd4d29baaa789f9014166c83f8461eba0fb11ad632787"),
    (0x1011a750, 80, "9db95f0c6a235781c615acab24be4f79f246814d72020a5bbbffb2463e276a77"),
    (0x101598ac, 40, "f6dfb537d8830228d39f2a69a5276d3431929bbae617f99c08ddd9d0fbad0890"),
    (0x101ee704, 14, "d82fe830b4cfea8018316c153a12bf285fd0ce473b07e9619916ae5fefe99da4"),
    (0x10201668, 24, "3f32033598f3a917ff02fb0a8026409ef376101d5372c49f4daa5f4dc4f8e617"),
    (0x1022f66c, 16, "593d9a4caf296473892a9b07645df77c75e8a2aaeaa3352d41c1fd2dede9de0b"),
    (0x1004439e, 12, "f0cc00fa4f8795fd200a554f8f66864201d4c777a4a4283854f3301b08f9e737"),
    (0x101c6eac, 20, "664a9974a8984b52e32b9565a5f42e964b385897164cee5594fb22226d97ba44"),
    (0x100444a4, 20, "d476478a5c3057d95ab5ba3755dbe16d1de11ce309feb198b37f9f42c50d78b7"),
)


@dataclass(frozen=True)
class StorageProfile:
    name: str
    model: str
    title: str
    advertisement: str
    chip_address: int
    sector_address: int
    cache_items: tuple[int, int]
    logger_pointer: int
    logger_flag_offset: int
    chip_ids: tuple[int, ...]
    compatibility_word: int | None
    experimental: bool = False
    nor_bytes: int = NOR_BYTES
    nand_bytes: int = NAND_BYTES
    physical_nand_bytes: int = PHYSICAL_NAND_BYTES
    raw_nor: int = RAW_NOR


PROFILES = {
    PROFILE: StorageProfile(PROFILE, "wp2", "Watch Pro 2", "CMF Watch Pro 2",
                            0x3802a1a4, 0x3802a1a8, CACHE_ITEMS, 0x38038edc, 0x14,
                            (0xcd7171cd,), 0x38002af8),
    WP3_PROFILE: StorageProfile(WP3_PROFILE, "wp3", "Watch 3 Pro", "CMF Watch 3 Pro",
                               0x38043d00, 0x38043d04, (0x3803f084, 0x3803f88c),
                               0x380522a4, 0x28, (0x0021aaef,), None, True),
}


def get_profile(name=PROFILE, evidence=None):
    try:
        selected = PROFILES[name]
    except KeyError:
        raise ValueError("Unsupported storage profile") from None
    if evidence is None:
        return selected
    if not isinstance(evidence, dict):
        raise ValueError("Invalid storage evidence")
    logical = evidence.get("logicalNandBytes", selected.nand_bytes)
    if type(logical) is not int or logical <= 0:
        raise ValueError("Invalid NAND logical geometry")
    chip = evidence.get("nandChipId")
    if (name == WP3_PROFILE and logical == 246 * 1048576 and
            chip in (None, "0x3200320b")):
        return replace(selected, nand_bytes=246 * 1048576,
                       physical_nand_bytes=256 * 1048576, chip_ids=(0x3200320b,))
    if logical != selected.nand_bytes:
        raise ValueError("Unsupported NAND logical geometry or chip/geometry combination")
    return selected


def code_checks(name=PROFILE):
    get_profile(name)
    return CODE if name == PROFILE else WP3_CODE


def digest(data):
    return hashlib.sha256(data).hexdigest()


def partitions(data, profile=PROFILE, evidence=None):
    selected = get_profile(profile, evidence)
    if len(data) < 16 or data[:4] != b"ACPT":
        raise ValueError("Missing ACPT partition table")
    major, minor, size, count, entry_size = struct.unpack_from("<BBHHH", data, 4)
    if ((major, minor, entry_size) != (1, 1, 24) or size != 744 or
            len(data) < size or not 0 < count <= 30 or 16 + count * 24 > size - 4):
        raise ValueError("Unsupported ACPT layout")
    if zlib.crc32(data[:size - 4]) != struct.unpack_from("<I", data, size - 4)[0]:
        raise ValueError("ACPT checksum mismatch")
    result = []
    for index in range(count):
        name, kind, file_id, flags, reserved, start, length, file_start = struct.unpack_from(
            "<8sBBBBIII", data, 16 + index * 24)
        name = name.split(b"\0")[0].decode("ascii")
        space = "nand" if flags & 32 else "nor"
        limit = selected.nand_bytes if space == "nand" else selected.nor_bytes
        if (reserved or flags not in (0, 1, 15, 32) or not name or not length or
                start + length > limit or file_start != start):
            raise ValueError("Invalid ACPT partition bounds or flags")
        result.append(dict(name=name,kind=kind,fileId=file_id,space=space,
                           offset=start,bytes=length))
    for space in ("nand", "nor"):
        end = 0
        for item in sorted((p for p in result if p["space"] == space), key=lambda p: p["offset"]):
            if item["offset"] < end:
                raise ValueError("Overlapping ACPT partitions")
            end = item["offset"] + item["bytes"]
    return result


async def read_range(shell, address, length):
    aligned = address & ~3
    skip = address - aligned
    size = (length + skip + 3) & ~3
    data = b"".join([await shell.memory(aligned + offset, min(512, size - offset))
                     for offset in range(0, size, 512)])
    return data[skip:skip + length]


async def check_firmware(shell, profile=PROFILE, require_supported_chip=True):
    selected = get_profile(profile)
    for address, size, expected in code_checks(profile):
        if digest(await read_range(shell, address, size)) != expected:
            raise ValueError(f"Unsupported firmware code at {address:#x}; no dump was started")
    if await shell.memory(0x10000000, 8) != b"ACTHHTCA":
        raise ValueError("Missing stock ACTH application")
    sectors = struct.unpack("<I", await shell.memory(selected.sector_address, 4))[0]
    chip = struct.unpack("<I", await shell.memory(selected.chip_address, 4))[0]
    identity = nand_identity(chip)
    geometry = {"nandChipId": f"0x{chip:08x}", "logicalNandBytes": sectors * 512}
    try:
        selected = get_profile(profile, geometry)
        geometry_supported = True
    except ValueError:
        geometry_supported = False
    supported_chip = chip in selected.chip_ids
    if not geometry_supported:
        if require_supported_chip:
            raise ValueError("Unsupported NAND logical geometry")
        return {"profile": selected.name, "firmwareCheck": "verified code regions, not a whole-application hash",
                "nandChipId": f"0x{chip:08x}", "nandIdentity": identity,
                "logicalSectorCount": sectors, "logicalNandBytes": sectors * 512,
                "captureSupported": False, "captureBlockingReason": "Logical geometry differs from the checked profile",
                "profileValidation": "Identification only; mapping and partition bounds not checked"}
    if selected.compatibility_word is not None and struct.unpack("<I", await shell.memory(selected.compatibility_word, 4))[0] != 0x400000:
        raise ValueError("Unexpected firmware storage compatibility word")
    if require_supported_chip and not supported_chip:
        raise ValueError(f"Unsupported NAND chip ID {chip:#010x} ({identity['manufacturer'] or 'unknown manufacturer'}); this hardware needs its own verified profile")
    mapping = await shell.memory(0x40010300, 64)
    if (selected.raw_nor | 0x1f, 0) not in struct.iter_unpack("<II", mapping):
        raise ValueError("Verified raw NOR mapping is not present")
    table = await read_range(shell, 0x11800000, 744)
    entries = partitions(table, profile, geometry)
    if (await shell.memory(selected.raw_nor + 0x1000, 64) != table[:64] or
            await shell.memory(selected.raw_nor + 0x24000, 64) != await shell.memory(0x10000000, 64)):
        raise ValueError("NOR mapping identity check failed")
    shell.profile = selected
    if selected.name == WP3_PROFILE and hasattr(shell, "sync_log_queue"):
        await shell.sync_log_queue()
    return {"profile": selected.name, "firmwareCheck": "verified code regions, not a whole-application hash",
            "partitionTableSha256": digest(table), "mappingSha256": digest(mapping),
            "nandChipId": f"0x{chip:08x}", "norChipId": None,
            "norBytes": selected.nor_bytes, "logicalNandBytes": selected.nand_bytes,
            "physicalNandMainBytes": selected.physical_nand_bytes, "partitions": entries,
            "nandIdentity": nand_identity(chip), "captureSupported": supported_chip,
            "profileValidation": "Stock firmware and QEMU; full physical XTX logical-NAND/NOR capture verified" if selected.experimental else "Bounded physical WP2 reads"}
