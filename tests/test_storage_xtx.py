import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
import zlib

from cmf_watch_utils.storage import profile, analyze as analyzer
from cmf_watch_utils.storage.identity import nand_identity
from cmf_watch_utils.storage.reader import NandReader
from cmf_watch_utils.storage.store import Capture
from test_storage_capture import partition_table

MIB = 1048576
EVIDENCE = {"nandChipId": "0x3200320b", "logicalNandBytes": 246 * MIB}


def table_at_tail():
    table = bytearray(partition_table())
    struct.pack_into("<III", table, 52, 236 * MIB, 10 * MIB, 236 * MIB)
    struct.pack_into("<I", table, 740, zlib.crc32(table[:740]))
    return bytes(table)


class XtxIdentityTests(unittest.TestCase):
    def test_id_lookup_preserves_all_driver_bytes(self):
        found = nand_identity(0x3200320b)
        self.assertEqual(found["manufacturer"], "XTX")
        self.assertEqual(found["matchedDevice"], "XT26G02D")
        self.assertEqual(found["rawBytesLittleEndian"], "0b320032")
        self.assertFalse(found["geometryFromId"])
        self.assertIsNone(nand_identity(0x3200330b)["matchedDevice"])

    def test_variant_requires_matching_capacity_and_firmware_family(self):
        selected = profile.get_profile(profile.WP3_PROFILE, EVIDENCE)
        self.assertEqual(selected.nand_bytes, 246 * MIB)
        self.assertEqual(selected.physical_nand_bytes, 256 * MIB)
        self.assertEqual(profile.get_profile(profile.WP3_PROFILE).nand_bytes, 123 * MIB)
        self.assertEqual(profile.get_profile().nand_bytes, 123 * MIB)
        for name, evidence in [(profile.PROFILE, EVIDENCE),
                               (profile.WP3_PROFILE, {**EVIDENCE, "nandChipId": "0x0021aaef"}),
                               (profile.WP3_PROFILE, {**EVIDENCE, "logicalNandBytes": 247 * MIB})]:
            with self.assertRaisesRegex(ValueError, "geometry"):
                profile.get_profile(name, evidence)

    def test_malformed_geometry_is_not_coerced(self):
        for value in [0,-1,True,"257949696",257949696.0]:
            with self.assertRaisesRegex(ValueError,"geometry"):
                profile.get_profile(profile.WP3_PROFILE,{**EVIDENCE,"logicalNandBytes":value})
        with self.assertRaisesRegex(ValueError,"evidence"):
            profile.get_profile(profile.WP3_PROFILE,[])

    def test_resume_keeps_last_page_and_rejects_geometry_change(self):
        last = 246 * MIB - profile.PAGE
        with tempfile.TemporaryDirectory() as tmp:
            c = Capture(tmp, "nand", "fixture", EVIDENCE, profile=profile.WP3_PROFILE)
            c.put(last, b"x" * profile.PAGE)
            self.assertEqual(c.meta["sizeBytes"], 246 * MIB)
            with self.assertRaisesRegex(ValueError, "page"):
                c.put(last + profile.PAGE, bytes(profile.PAGE))
            c.close()
            c = Capture(tmp, "nand", "fixture", EVIDENCE, resume=True, profile=profile.WP3_PROFILE)
            self.assertEqual(c.verify(), {last})
            self.assertEqual(c.page(last), b"x" * profile.PAGE)
            c.close()
            with self.assertRaisesRegex(ValueError, "another device"):
                Capture(tmp, "nand", "fixture", {"nandChipId":"0x0021aaef", "logicalNandBytes":123*MIB}, resume=True, profile=profile.WP3_PROFILE)

    def test_partition_bounds_use_selected_geometry(self):
        table = table_at_tail()
        self.assertEqual(profile.partitions(table, profile.WP3_PROFILE, EVIDENCE)[1]["offset"], 236 * MIB)
        with self.assertRaisesRegex(ValueError, "bounds"):
            profile.partitions(table, profile.WP3_PROFILE)
        malformed = bytearray(table)
        struct.pack_into("<I", malformed, 56, 11 * MIB)
        struct.pack_into("<I", malformed, 740, zlib.crc32(malformed[:740]))
        with self.assertRaisesRegex(ValueError, "bounds"):
            profile.partitions(malformed, profile.WP3_PROFILE, EVIDENCE)


class XtxPreflightTests(unittest.IsolatedAsyncioTestCase):
    async def preflight(self, chip=0x3200320b, sectors=503808, corrupt=False):
        selected = profile.get_profile(profile.WP3_PROFILE)
        code = bytes(range(16))
        table = bytearray(table_at_tail())
        if corrupt:
            table[740] ^= 1
        values = {0x10000200:code, 0x10000000:b"ACTHHTCA"+bytes(56),
                  0x12024000:b"ACTHHTCA"+bytes(56),
                  selected.chip_address:struct.pack("<I",chip),
                  selected.sector_address:struct.pack("<I",sectors),
                  0x40010300:struct.pack("<II",0x1200001f,0)+bytes(56),
                  0x11800000:bytes(table[:512]), 0x11800200:bytes(table[512:]),
                  0x12001000:bytes(table[:64])}
        shell = SimpleNamespace(memory=AsyncMock(side_effect=lambda address,size:values[address][:size]), request=AsyncMock())
        with patch.object(profile, "WP3_CODE", ((0x10000200,16,profile.digest(code)),)):
            result = await profile.check_firmware(shell, profile.WP3_PROFILE, require_supported_chip=False)
        shell.request.assert_not_called()
        return result, shell

    async def test_known_xtx_runs_mapping_and_partition_checks(self):
        result, shell = await self.preflight()
        self.assertTrue(result["captureSupported"])
        self.assertIn("partitionTableSha256", result)
        self.assertEqual(shell.profile.nand_bytes, 246*MIB)
        self.assertEqual(result["logicalNandBytes"], 246*MIB)

    async def test_unknown_or_wrong_capacity_stays_identification_only(self):
        for chip,sectors in [(0x3200330b,503808),(0x0021aaef,503808),(0x3200320b,503812)]:
            result, shell = await self.preflight(chip,sectors)
            self.assertFalse(result["captureSupported"])
            self.assertNotIn("partitionTableSha256",result)
            self.assertFalse(hasattr(shell,"profile"))

    async def test_bad_partition_checksum_still_blocks_recognized_chip(self):
        with self.assertRaisesRegex(ValueError,"checksum"):
            await self.preflight(corrupt=True)

    async def test_last_page_address_and_bounds_before_any_request(self):
        selected=profile.get_profile(profile.WP3_PROFILE,EVIDENCE)
        last=selected.nand_bytes-profile.PAGE
        async def memory(address,size):
            if address==selected.cache_items[0] and size==8:return struct.pack("<II",1,last//512)
            if address==selected.cache_items[1] and size==8:return bytes(8)
            return b"q"*size
        shell=SimpleNamespace(profile=selected,memory=AsyncMock(side_effect=memory),request=AsyncMock())
        reader=NandReader(shell)
        self.assertEqual(await reader.page(last),b"q"*profile.PAGE)
        self.assertEqual(shell.request.call_args.args[0],f"dbg fread spinand_flash 0x{last:x}")
        shell.request.reset_mock()
        for offset in (-profile.PAGE,selected.nand_bytes):
            with self.assertRaisesRegex(ValueError,"capacity"):
                await reader.page(offset)
        shell.request.assert_not_called()


class XtxExplorerTests(unittest.TestCase):
    def test_download_address_spaces_follow_variant(self):
        from test_storage_profiles_identity import capture_payload
        from cmf_watch_utils.storage.explorer import render
        data=capture_payload()
        data["tree"]["bytes"]=260*MIB
        nand=data["tree"]["children"][0]
        nand["bytes"]=256*MIB
        nand["children"][0]["bytes"]=246*MIB
        nand["children"][0]["children"]=[
            {"name":"Other logical data","bytes":246*MIB-profile.PAGE,"kind":"data"},
            {"name":"Last page","bytes":profile.PAGE,"offset":246*MIB-profile.PAGE,"storage":"Logical NAND","kind":"data"}]
        nand["children"][1]["bytes"]=10*MIB
        nand["evidence"]={"Manufacturer":"XTX"}
        data["capture"]["sources"][0].update(bytes=246*MIB,identity=nand_identity(0x3200320b))
        with tempfile.TemporaryDirectory() as tmp:
            render(data,Path(tmp)/"preview")
            result=json.loads((Path(tmp)/"preview/downloads/wp3-storage-structure.v1.json").read_text())
            spaces={item["id"]:item["sizeBytes"] for item in result["addressSpaces"]}
            self.assertEqual(result["physicalMainCapacityBytes"],260*MIB)
            self.assertEqual(spaces["nand-logical"],246*MIB)
            self.assertEqual(spaces["nand-physical"],256*MIB)
            last=next(node for node in result["nodes"] if node["name"]=="Last page")
            self.assertEqual(last["range"]["endByteExclusive"],246*MIB)
            self.assertNotIn("capacities describe the emulator profile",json.dumps(result))
