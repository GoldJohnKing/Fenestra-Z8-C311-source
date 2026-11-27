"""Offline, user-material-backed core reconstruction and Z8 container repacking."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def zr_transform(body, material):
    if len(material) != 48 or len(body) < 32:
        raise ValueError('ZR material must be AES-256 key followed by 16-byte initial counter (48 bytes)')
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    stream = Cipher(algorithms.AES(material[:32]), modes.CTR(material[32:])).encryptor()
    stream.update(bytes(32))
    return body[:32] + stream.update(body[32:]) + stream.finalize()

def zr_tail(digest):
    state, result = digest[0], bytearray()
    for index in range(32):
        state = (214013 * state + 2531011) & 0xffffffff
        if index >= 20:
            result.append((state >> 16) & 255)
    return bytes(result)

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
