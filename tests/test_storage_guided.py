from contextlib import asynccontextmanager
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from cmf_watch_utils.cli import parser
from cmf_watch_utils.storage import guided
from cmf_watch_utils.storage.profile import PROFILE, get_profile
from cmf_watch_utils.storage.progress import Progress
from cmf_watch_utils.storage.store import Capture, atomic_json


class Reporter(Progress):
    def __init__(self, answers=()):
        super().__init__("plain", stream=io.StringIO())
        self.answers = iter(answers)

    def prompt(self, text, read=None):
        self.message(text)
        return next(self.answers)


def args(root=None, **changes):
    values = dict(address=None, profile=None, output=root, resume=False, sample=True,
                  full=False, timeout=1, allow_log_writeback=False)
    values.update(changes)
    return SimpleNamespace(**values)


def plan(root, watch):
    root.mkdir(parents=True, exist_ok=True)
    salt = "a" * 32
    result = dict(format=guided.FORMAT, schemaVersion=1, salt=salt, profile=watch.profile,
                  deviceBinding=Capture.binding(watch.address, salt), allowLogWriteback=True)
    atomic_json(root / "collection.json", result)
    return result


class ProgressTests(unittest.TestCase):
    def test_resume_rate_and_bounded_eta(self):
        clock = [10.]
        report = Progress("plain", io.StringIO(), lambda: clock[0])
        report.begin("nand", 1000, 500, 8)
        self.assertEqual(report.snapshot()["rate"], 0)
        self.assertIsNone(report.snapshot()["eta"])
        clock[0] += 4
        report.advance(502)
        self.assertEqual(report.snapshot()["rate"], 1024)
        self.assertEqual(report.snapshot()["eta"], 12)
        self.assertIn("ETA this run", report.line())
        self.assertIn("run 2/8", report.line())
        self.assertIn("[", report.line(80))

    def test_plain_output_and_retry(self):
        stream = io.StringIO()
        report = Progress("plain", stream)
        report.begin("nor", 2, 0)
        report.advance(2)
        report.warning("retry")
        report.finish("done")
        text = stream.getvalue()
        self.assertNotIn("\r", text)
        self.assertNotIn("\x1b", text)
        self.assertIn("done", text)
        self.assertEqual(report.retries, 1)
        self.assertEqual(report.label, "")

    def test_off_still_reports_errors(self):
        stream = io.StringIO()
        report = Progress("off", stream)
        report.phase("hidden")
        report.warning("problem")
        self.assertEqual(stream.getvalue(), "problem\n")

    def test_prompt_can_use_standard_input(self):
        report = Progress("off", io.StringIO())
        with patch("builtins.input", return_value=" yes "):
            self.assertEqual(report.prompt("Question?"), "yes")

    def test_broken_progress_stream_does_not_break_collection(self):
        stream = SimpleNamespace(write=lambda value: (_ for _ in ()).throw(OSError("closed")))
        report = Progress("plain", stream)
        report.phase("reading")
        self.assertEqual(report.mode, "off")


class GuidedTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_input_rejects_missing_options_before_bluetooth(self):
        for options in (args(), args(address="watch"), args(address="watch", full=True)):
            with patch.object(guided, "discover", AsyncMock()) as discovery:
                with self.assertRaises(ValueError):
                    await guided.collect(options, Reporter(), False)
                discovery.assert_not_awaited()

    async def test_discovery_filters_and_uses_advertised_name(self):
        found = {
            "a": (SimpleNamespace(address="A", name=None), SimpleNamespace(local_name="CMF Watch Pro 2")),
            "b": (SimpleNamespace(address="B", name="headphones"), SimpleNamespace(local_name=None)),
            "c": (SimpleNamespace(address="C", name=None), SimpleNamespace(local_name="CMF Watch 3 Pro")),
        }
        with patch.object(guided.BleakScanner, "discover", AsyncMock(return_value=found)):
            watches = await guided.discover(1)
        self.assertEqual({watch.profile for watch in watches}, {PROFILE, "wp3-1.0.1.77"})

    async def test_multiple_selection_and_profile_mismatch(self):
        watches = [guided.Watch("A", "One", PROFILE), guided.Watch("B", "Two", PROFILE)]
        with patch.object(guided, "discover", AsyncMock(return_value=watches)):
            chosen = await guided.select_watch(args(), Reporter(["no", "2"]), True)
            self.assertEqual(chosen.address, "B")
            with self.assertRaisesRegex(ValueError, "does not match"):
                await guided.select_watch(args(address="A", profile="wp3-1.0.1.77"), Reporter(), True)

    async def test_resume_bound_to_watch_and_requires_explicit_noninteractive_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            watch = guided.Watch("A", "Watch", PROFILE)
            saved = plan(root, watch)
            with self.assertRaisesRegex(ValueError, "Use --resume"):
                guided.choose_folder(args(root), watch, Reporter(), False)
            self.assertEqual(guided.choose_folder(args(root, resume=True), watch, Reporter(), False), (root, saved))
            with self.assertRaisesRegex(ValueError, "another watch"):
                guided.choose_folder(args(root, resume=True), guided.Watch("B", "Watch", PROFILE), Reporter(), False)
            self.assertNotIn('"A"', (root / "collection.json").read_text())

    async def test_existing_files_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "important").write_text("preserve")
            with self.assertRaisesRegex(ValueError, "not empty"):
                guided.choose_folder(args(root), guided.Watch("A", "Watch", PROFILE), Reporter(), True)
            self.assertEqual((root / "important").read_text(), "preserve")
            (root / "identification.json").write_text("{}")
            self.assertEqual(guided.unused(root, "identification.json").name, "identification-2.json")

    async def run_job(self, root, reporter, *, supported=True, full=False, saved=None, failing=False, changed=False):
        events = []
        shell = SimpleNamespace(profile=get_profile(PROFILE))

        @asynccontextmanager
        async def connect(options, reporter=None):
            events.append("connect")
            try:
                yield shell
            finally:
                events.append("disconnect")

        prompt = reporter.prompt
        def disconnected_prompt(text, read=None):
            self.assertEqual(events[-1], "disconnect")
            return prompt(text, read)
        reporter.prompt = disconnected_prompt

        async def dump(options, reporter, expected_evidence):
            self.assertEqual(expected_evidence, evidence)
            events.append("connect")
            if changed:
                raise ValueError("Device identity or storage layout changed after confirmation")
            self.assertEqual(options.allow_log_writeback, options.region == "nand")
            self.assertEqual(options.max_pages, None if full else 8)
            events.append(options.region)
            if failing:
                raise RuntimeError("lost connection")
            events.append("disconnect")
            return {"status": "verified"} if full else {"status": "incomplete"}

        def render(payload, output):
            self.assertEqual(events[-1], "disconnect")
            events.append("explorer")
            return {"index": str(output / "index.html")}

        async def restore(*unused, **kwargs):
            events.extend(["connect", "restore", "disconnect"])
            return {}

        watch = guided.Watch("TEST", "CMF Watch Pro 2", PROFILE)
        options = args(root, sample=not full, full=full)
        evidence = dict(captureSupported=supported, nandChipId="0xcd7171cd",
                        nandIdentity={"manufacturer": "FORESEE"})
        checks = AsyncMock(return_value=evidence)
        if changed:
            checks.side_effect = [evidence, dict(evidence, nandChipId="different")]
        with patch.object(guided.capture, "connect", connect), \
             patch.object(guided, "check_firmware", checks), \
             patch.object(guided.capture, "recover_dump", side_effect=dump), \
             patch.object(guided.capture, "recover_restore", side_effect=restore), \
             patch.object(guided, "inspect_capture", return_value={"complete": False, "savedPages": 8}), \
             patch.object(guided, "analyze", return_value={}), \
             patch.object(guided, "render", side_effect=render):
            result = await guided.collect_job(options, reporter, watch, root, saved)
        return result, events

    async def test_consent_declined_stops_before_reads(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result, events = await self.run_job(root, Reporter(["n"]))
            self.assertEqual(result["status"], "cancelled")
            self.assertEqual(events, ["connect", "disconnect"])
            self.assertFalse(guided.read_plan(root)["allowLogWriteback"])

    async def test_unsupported_chip_saves_identification_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, events = await self.run_job(Path(temporary), Reporter(), supported=False)
            self.assertEqual(result["status"], "unsupported")
            self.assertTrue(Path(result["identification"]).is_file())
            self.assertEqual(events, ["connect", "disconnect"])

    async def test_quick_capture_does_not_claim_full_preview(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, events = await self.run_job(Path(temporary), Reporter(["y"]))
            self.assertEqual(result["status"], "sample-complete")
            self.assertIsNone(result["explorer"])
            self.assertEqual(events, ["connect", "disconnect", "connect", "nor", "disconnect", "connect", "nand", "disconnect"])

    async def test_changed_identity_after_confirmation_stops_before_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "changed after confirmation"):
                await self.run_job(Path(temporary), Reporter(["y"]), changed=True)
            self.assertFalse((Path(temporary) / "nor").exists())
            self.assertFalse((Path(temporary) / "nand").exists())

    async def test_full_capture_builds_preview_after_disconnect(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, events = await self.run_job(Path(temporary), Reporter(["y"]), full=True)
            self.assertEqual(result["status"], "complete")
            self.assertEqual(events[-2:], ["disconnect", "explorer"])

    async def test_pending_logging_recovered_before_nor(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            saved = plan(root, guided.Watch("TEST", "Watch", PROFILE))
            (root / "nand").mkdir()
            atomic_json(root / "nand" / "capture.json", {"runtimeLogRestoreRequired": True})
            _, events = await self.run_job(root, Reporter(), saved=saved)
            self.assertEqual(events[:5], ["connect", "disconnect", "connect", "restore", "disconnect"])

    async def test_failure_retains_plan_and_provides_resume_hint(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            reporter = Reporter(["y"])
            watch = guided.Watch("TEST", "CMF Watch Pro 2", PROFILE)
            with patch.object(guided, "select_watch", AsyncMock(return_value=watch)), \
                 patch.object(guided, "collect_job", AsyncMock(side_effect=RuntimeError("disconnect"))):
                plan(root, watch)
                with self.assertRaises(RuntimeError):
                    await guided.collect(args(root, resume=True), reporter, True)
            self.assertIn("storage collect again", reporter.stream.getvalue())
            self.assertTrue((root / "collection.json").exists())

    async def test_completed_regions_without_preview_remain_resumable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for region in ("nor", "nand"):
                (root / region).mkdir()
                atomic_json(root / region / "capture.json", {"status": "complete"})
            self.assertFalse(guided.finished(root))
            (root / "explorer").mkdir()
            (root / "explorer" / "index.html").touch()
            self.assertTrue(guided.finished(root))
            atomic_json(root / "nand" / "capture.json",
                        {"status": "complete", "runtimeLogRestoreRequired": True})
            self.assertFalse(guided.finished(root))

    async def test_full_collection_space_check_accounts_for_database_and_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.object(guided.shutil, "disk_usage", return_value=SimpleNamespace(free=300 * 1048576)):
                with self.assertRaisesRegex(ValueError, "Not enough free space"):
                    guided.check_space(root, get_profile(PROFILE), "full", False)
                guided.check_space(root, get_profile(PROFILE), "sample", False)

    async def test_advanced_json_remains_separate_from_progress(self):
        from contextlib import redirect_stdout, redirect_stderr
        from cmf_watch_utils.storage.cli import command_dump
        out, err = io.StringIO(), io.StringIO()
        def run(options):
            with Progress("plain") as reporter:
                reporter.phase("Reading")
                reporter.finish("Done")
            return {"status": "verified"}
        with patch("cmf_watch_utils.storage.cli.capture.run", side_effect=run), redirect_stdout(out), redirect_stderr(err):
            command_dump(SimpleNamespace())
        self.assertEqual(json.loads(out.getvalue()), {"status": "verified"})
        self.assertIn("Reading", err.getvalue())
        self.assertNotIn("Reading", out.getvalue())

    async def test_default_root_finds_matching_partial_collection(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            watch = guided.Watch("TEST", "Watch", PROFILE)
            plan(base / "job", watch)
            with patch.object(guided, "default_root", return_value=base):
                root, _ = guided.choose_folder(args(), watch, Reporter([""]), True)
            self.assertEqual(root, base / "job")


class ParserTests(unittest.TestCase):
    def test_one_command_and_advanced_progress_flags(self):
        options = parser().parse_args(["storage", "collect"])
        self.assertEqual(options.handler.__name__, "command_collect")
        self.assertIsNone(options.address)
        options = parser().parse_args(["storage", "dump", "--address", "test", "--region", "nor",
                                       "--output", "new-folder", "--progress", "off"])
        self.assertEqual(options.progress, "off")


if __name__ == "__main__":
    unittest.main()
