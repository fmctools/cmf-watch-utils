import json
from dataclasses import replace
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from cmf_watch_utils.storage.identity import nand_identity, compatible_evidence
from cmf_watch_utils.storage import profile, analyze as analyzer
from cmf_watch_utils.storage.reader import log_enabled, NandReader
from cmf_watch_utils.storage.store import Capture
from cmf_watch_utils.storage.explorer import render
from test_storage_capture import partition_table


class IdentityTests(unittest.TestCase):
    def test_cached_word_preserves_byte_order_and_extra_byte(self):
        chip = nand_identity(0xcd7171cd)
        self.assertEqual(chip["rawBytesLittleEndian"], "cd7171cd")
        self.assertEqual(chip["manufacturer"], "FORESEE")
        self.assertEqual(chip["deviceIdBytes"], "7171")
        self.assertEqual(chip["matchedDevice"], "F35SQA001G")
        self.assertFalse(chip["geometryFromId"])
        winbond = nand_identity(0x0021aaef)
        self.assertEqual(winbond["manufacturer"], "Winbond")
        self.assertEqual(winbond["matchedDevice"], "W25N01GV")
        self.assertEqual(winbond["rawDriverWord"], "0x0021aaef")

    def test_unknown_manufacturer_and_device_are_not_guessed(self):
        unknown = nand_identity(0x00123456)
        self.assertEqual(unknown["manufacturerId"], "0x56")
        self.assertIsNone(unknown["manufacturer"])
        self.assertIsNone(unknown["matchedDevice"])
        self.assertIsNone(unknown["lookupSource"])
        known_vendor = nand_identity(0x001234ef)
        self.assertEqual(known_vendor["manufacturer"], "Winbond")
        self.assertIsNone(known_vendor["matchedDevice"])
        for value in (-1, 0x100000000, "cd7171cd"):
            with self.assertRaises(ValueError):
                nand_identity(value)

    def test_old_resume_evidence_accepts_additive_tags_only(self):
        old = {"profile":profile.PROFILE,"nandChipId":"0xcd7171cd","mappingSha256":"one"}
        current = {**old,"nandIdentity":nand_identity(0xcd7171cd),
                   "captureSupported":True,"profileValidation":"Bounded physical WP2 reads"}
        self.assertTrue(compatible_evidence(old,current))
        self.assertFalse(compatible_evidence(old,{**current,"nandChipId":"0x0021aaef"}))
        self.assertFalse(compatible_evidence(old,{**current,"mappingSha256":"two"}))

    def test_legacy_manifest_resumes_without_changing_pages(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            evidence={"nandChipId":"0xcd7171cd"}
            c=Capture(directory,"nor","device",evidence)
            c.put(0,b"\x77"*profile.PAGE)
            c.close()
            before=(directory/"capture.json").read_bytes()
            current={**evidence,"nandIdentity":nand_identity(0xcd7171cd),"captureSupported":True}
            c=Capture(directory,"nor","device",current,resume=True)
            self.assertEqual(c.verify(),{0})
            self.assertEqual(c.page(0),b"\x77"*profile.PAGE)
            c.close()
            self.assertEqual((directory/"capture.json").read_bytes(),before)

    def test_wp3_manifest_has_distinct_profile_and_rejects_wp2_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)
            c=Capture(directory,"nor","device",{},profile=profile.WP3_PROFILE)
            self.assertEqual(c.meta["format"],"cmf-watch-capture")
            c.put(0,bytes(profile.PAGE))
            c.close()
            with self.assertRaisesRegex(ValueError,"another device"):
                Capture(directory,"nor","device",{},resume=True)
            c=Capture(directory,"nor","device",{},resume=True,profile=profile.WP3_PROFILE)
            self.assertEqual(c.verify(),{0})
            c.close()


class WP3ReadPathTests(unittest.IsolatedAsyncioTestCase):
    async def test_logger_uses_wp3_pointer_and_flag_offset(self):
        addresses=[]
        async def memory(address,size):
            addresses.append(address)
            if address==0x380522a4:return struct.pack("<I",0x38010000)
            if address==0x38010028:return struct.pack("<I",4)
            return bytes(size)
        shell=SimpleNamespace(profile=profile.get_profile(profile.WP3_PROFILE),memory=memory)
        self.assertTrue(await log_enabled(shell))
        self.assertEqual(addresses,[0x380522a4,0x38010028])

    async def test_wp3_uses_its_own_cache_locations(self):
        selected=profile.get_profile(profile.WP3_PROFILE)
        async def memory(address,size):
            if address==selected.cache_items[0] and size==8:return struct.pack("<II",1,0)
            if address==selected.cache_items[1] and size==8:return bytes(8)
            self.assertGreaterEqual(address,selected.cache_items[0]+8)
            return b"\x5a"*size
        shell=SimpleNamespace(profile=selected,memory=memory,request=AsyncMock())
        self.assertEqual(await NandReader(shell).page(0),b"\x5a"*profile.PAGE)

    async def test_unaligned_thumb_code_slice_uses_aligned_reads(self):
        data=bytes(range(32))
        async def memory(address,size):
            self.assertEqual(address%4,0)
            self.assertEqual(size%4,0)
            offset=address-0x10000000
            return data[offset:offset+size]
        self.assertEqual(await profile.read_range(SimpleNamespace(memory=memory),0x10000002,14),data[2:16])

    async def test_unknown_chip_is_identifiable_but_not_capturable(self):
        selected=profile.get_profile(profile.WP3_PROFILE)
        table=partition_table()
        code=bytes(range(16))
        values={0x10000200:code,0x10000000:b"ACTHHTCA"+bytes(56),
                0x12024000:b"ACTHHTCA"+bytes(56),
                selected.chip_address:struct.pack("<I",0x001234ef),
                selected.sector_address:struct.pack("<I",profile.NAND_BYTES//512),
                0x40010300:struct.pack("<II",0x1200001f,0)+bytes(56),
                0x11800000:table[:512],0x11800200:table[512:],0x12001000:table[:64]}
        shell=SimpleNamespace(memory=AsyncMock(side_effect=lambda address,size:values[address][:size]),request=AsyncMock())
        with patch.object(profile,"WP3_CODE",((0x10000200,16,profile.digest(code)),)):
            result=await profile.check_firmware(shell,profile.WP3_PROFILE,require_supported_chip=False)
            self.assertFalse(result["captureSupported"])
            self.assertEqual(result["nandIdentity"]["manufacturer"],"Winbond")
            with self.assertRaisesRegex(ValueError,"Unsupported NAND chip"):
                await profile.check_firmware(shell,profile.WP3_PROFILE)
        shell.request.assert_not_called()


def capture_payload():
    mb=1048576
    identity=nand_identity(0x0021aaef)
    return {"tree":{"name":"WP3 fixture","bytes":132*mb,"kind":"data","children":[
        {"name":"NAND","bytes":128*mb,"kind":"data","evidence":{"Manufacturer":"Winbond"},"children":[
            {"name":"Logical NAND","bytes":123*mb,"kind":"data"},
            {"name":"Not acquired","bytes":5*mb,"kind":"reserved"}]},
        {"name":"NOR","bytes":4*mb,"kind":"firmware"}]},
        "capture":{"profile":profile.WP3_PROFILE,"model":"wp3","title":"Watch 3 Pro","experimental":True,
                   "sources":[{"id":"nand0-logical","kind":"nand","view":"FTL logical","bytes":123*mb,
                               "sha256":"0"*64,"identity":identity}],
                   "fileNamesIncluded":False,"captureIsAtomic":False},
        "stockPackage":{"sha256":None},"verifiedImages":[],"regionAudit":[]}


class WP3ExportTests(unittest.TestCase):
    def test_model_identity_survives_all_generated_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination=Path(temporary)/"preview"
            result=render(capture_payload(),destination)
            self.assertIn("wp3-storage-structure.v1.json",result["files"])
            data=json.loads((destination/"downloads/wp3-storage-structure.v1.json").read_text())
            self.assertEqual(data["model"]["id"],"cmf-watch-pro-3")
            self.assertTrue(all(node["id"].startswith("wp3-") for node in data["nodes"]))
            self.assertEqual(data["capture"]["sources"][0]["identity"]["manufacturer"],"Winbond")
            self.assertFalse(data["scope"]["factoryFreeSpaceVerified"])
            html=(destination/"index.html").read_text()
            self.assertIn("Watch 3 Pro",html)
            self.assertIn("experimental WP3 profile",html)
            self.assertNotIn("/devices/cmf-watch-pro-2/internals/storage/",html)
            standalone=(destination/"downloads/wp3-storage-viewer.html").read_text()
            self.assertIn("https://cmf.arnv.dev/devices/cmf-watch-pro-3/storage/",standalone)
            markdown=(destination/"downloads/wp3-storage-reference.md").read_text()
            self.assertIn("Manufacturer: Winbond",markdown)
            self.assertIn("Device bytes: aa21",markdown)


class CaptureIdentitySourceTests(unittest.TestCase):
    def test_completed_capture_drives_identity_instead_of_model_guess(self):
        small=replace(profile.get_profile(profile.WP3_PROFILE),nand_bytes=2*profile.PAGE)
        with tempfile.TemporaryDirectory() as temporary, patch.dict(profile.PROFILES,{profile.WP3_PROFILE:small}):
            root=Path(temporary)
            c=Capture(root,"nand","fixture",{"nandChipId":"0x0021aaef"},profile=profile.WP3_PROFILE)
            c.put(0,bytes(profile.PAGE))
            c.put(profile.PAGE,b"x"*profile.PAGE)
            c.finish()
            c.close()
            data,record=analyzer.source(root,"nand",small)
            self.assertEqual(len(data),2*profile.PAGE)
            self.assertTrue(record["verifiedCollectorManifest"])
            self.assertEqual(record["identity"]["manufacturer"],"Winbond")
            self.assertEqual(record["identity"]["rawBytesLittleEndian"],"efaa2100")
            with self.assertRaisesRegex(ValueError,"model"):
                analyzer.source(root,"nand",profile.get_profile())


class ProbeExportTests(unittest.TestCase):
    def test_probe_exports_a_new_json_file_without_overwriting(self):
        from cmf_watch_utils.storage import cli
        with tempfile.TemporaryDirectory() as temporary:
            target=Path(temporary)/"device.json"
            result={"nandIdentity":nand_identity(0x0021aaef),"captureSupported":True}
            with patch.object(cli,"probe",AsyncMock(return_value=result)), patch.object(cli,"output"):
                cli.command_probe(SimpleNamespace(output=target))
                self.assertEqual(json.loads(target.read_text()),result)
                original=target.read_bytes()
                with self.assertRaises(FileExistsError):
                    cli.command_probe(SimpleNamespace(output=target))
                self.assertEqual(target.read_bytes(),original)


class ProbeGeometryTests(unittest.IsolatedAsyncioTestCase):
    async def test_identification_export_is_possible_for_unrecognized_geometry(self):
        selected=profile.get_profile(profile.WP3_PROFILE)
        code=bytes(range(16))
        values={0x10000200:code,0x10000000:b"ACTHHTCA",
                selected.sector_address:struct.pack("<I",profile.NAND_BYTES//256),
                selected.chip_address:struct.pack("<I",0xcd7171cd)}
        memory=AsyncMock(side_effect=lambda address,size:values[address][:size])
        shell=SimpleNamespace(memory=memory,request=AsyncMock())
        with patch.object(profile,"WP3_CODE",((0x10000200,16,profile.digest(code)),)):
            info=await profile.check_firmware(shell,profile.WP3_PROFILE,require_supported_chip=False)
            self.assertFalse(info["captureSupported"])
            self.assertEqual(info["nandIdentity"]["manufacturer"],"FORESEE")
            self.assertIn("not checked",info["profileValidation"])
            self.assertNotIn("partitionTableSha256",info)
            with self.assertRaisesRegex(ValueError,"geometry"):
                await profile.check_firmware(shell,profile.WP3_PROFILE)
        shell.request.assert_not_called()
