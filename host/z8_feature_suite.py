"""v0.4.0-rc.2 upstream recipe pinning library.

The separately licensed upstream is kept intact and hash-pinned. Only the
checked recipe constants and the provenance gate remain.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'vendor/NikonFirmwarePatch-features'
PROVENANCE = ROOT / 'vendor/NikonFirmwarePatch-features.lock.json'
PROVENANCE_SHA256 = 'be51d4d099a34c03eeebf14e5f5acd4743168b1edac725d968e5bd0422cacbdd'
COMPILED_SHA256 = 'a3b6ee2167cce2deae9dad7d8d6722e145fbc25ae22602ffff83ba4a92d93a65'
COMBINATIONS_SHA256 = 'a4d113c4c692068f74effaa404c833feeef269c886464ecd6198abede0df0853'
FEATURES = ('framing', 'video-quality', 'log-colour', 'photo-tools')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_upstream():
    sys.dont_write_bytecode = True
    if not (VENDOR / 'features.py').is_file():
        raise FileNotFoundError('Prepare the local toolkit with scripts/prepare_z8_feature_toolkit.py')
    raw = PROVENANCE.read_bytes()
    if sha(raw) != PROVENANCE_SHA256:
        raise ValueError('feature-suite provenance differs')
    provenance = json.loads(raw)
    for name, digest in provenance['files'].items():
        source = (VENDOR / name).resolve(strict=True)
        if not source.is_relative_to(VENDOR) or sha(source.read_bytes()) != digest:
            raise ValueError('feature-suite upstream dependency differs: ' + name)
    sys.path.insert(0, str(VENDOR)) if str(VENDOR) not in sys.path else None
    return provenance
