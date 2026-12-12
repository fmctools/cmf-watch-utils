import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class FrameGeometry(unittest.TestCase):
    def test_generated_desktop_and_browser_geometry_is_current(self):
        spec=importlib.util.spec_from_file_location("wp1_frame_geometry",ROOT/"emulator/wp1/generate_frame_geometry.py")
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in ["emulator/wp1","emulator/web","src/cmf_watch_utils/emu"]:
                (target/name).mkdir(parents=True)
            shutil.copyfile(ROOT/"emulator/wp1/frame-geometry.json",target/"emulator/wp1/frame-geometry.json")
            module.ROOT=target
            geometry,rows=module.generate()
            self.assertEqual(len(rows),502)
            self.assertGreater(rows[0][0],0)
            self.assertEqual(rows[251],[0,410])
            self.assertEqual(geometry["artworkSize"],[1144,1144])
            for name in ["emulator/web/wp1-geometry.mjs","emulator/web/wp1.css","src/cmf_watch_utils/emu/wp1-mask.tcl"]:
                self.assertEqual((target/name).read_bytes(),(ROOT/name).read_bytes(),name)

    def test_artwork_fit_is_qualified_and_screen_bounds_are_inside_case(self):
        data=json.loads((ROOT/"emulator/wp1/frame-geometry.json").read_text())
        self.assertIn("unverified",data["basis"])
        x,y,w,h=data["bounds"]
        self.assertTrue(0<x<x+w<1144)
        self.assertTrue(0<y<y+h<1144)
        for corner in data["corners"].values():
            self.assertLess(corner["maxError"],0.2)

    def test_browser_preview_rejects_other_firmware_before_creating_output(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            app=folder/"wrong-app.bin";app.write_bytes(b"not the pinned stock application")
            output=folder/"output"
            result=subprocess.run([sys.executable,str(ROOT/"emulator/web/stage-wp1.py"),
                "--nor",str(folder/"missing-nor.bin"),"--app",str(app),"--watch-face-preview",
                "--rom",str(folder/"missing-rom.bin"),"--output",str(output)],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("verified 11.0.0.57",result.stderr)
            self.assertFalse(output.exists())
