from importlib import resources
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile


def render(payload, output):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preview output must be empty; the stock reference is never replaced")
    bundled = resources.files("cmf_watch_utils").joinpath("storage/explorer_assets")
    development = Path(__file__).resolve().parents[3] / "tools/storage_explorer"
    with tempfile.TemporaryDirectory(prefix="cmf-capture-explorer-") as temporary:
        source = Path(temporary) / "source"
        if bundled.is_dir():
            with resources.as_file(bundled) as directory:
                shutil.copytree(directory, source)
        elif development.is_dir():
            shutil.copytree(development, source)
        else:
            raise ValueError("Storage Explorer assets are missing from this installation")
        spec = importlib.util.spec_from_file_location("_cmf_capture_exports", source / "reference_exports.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        staging = Path(temporary) / "preview"
        staging.mkdir()
        shutil.copytree(source / "assets", staging / "assets")
        for name in ("editor-theme.css", "poster-exports.js"):
            shutil.copyfile(source / name, staging / name)
        result = module.build_exports(payload, (source / "template.html").read_text(encoding="utf-8"), staging)
        output.mkdir(parents=True, exist_ok=True)
        (output / "data.json").write_text(json.dumps(payload, indent=2), encoding="utf-8", newline="\n")
        shutil.copyfile(staging / "index.html", output / "index.html")
        shutil.copytree(staging / "downloads", output / "downloads", dirs_exist_ok=False)
    return {**result, "index": str(output / "index.html"), "mode": "local_capture_preview"}
