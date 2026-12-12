import importlib.util
from pathlib import Path
import subprocess
import sys
import tarfile

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('emulator_build', root / 'build.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
work = root / 'build/wp1-release-rom'
sdk = build.prepare_sdk(work, 'rom')
header = 'zephyr/framework/include/display/sw_draw.h'
build.fetch(f'https://raw.githubusercontent.com/lvgl/lv_port_actions_technology/{build.SDK_COMMIT}/action_technology_sdk/{header}', sdk / header)
output = work / 'rom'
subprocess.run([sys.executable, str(root / 'wp1/build-rom.py'), '--sdk-root', str(sdk), '--output', str(output)], check=True)
with tarfile.open(root / 'dist/cmf-emulator-wp1-rom.tar.gz', 'w:gz') as archive:
    archive.add(output, arcname='cmf-emulator-wp1-rom')
    for source in sorted((root / 'wp1').glob('probe-*')):
        if source.suffix in ('.c', '.h', '.S'):
            archive.add(source, arcname='cmf-emulator-wp1-rom/source/' + source.name)
    archive.add(root / 'rom/format.c', arcname='cmf-emulator-wp1-rom/source/format.c')
    for name in ('display/sw_math.c', 'include/display/sw_draw.h'):
        archive.add(sdk / 'zephyr/framework' / name, arcname='cmf-emulator-wp1-rom/source/sdk/' + name)
    archive.add(root.parent / 'LICENSE', arcname='cmf-emulator-wp1-rom/LICENSE')
