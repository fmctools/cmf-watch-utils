from pathlib import Path

from .formats import fat16, fat_files, sdfs_files
from .profile import CODE, WP3_CODE, WP3_PROFILE, NAND_BYTES, NOR_BYTES, PHYSICAL_NAND_BYTES, PROFILE, digest, partitions, get_profile
from .identity import nand_identity
from .store import Capture, capture_lock

ROLES = {"fw0_temp": "OTA staging", "fw0_boot": "Bootloader", "fw1_boot": "Secondary boot reservation",
         "fw0_rec": "Recovery image", "fw0_sys": "Application firmware", "udisk": "Writable FAT volume",
         "res_a": "UI resources", "res_b": "Watchface/resource storage", "res_e": "Exercise animations",
         "font": "Fonts and watchface resources", "sdfs_k": "System resources",
         "runtimel": "Runtime logs", "dstorage": "Device data", "coredump": "Crash data"}


def source(path, region, selected=None):
    path = Path(path)
    active = selected or get_profile()
    size = active.nor_bytes if region == "nor" else active.nand_bytes
    metadata = None
    if path.is_dir():
        with capture_lock(path):
            capture = Capture(path)
            try:
                capture.verify_export()
                if capture.meta["region"] != region:
                    raise ValueError("Wrong capture region")
                metadata = capture.meta
                active = get_profile(metadata["profile"], metadata.get("evidence"))
                size = active.nor_bytes if region == "nor" else active.nand_bytes
                if selected is not None and metadata["profile"] != selected.name:
                    raise ValueError("Capture model does not match the selected storage profile")
                data = (path / (region + ".bin")).read_bytes()
            finally:
                capture.close()
    else:
        if region == "nand":
            active = get_profile(active.name, {"logicalNandBytes": path.stat().st_size})
            size = active.nand_bytes
        if path.stat().st_size != size:
            raise ValueError(f"Expected {size} bytes of {'raw-mapped NOR' if region == 'nor' else 'logical NAND'}")
        data = path.read_bytes()
    if len(data) != size:
        raise ValueError("Unexpected source size")
    record = {"id": "nor0" if region == "nor" else "nand0-logical", "kind": region,
              "view": "raw-mapped" if region == "nor" else "FTL logical",
              "bytes": size, "sha256": digest(data),
              "chipId": metadata["evidence"].get(region + "ChipId") if metadata else None,
              "captureStarted": metadata["started"] if metadata else None,
              "verifiedCollectorManifest": metadata is not None,
              "profile": metadata["profile"] if metadata else None,
              "logicalNandBytes": active.nand_bytes if metadata else None}
    identity = None
    if metadata and region == "nand":
        word = metadata["evidence"].get("nandChipId")
        if word is not None:
            identity = nand_identity(int(word, 16))
    record["identity"] = identity
    return data, record


def partition_node(part, blob, names, model="wp2"):
    start, size = part["offset"], part["bytes"]
    data = blob[start:start + size]
    node = {"name": part["name"], "bytes": size, "offset": start,
            "storage": "NOR" if part["space"] == "nor" else "Logical NAND",
            "kind": "firmware" if part["name"] in ("fw0_boot", "fw0_rec", "fw0_sys") else "metadata",
            "fileId": part["fileId"], "role": ROLES.get(part["name"], "Partition reservation"),
            "verification": "CRC-valid partition boundary; captured contents",
            "source": "Captured ACPT table", "note": "Captured reservation; not a factory-state measurement.",
            "evidence": {"SHA-256": digest(data)}}
    if model == "wp3":
        node["role"] = {"font": "Text and emoji fonts", "res_d": "Built-in watch faces", "res_b": "GNSS patch and UI font", "res_f": "Voice recording storage", "dstorage": "Health and device record store", "logbuf": "NOR diagnostic snapshot", "res_g": "Resource reservation", "big_data": "Data reservation"}.get(part["name"], node["role"])
    if model == "wp3" and part["name"] == "nvram_fa" and part["fileId"] in (6, 7):
        node["role"] = "Factory configuration" if part["fileId"] == 6 else "Factory writable configuration"
    if data.startswith(b"sdfs.bin"):
        try:
            files, total, body_valid = sdfs_files(data, names)
            children = []
            for item in files:
                children.append({"name": item["name"], "bytes": item["bytes"],
                                 "kind": item["kind"], "offset": start + item["offset"],
                                 "storage": node["storage"],
                                 "verification": "SDFS file checksum valid" if item["checksumValid"] else "SDFS file checksum FAILED",
                                 "evidence": {"SHA-256": item["sha256"]}})
            remainder = size - sum(item["bytes"] for item in files)
            if remainder:
                children.append({"name": "Tables, padding and other non-file bytes",
                                 "bytes": remainder, "kind": "reserved",
                                 "note": "Not a free-space measurement; may combine disjoint ranges."})
            node.update(kind="resources", children=children,
                        note=f"SDFS image length {total} bytes. Body checksum {'valid' if body_valid else 'FAILED'}.")
        except (ValueError, IndexError) as error:
            node.update(note=str(error) + "; file inventory is not trusted.", verification="SDFS structure invalid")
    elif part["name"] == "udisk" or (data[:1] in (b"\xeb", b"\xe9") and data[510:512] == b"\x55\xaa"):
        try:
            geometry = fat16(data)
            allocated = geometry["dataBytes"] - geometry["freeBytes"]
            table_check = "Single captured FAT; no redundant copy" if geometry["fatCopies"] == 1 else "Matching captured FAT copies"
            children = []
            if geometry["freeBytes"]:
                children.append({"name": "Free file-data clusters", "bytes": geometry["freeBytes"], "kind": "free",
                                 "verification": table_check, "note": "Captured free clusters, not factory free space."})
            if allocated:
                used = {"name": "Allocated file-data clusters", "bytes": allocated, "kind": "files"}
                try:
                    inventory = fat_files(data, geometry, names)
                    accounted = sum(item["bytes"] for item in inventory)
                    if accounted > allocated:
                        raise ValueError("File allocation exceeds FAT allocation")
                    if allocated > accounted:
                        inventory.append({"name": "Other allocation and bad clusters",
                                          "bytes": allocated - accounted, "kind": "metadata",
                                          "note": "Allocated clusters not attributed to the directory tree; not free."})
                    used["children"] = inventory
                except ValueError as error:
                    used["note"] = str(error) + "; individual file allocation is not shown."
                children.append(used)
            overhead = size - geometry["dataBytes"]
            if overhead:
                children.append({"name": "Filesystem metadata and volume remainder",
                                 "bytes": overhead, "kind": "metadata"})
            node.update(kind="data", children=children, note="FAT16. " + table_check + ".",
                        verification="Captured FAT16 geometry and free-cluster count",
                        evidence={**node["evidence"], "Cluster size": str(geometry["clusterBytes"]),
                                  "FAT copies": str(geometry["fatCopies"]),
                                  "Bad cluster bytes": str(geometry["badBytes"])})
        except ValueError as error:
            node.update(note=str(error), verification="Filesystem contents unverified")
    elif data.count(255) == len(data):
        node["note"] = "All captured bytes are FF. This does not establish usable or reclaimable storage."
    if model == "wp3" and part["name"] == "res_f":
        node["note"] += " Stock 1.0.1.77 maps this volume to /NAND2: for recording files and their manage.info index; useropus also uses ai_rec.opus. It is separate from the /NAND: app volume."
    return node


def analyze(nor_path, nand_path, label=None, names=False, profile=None):
    nor, nor_source = source(nor_path, "nor", get_profile(profile) if profile else None)
    def matches(checks):
        return all(digest(nor[0x24000 + address - 0x10000000:0x24000 + address - 0x10000000 + size]) == expected
                   for address, size, expected in checks)
    if profile is None:
        profile = PROFILE if matches(CODE) else WP3_PROFILE if matches(WP3_CODE) else None
    if profile is None:
        raise ValueError("NOR code does not match a supported storage profile")
    selected = get_profile(profile)
    label = label if label is not None else ("WP2 capture" if selected.model == "wp2" else "WP3 capture")
    nand, nand_source = source(nand_path, "nand", selected)
    selected = get_profile(profile, {"logicalNandBytes": len(nand), "nandChipId": nand_source["chipId"]})
    if nor_source.get("logicalNandBytes") not in (None, len(nand)):
        raise ValueError("NOR and NAND captures describe different logical capacities")
    if not label.strip() or len(label) > 120:
        raise ValueError("Device label must contain 1–120 characters")
    for address, size, expected in (CODE if selected.model == "wp2" else WP3_CODE):
        offset = 0x24000 + address - 0x10000000
        if digest(nor[offset:offset + size]) != expected:
            raise ValueError("NOR code does not match the selected storage profile")
    if nor_source["profile"] not in (None, selected.name):
        raise ValueError("NOR capture model does not match its code")
    table = nor[0x1000:0x1000 + 744]
    parts = partitions(table, selected.name, {"logicalNandBytes": len(nand), "nandChipId": nand_source["chipId"]})
    chips = {}
    for space, data in (("nor", nor), ("nand", nand)):
        children = []
        end = 0
        for part in sorted((p for p in parts if p["space"] == space), key=lambda p: p["offset"]):
            if part["offset"] > end:
                children.append({"name": f"Unpartitioned range {end:#x}", "bytes": part["offset"] - end,
                                 "offset": end, "storage": "NOR" if space == "nor" else "Logical NAND",
                                 "kind": "reserved", "note": "No ACPT partition; not verified free file space."})
            children.append(partition_node(part, data, names, selected.model))
            end = part["offset"] + part["bytes"]
        if end < len(data):
            tail = data[end:]
            children.append({"name": "Unpartitioned logical tail" if space == "nand" else "Unpartitioned NOR range",
                             "bytes": len(tail), "offset": end, "storage": "Logical NAND" if space == "nand" else "NOR",
                             "kind": "reserved", "verification": "Captured bytes and ACPT bounds",
                             "note": ("All bytes are FF. " if tail.count(255) == len(tail) else "Contains non-FF bytes. ") +
                                     "This is not verified free or reusable storage."})
        chips[space] = children
    tree = {"name": label, "bytes": selected.nor_bytes + selected.physical_nand_bytes, "kind": "data",
            "verification": "Selected storage profile and supplied capture",
            "note": "Captured storage view. Original stock research remains a separate reference.",
            "children": [
                {"name": "NAND", "bytes": selected.physical_nand_bytes, "kind": "data",
                 "note": "Main-area capacity from the selected profile; logical dump does not include physical management blocks or OOB.",
                 "children": [
                     {"name": "Logical NAND", "bytes": selected.nand_bytes, "kind": "data",
                      "note": "FTL-translated view of NAND chip 0, not an additional chip.", "children": chips["nand"]},
                     {"name": "FTL-managed capacity (not captured)", "bytes": selected.physical_nand_bytes - selected.nand_bytes,
                      "kind": "reserved", "verification": "Profile capacity difference; raw contents not acquired",
                      "note": "Disjoint physical blocks managed by the FTL; not a contiguous free tail."}]},
                {"name": "NOR", "bytes": selected.nor_bytes, "kind": "firmware",
                 "note": "Separate system NOR chip 0.", "children": chips["nor"]}]}
    identity = nand_source["identity"]
    if identity:
        tree["children"][0]["evidence"] = {
            "Manufacturer": identity["manufacturer"] or "Unknown",
            "Manufacturer ID": identity["manufacturerId"],
            "Device ID bytes": identity["deviceIdBytes"],
            "Cached driver word": identity["rawDriverWord"],
            "Device lookup": identity["matchedDevice"] or "No documented match",
            "Identification": identity["verification"]}
    if selected.experimental:
        tree["verification"] = "Experimental WP3 profile; capture-specific checks, not a factory-state reference"
        tree["children"][0]["note"] = "Profile main capacity from the chip-ID lookup; full physical capacity has not been measured."
    def count(node):
        return 1 + sum(count(child) for child in node.get("children", []))
    return {"tree": tree, "nodes": count(tree), "captured": nor_source["captureStarted"] or "Not recorded",
            "view": "Captured device storage; not stock factory usage", "loaderContext": "Local dump preview",
            "stockPackage": {"file": "Not used", "sha256": None},
            "capture": {"profile": selected.name, "model": selected.model, "title": selected.title,
                        "experimental": selected.experimental, "sources": [nor_source, nand_source],
                        "fileNamesIncluded": names, "captureIsAtomic": False,
                        "geometrySource": "Reported logical capacity and selected WP3 variant; full physical capacity unverified" if selected.experimental else "Verified WP2 profile; not inferred for other watches",
                        "sourcePairing": "Caller-supplied NOR/NAND pair; same-device origin not established"},
            "verifiedImages": [], "regionAudit": []}
