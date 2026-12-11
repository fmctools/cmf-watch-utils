import unittest
from fwkit import wfdl, cli, lz4

class WatchfaceDimensions(unittest.TestCase):
    def face(self, height):
        header = bytearray(36)
        header[4] = 1
        return wfdl.Watchface(bytes(header), [], b"",
                             [wfdl.Resource(4, 410, height, lz4.compress(bytes(410*height*2)))])

    def test_existing_default_stays_480(self):
        with self.assertRaises(ValueError):
            self.face(502).build()
        for device in ("wp2", "wp3"):
            with self.subTest(device=device), self.assertRaises(SystemExit):
                cli._build_wf(self.face(502), device)

    def test_wp1_rectangular_resource(self):
        result=cli._build_wf(self.face(502), "wp1")
        parsed=wfdl.parse(result)
        self.assertEqual((parsed.resources[0].w, parsed.resources[0].h), (410,502))
        self.assertEqual(parsed.build(max_dim=502), result)

    def test_wp1_bound_remains_enforced(self):
        with self.assertRaises(SystemExit):
            cli._build_wf(self.face(503), "wp1")

if __name__ == "__main__":
    unittest.main()
