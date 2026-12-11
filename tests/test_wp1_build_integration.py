import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("emulator_build", ROOT / "emulator/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class WP1BuildIntegration(unittest.TestCase):
    def test_explicit_opt_in_and_idempotence(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "qemu"
            (source / "trace").mkdir(parents=True)
            trace = source / "trace/meson.build"
            trace.write_text("group_name = item.full_path().split('/')[-1].underscorify()")
            (source / "scripts/tracetool").mkdir(parents=True)
            trace_python = source / "scripts/tracetool/__init__.py"
            trace_python.write_text("out_filename = filename\nself.filename = str(filename)\n")
            (source / "scripts/tracetool/backend").mkdir()
            for name in ("log.py", "ftrace.py", "syslog.py"):
                (source / "scripts/tracetool/backend" / name).write_text("event_filename=os.path.relpath(event.filename),")
            arm = source / "hw/arm"
            arm.mkdir(parents=True)
            (arm / "meson.build").write_text("")
            (arm / "Kconfig").write_text("")
            (source / "configs/devices/arm-softmmu").mkdir(parents=True)
            scripts = source / "python/scripts"
            scripts.mkdir(parents=True)
            (scripts / "mkvenv.py").write_text("")
            stub = Path(directory) / "jpeg.c"
            stub.write_text("")
            with patch.object(build, "integrate_wp2_clock"), patch.object(build, "sdk_file", return_value=stub):
                build.integrate(source, None, None)
                self.assertEqual(trace.read_text(), "group_name = fs.name(item.full_path()).underscorify()")
                self.assertNotIn("WP1_RESEARCH", (arm / "Kconfig").read_text())
                self.assertEqual((source / "configs/devices/arm-softmmu/wp2.mak").read_bytes(), b"CONFIG_ATS3089C=y\n")
                build.integrate(source, None, None, True)
                build.integrate(source, None, None, True)
                self.assertEqual(trace_python.read_text().count("replace(chr(92), '/')"), 2)
                self.assertEqual((arm / "Kconfig").read_text().count("config WP1_RESEARCH"), 1)
                self.assertEqual((arm / "meson.build").read_text().count("files('wp1-startup-probe.c')"), 1)
                self.assertEqual((arm / "wp1-startup-probe.c").read_bytes(), (ROOT / "emulator/wp1/wp1-startup-probe.c").read_bytes())
                for header in (ROOT / "emulator/wp1").glob("*.h"):
                    self.assertEqual((arm / header.name).read_bytes(), header.read_bytes())
                self.assertIn(b"CONFIG_WP1_RESEARCH=y", (source / "configs/devices/arm-softmmu/wp1-research.mak").read_bytes())
                self.assertNotIn(b"WP1_RESEARCH", (source / "configs/devices/arm-softmmu/wp2.mak").read_bytes())


if __name__ == "__main__":
    unittest.main()
