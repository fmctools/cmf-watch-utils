import struct

from fwkit import aota, sdfs

from .profile import digest


def sdfs_files(blob, names=False):
    if len(blob) < 32 or blob[:8] != b"sdfs.bin":
        raise ValueError("Not SDFS")
    count, total = struct.unpack_from("<II", blob, 12)
    table_end = 32 + count * 32
    if count > 65536 or not table_end <= total <= len(blob):
        raise ValueError("Invalid SDFS table or image bounds")
    table_valid = aota.sum32(blob[32:table_end]) == struct.unpack_from("<I", blob, 24)[0]
    if not table_valid:
        raise ValueError("SDFS file-table checksum mismatch")
    entries = sorted(sdfs.parse(blob[:total]), key=lambda entry: entry.off)
    end = table_end
    files = []
    seen = set()
    for index, entry in enumerate(entries):
        if not entry.name or entry.name in seen or entry.off < end or entry.off + entry.size > total:
            raise ValueError("Invalid or overlapping SDFS file")
        seen.add(entry.name)
        end = entry.off + entry.size
        if entry.size:
            extension = entry.name.rsplit(".", 1)[-1].lower() if "." in entry.name else ""
            kind = {"font":"fonts", "wfc":"faces", "wfdl":"faces", "ajs":"animations"}.get(extension, "resources")
            data = blob[entry.off:entry.off + entry.size]
            files.append({"name": entry.name if names else f"File {index + 1:04d}",
                          "bytes": entry.size, "offset": entry.off, "kind": kind,
                          "checksumValid": sdfs.verify(blob, entry), "sha256": digest(data)})
    body_valid = aota.sum32(blob[table_end:total]) == struct.unpack_from("<I", blob, 28)[0]
    return files, total, body_valid


def fat16(blob):
    if len(blob) < 512 or blob[510:512] != b"\x55\xaa":
        raise ValueError("Missing FAT boot signature")
    sector = struct.unpack_from("<H", blob, 11)[0]
    spc = blob[13]
    reserved = struct.unpack_from("<H", blob, 14)[0]
    copies = blob[16]
    root_entries = struct.unpack_from("<H", blob, 17)[0]
    total = struct.unpack_from("<H", blob, 19)[0] or struct.unpack_from("<I", blob, 32)[0]
    fat_sectors = struct.unpack_from("<H", blob, 22)[0]
    if (sector != 512 or not spc or spc > 128 or spc & (spc - 1) or not reserved or
            copies not in (1, 2) or not root_entries or not fat_sectors or total * sector > len(blob)):
        raise ValueError("Invalid FAT16 geometry")
    root_start = reserved + copies * fat_sectors
    data_start = root_start + (root_entries * 32 + sector - 1) // sector
    clusters = (total - data_start) // spc
    if not 4085 <= clusters < 65525 or (clusters + 2) * 2 > fat_sectors * sector:
        raise ValueError("Invalid FAT16 cluster count")
    first = blob[reserved * sector:(reserved + fat_sectors) * sector]
    second = blob[(reserved + fat_sectors) * sector:(reserved + 2 * fat_sectors) * sector]
    if copies == 2 and first != second:
        raise ValueError("FAT copies differ; no reliable free-space figure")
    entries = struct.unpack_from(f"<{clusters + 2}H", first)
    if entries[0] < 0xfff0 or entries[1] < 0xfff8:
        raise ValueError("Invalid FAT16 reserved entries")
    usable = entries[2:]
    if any(value not in (0, 0xfff7) and value < 0xfff8 and not 2 <= value < clusters + 2 for value in usable):
        raise ValueError("Invalid FAT16 cluster link")
    cluster_bytes = sector * spc
    return {"sectorBytes": sector, "clusterBytes": cluster_bytes, "clusters": clusters,
            "fatCopies": copies,
            "dataStart": data_start * sector, "rootStart": root_start * sector,
            "rootBytes": root_entries * 32, "entries": entries,
            "freeBytes": usable.count(0) * cluster_bytes,
            "badBytes": usable.count(0xfff7) * cluster_bytes,
            "dataBytes": clusters * cluster_bytes}


def fat_files(blob, geometry, names=False):
    fat = geometry["entries"]
    used = set()
    count = 0

    def chain(first):
        result = []
        while first < 0xfff8:
            if not 2 <= first < len(fat) or first in used or fat[first] in (0, 0xfff7):
                raise ValueError("Cyclic, cross-linked or invalid FAT directory/file")
            used.add(first)
            result.append(first)
            first = fat[first]
        return result

    def content(clusters):
        size = geometry["clusterBytes"]
        return b"".join(blob[geometry["dataStart"] + (index - 2) * size:
                             geometry["dataStart"] + (index - 1) * size] for index in clusters)

    def short_checksum(name):
        value = 0
        for byte in name:
            value = (((value & 1) << 7) + (value >> 1) + byte) & 255
        return value

    def directory(data, depth):
        nonlocal count
        if depth > 32:
            raise ValueError("FAT directory nesting is too deep")
        nodes = []
        long = []
        for offset in range(0, len(data) - 31, 32):
            entry = data[offset:offset + 32]
            if entry[0] == 0:
                break
            if entry[0] == 0xe5:
                long = []
                continue
            if entry[11] == 0x0f:
                long.append(entry)
                continue
            name = entry[:8].decode("cp437").rstrip()
            extension = entry[8:11].decode("cp437").rstrip()
            if extension:
                name += "." + extension
            if long:
                ordered = sorted(long, key=lambda item: item[0] & 31)
                numbers = [item[0] & 31 for item in ordered]
                if (numbers == list(range(1, len(ordered) + 1)) and
                        bool(long[0][0] & 64) and
                        all(item[13] == short_checksum(entry[:11]) for item in ordered)):
                    text = b"".join(item[1:11] + item[14:26] + item[28:32] for item in ordered)
                    name = text.decode("utf-16-le", errors="replace").split("\0")[0].rstrip("\uffff")
            long = []
            if name in (".", "..") or entry[11] & 8:
                continue
            count += 1
            if count > 50000:
                raise ValueError("Too many FAT entries")
            first = struct.unpack_from("<H", entry, 26)[0]
            size = struct.unpack_from("<I", entry, 28)[0]
            allocation = chain(first) if first else []
            allocated = len(allocation) * geometry["clusterBytes"]
            title = name if names else f"Entry {count:05d}"
            if entry[11] & 16:
                children = directory(content(allocation), depth + 1)
                if allocated:
                    children.append({"name": "Directory allocation", "bytes": allocated, "kind": "metadata"})
                node = {"name": title, "bytes": sum(n["bytes"] for n in children),
                        "kind": "data", "children": children}
            else:
                if size > allocated:
                    raise ValueError("FAT file length exceeds allocated chain")
                node = {"name": title, "bytes": allocated, "kind": "files",
                        "note": f"Logical file length {size} bytes; area represents allocated clusters."}
            if node["bytes"]:
                nodes.append(node)
        return nodes

    start = geometry["rootStart"]
    return directory(blob[start:start + geometry["rootBytes"]], 0)
