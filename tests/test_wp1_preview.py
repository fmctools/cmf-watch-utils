import hashlib
import struct
import unittest
from unittest.mock import patch

from cmf_watch_utils.emu import preview
from fwkit.aota import sum32


class WP1Preview(unittest.TestCase):
    def fixture(self):
        data=bytearray(0x80000)
        data[:8]=b"ACTHACTH"
        struct.pack_into("<I",data,24,len(data)-512)
        for offset, original in ((0x49196,"45d1"),(0x491d0,"2dd1"),(0x4b90a,"13b1"),(0x78002,"3fb9")):
            data[offset:offset+2]=bytes.fromhex(original)
        struct.pack_into("<I",data,28,0xffffffff-sum32(data[512:]))
        struct.pack_into("<I",data,32,0xffffffff-sum32(data[:512]))
        return bytes(data)

    def apply(self,data):
        with patch.object(preview,"WP1_APP_SHA256",hashlib.sha256(data).hexdigest()):
            return preview.wp1_ui_preview(data)

    def test_preview_preserves_input_and_rebuilds_checksums(self):
        data=self.fixture();saved=bytes(data);result=self.apply(data)
        self.assertEqual(data,saved)
        self.assertEqual(len(result),len(data))
        self.assertEqual(sum32(result[:512]),0xffffffff)
        self.assertEqual((sum32(result[512:])+struct.unpack_from("<I",result,28)[0])&0xffffffff,0xffffffff)
        patches={0x49196:"45e0",0x491d0:"2de0",0x4b90a:"00bf",0x78002:"07e0"}
        for offset, value in patches.items():self.assertEqual(result[offset:offset+2],bytes.fromhex(value))
        allowed=set(range(28,36))|{i for offset in patches for i in range(offset,offset+2)}
        self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(data,result))))

    def test_unknown_image_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"verified"):
            preview.wp1_ui_preview(self.fixture())

    def test_corrupt_body_is_rejected_even_if_version_pin_matches(self):
        data=bytearray(self.fixture());data[600]^=1
        with self.assertRaisesRegex(ValueError,"body checksum"):self.apply(bytes(data))

    def test_corrupt_header_is_rejected_even_if_version_pin_matches(self):
        data=bytearray(self.fixture());data[40]^=1
        with self.assertRaisesRegex(ValueError,"header"):self.apply(bytes(data))
