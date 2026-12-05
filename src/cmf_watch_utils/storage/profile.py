import hashlib
import struct
import zlib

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


def digest(data):
    return hashlib.sha256(data).hexdigest()


def partitions(data):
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
        limit = NAND_BYTES if space == "nand" else NOR_BYTES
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
    return b"".join([await shell.memory(address + offset, min(512, length - offset))
                     for offset in range(0, length, 512)])


async def check_firmware(shell):
    for address, size, expected in CODE:
        if digest(await shell.memory(address, size)) != expected:
            raise ValueError(f"Unsupported firmware code at {address:#x}; no dump was started")
    if await shell.memory(0x10000000, 8) != b"ACTHHTCA":
        raise ValueError("Missing WP2 ACTH application")
    sectors = struct.unpack("<I", await shell.memory(0x3802a1a8, 4))[0]
    if sectors * 512 != NAND_BYTES:
        raise ValueError("Unsupported NAND logical geometry")
    if struct.unpack("<I", await shell.memory(0x38002af8, 4))[0] != NOR_BYTES:
        raise ValueError("Unsupported NOR capacity")
    chip = struct.unpack("<I", await shell.memory(0x3802a1a4, 4))[0]
    if chip != 0xcd7171cd:
        raise ValueError("Unsupported NAND chip ID; this hardware needs its own verified profile")
    mapping = await shell.memory(0x40010300, 64)
    if (0x1200001f, 0) not in struct.iter_unpack("<II", mapping):
        raise ValueError("Verified raw NOR mapping is not present")
    table = await read_range(shell, 0x11800000, 744)
    entries = partitions(table)
    if (await shell.memory(RAW_NOR + 0x1000, 64) != table[:64] or
            await shell.memory(RAW_NOR + 0x24000, 64) != await shell.memory(0x10000000, 64)):
        raise ValueError("NOR mapping identity check failed")
    return {"profile": PROFILE, "firmwareCheck": "verified code regions, not a whole-application hash",
            "partitionTableSha256": digest(table), "mappingSha256": digest(mapping),
            "nandChipId": f"0x{chip:08x}", "norChipId": None,
            "norBytes": NOR_BYTES, "logicalNandBytes": NAND_BYTES,
            "physicalNandMainBytes": PHYSICAL_NAND_BYTES, "partitions": entries}
