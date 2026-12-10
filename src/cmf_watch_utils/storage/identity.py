import struct

FORESEE_SOURCE = "https://linux.googlesource.com/linux/kernel/git/torvalds/linux/+/1b49e363252632d0493546511a41a65ed1a6fbbb/drivers/mtd/nand/spi/foresee.c"
XTX_SOURCE = "https://github.com/torvalds/linux/blob/master/drivers/mtd/nand/spi/xtx.c"
WINBOND_SOURCE = "https://github.com/torvalds/linux/blob/master/drivers/mtd/nand/spi/winbond.c"


def nand_identity(word):
    if not isinstance(word, int) or not 0 <= word <= 0xffffffff:
        raise ValueError("Expected a 32-bit cached NAND ID")
    raw = struct.pack("<I", word)
    vendor, source = {0xcd: ("FORESEE", FORESEE_SOURCE),
                      0xef: ("Winbond", WINBOND_SOURCE),
                      0x0b: ("XTX", XTX_SOURCE)}.get(raw[0], (None, None))
    model = {b"\xcd\x71\x71": "F35SQA001G",
             b"\xef\xaa\x21": "W25N01GV"}.get(raw[:3])
    if raw[:2] == b"\x0b\x32":
        model = "XT26G02D"
    verification = ("Cached driver ID and documented ID lookup; package marking not inspected" if model else
                    "Manufacturer ID matched; device ID unrecognized; package marking not inspected" if vendor else
                    "Raw cached driver ID retained; manufacturer and device are unrecognized")
    return {"rawDriverWord": f"0x{word:08x}", "rawBytesLittleEndian": raw.hex(),
            "manufacturerId": f"0x{raw[0]:02x}", "manufacturer": vendor,
            "deviceIdBytes": raw[1:3].hex(), "matchedDevice": model,
            "lookupSource": source,
            "verification": verification,
            "geometryFromId": False}


def compatible_evidence(saved, current):
    additions = {"nandIdentity", "profileValidation", "captureSupported"}
    return saved == {key: value for key, value in current.items()
                     if key not in additions or key in saved}
