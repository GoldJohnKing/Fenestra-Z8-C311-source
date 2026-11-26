"""Verify and unpack the optional, separately licensed Z8 feature dependency."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'vendor/NikonFirmwarePatch-features-v051.lock.json'
OUTPUT = ROOT / 'vendor/NikonFirmwarePatch-features-v051'
PREFIX = 'NikonFirmwarePatch-v0.5.1/'
ARCHIVE_BYTES = 882762


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare(toolkit):
    lock, output, prefix, size = LOCK, OUTPUT, PREFIX, ARCHIVE_BYTES
    lock_data = lock.read_bytes()
    metadata = json.loads(lock_data)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with toolkit.open('rb') as stream:
        data = stream.read(size + 1)
    if len(data) != size or sha(data) != metadata['release_toolkit_sha256']:
        raise ValueError('upstream toolkit length or SHA-256 differs')
    with ZipFile(io.BytesIO(data)) as archive, tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / output.name
        for name, digest in metadata['files'].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name:
                raise ValueError(f'unsafe dependency path {name!r}')
            payload = archive.read(prefix + name)
            if sha(payload) != digest:
                raise ValueError(f'upstream toolkit member differs: {name}')
            path = staged / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        (staged / 'FENESTRA-PROVENANCE.json').write_bytes(lock_data)
        staged.rename(output)
    return len(metadata['files'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('toolkit', type=Path)
    args = parser.parse_args()
    count = prepare(args.toolkit)
    print(f'Installed {count} verified files in {OUTPUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
