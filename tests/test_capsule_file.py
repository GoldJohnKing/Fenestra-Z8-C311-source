"""Compile/run the FNC cross-language file transaction; host encoder to C engine.

The Python capsule encoder (host/z8_native_capsule.py) produces the FNC files
the release chain ships.  tests/test_capsule_file.c is the only consumer that
feeds such a file to the C transaction engine (src/capsule.c) through the
whole init/prepare/commit pipeline, so this check keeps the two languages
byte-compatible.  No build directory or pinned input is required: the package
is synthesized in the test.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from toolchain import host_compiler

ROOT = Path(__file__).resolve().parents[1]


class CapsuleFileTests(unittest.TestCase):
    def test_host_encoded_fnc_file_transacts_in_the_c_engine(self):
        sys.path.insert(0, str(ROOT / 'host'))
        from z8_native_capsule import EXEC, IMAGE, WRITE, Patch, encode
        patches = [Patch(IMAGE, WRITE, 0x40960000, bytes(range(64)),
                         bytes((value + 1) & 0xff for value in range(64))),
                   Patch(IMAGE, WRITE, 0x40960100, bytes(16), b'\xa5' * 16),
                   Patch(IMAGE, EXEC, 0x40970000, bytes(4), b'\xa5\xa5\xa5\xa5')]
        package = encode(patches, 1, 7, 0x40970000)
        compiler = host_compiler('clang', 'cc')
        (ROOT / 'build').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='capsule-file-', dir=ROOT / 'build') as folder:
            source = Path(folder) / 'package.fnc'
            source.write_bytes(package)
            executable = Path(folder) / ('capsule-file.exe' if os.name == 'nt' else 'capsule-file')
            command = [compiler, '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror',
                       '-Wconversion', '-Wshadow', '-Wno-misleading-indentation',
                       '-I' + str(ROOT / 'include'),
                       '-I' + str(ROOT / 'src/platform/z8_c311_full'),
                       'tests/test_capsule_file.c', 'src/capsule.c',
                       'src/memory.c', 'src/sha256.c', '-o', str(executable)]
            built = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=45)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(executable), str(source)],
                                 capture_output=True, text=True, timeout=15)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            self.assertIn('PASS', ran.stdout)


if __name__ == '__main__':
    unittest.main()
