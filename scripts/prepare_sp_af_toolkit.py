"""Install or verify the separately licensed SP snapshot using the checked-in lock."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'https://github.com/South-Bridge/z8-single-point-subject-detection'
TAG = 'v36-lite'
EXPECTED_COMMIT = 'f1f6ac97fc7eff3b04bfbce72c23597a351f88f0'
LOCK = ROOT / 'vendor/SP-z8-spd-v36lite.lock.json'
OUTPUT = ROOT / 'vendor/SP-z8-spd-v36lite'
LICENSE = 'GPL-3.0-only'
FILES = (
    'LICENSE',
    'NOTICE',
    'data/af0447-spans-lite.json',
    'data/af0447-spans.json',
    'data/arena_v35.bin',
    'data/core-hooks.json',
    'data/core-lite-hooks.json',
    'data/core.bin',
    'data/core_lite.bin',
    'data/patches-lite.json',
    'data/patches.json',
    'docs/01-mechanism.md',
    'docs/02-build.md',
    'docs/03-merge-with-NFP.md',
    'docs/04-test-record.md',
    'docs/05-known-issues.md',
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_path(name):
    relative = PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name:
        raise ValueError(f'unsafe snapshot path {name!r}')
    return relative


def verify(lock_path=LOCK, output=OUTPUT):
    """Check the unpacked snapshot against the lock; never touches the network."""
    metadata = json.loads(lock_path.read_text(encoding='utf-8'))
    if (metadata['schema'] != 'fenestra.sp-af-upstream/v1' or metadata['repository'] != REPOSITORY
            or metadata['source_commit'] != EXPECTED_COMMIT or metadata['release_tag'] != TAG
            or metadata['license'] != LICENSE or set(metadata['files']) != set(FILES)):
        raise ValueError('lock differs from the pinned SP snapshot')
    missing = sorted(name for name in metadata['files'] if not (output / name).is_file())
    if missing:
        raise ValueError('snapshot files are missing: ' + ', '.join(missing))
    for name, row in metadata['files'].items():
        checked_path(name)
        payload = (output / name).read_bytes()
        if len(payload) != row['bytes'] or sha(payload) != row['sha256']:
            raise ValueError(f'upstream snapshot file differs: {name}')
    return len(metadata['files'])


def fetch(repository=REPOSITORY):
    """Verify raw Git blobs in a staging directory before publishing the snapshot."""
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise FileExistsError(OUTPUT)
    lock_data = LOCK.read_bytes()
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as temp:
        clone = Path(temp) / 'clone'
        subprocess.run(['git', 'clone', '--no-checkout', '--depth', '1', '--branch', TAG, '--', repository, str(clone)],
                       check=True, capture_output=True, text=True)
        commit = subprocess.run(['git', '-C', str(clone), 'rev-parse', f'refs/tags/{TAG}^{{commit}}'],
                                check=True, capture_output=True, text=True).stdout.strip()
        if commit != EXPECTED_COMMIT:
            raise ValueError(f'upstream tag {TAG} resolves to {commit}, expected {EXPECTED_COMMIT}')
        staged = Path(temp) / OUTPUT.name
        for name in FILES:
            path = staged / checked_path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('wb') as stream:
                subprocess.run(['git', '-C', str(clone), 'cat-file', 'blob', f'{commit}:{name}'],
                               stdout=stream, check=True)
        provenance = staged / 'FENESTRA-PROVENANCE.json'
        provenance.write_bytes(lock_data)
        count = verify(provenance, staged)
        staged.rename(OUTPUT)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', nargs='?', const=REPOSITORY, default=None, metavar='URL',
                        help='fetch the pinned snapshot, optionally from a mirror, and verify it against the lock')
    args = parser.parse_args()
    if args.fetch is None:
        count = verify()
        print(f'PASS: {count} verified files in {OUTPUT.relative_to(ROOT)}')
        return
    count = fetch(args.fetch)
    print(f'Installed {count} verified files in {OUTPUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
