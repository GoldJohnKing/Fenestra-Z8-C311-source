"""Offline, user-material-backed core reconstruction and Z8 container repacking."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def build_core(target, firmware, output):
    output = Path(output).resolve()
    if not output.is_relative_to(ROOT/'build') or output.exists():
        raise ValueError('choose a new directory below build/')
    if target=='z8-c311':
        command = ['build_z8_core.py','--firmware',str(firmware),'--output-dir',str(output)]
        candidate=output/'z8-core.main'
    else:raise ValueError('unknown full-core target')
    subprocess.run([sys.executable, '-B', str(ROOT/'host'/command[0]), *command[1:]], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'host/verify_platform_build.py'), '--target', target,
                    '--firmware', str(firmware), '--build', str(output), '--output', str(output/'verification.json')], cwd=ROOT, check=True)
    return candidate
