"""Compile and run the real storage/journal code with explicit filesystem fixtures."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from toolchain import host_compiler
ROOT=Path(__file__).resolve().parents[1]
class Z8StorageTests(unittest.TestCase):
    def test_compiled_volume_selection_and_journal_ownership(self):
        compiler=host_compiler()
        with tempfile.TemporaryDirectory(prefix='fenestra-z8-storage-') as directory:
            output=Path(directory)/('storage.exe' if os.name=='nt' else 'storage')
            command=[compiler,'-std=c11','-O1','-Wall','-Wextra','-Werror','-I'+str(ROOT/'include'),
                '-I'+str(ROOT/'src/platform/z8_c311_full'),str(ROOT/'tests/test_z8_storage.c'),
                str(ROOT/'src/platform/z8_c311_full/storage.c'),str(ROOT/'src/startup.c'),str(ROOT/'src/memory.c'),'-o',str(output)]
            built=subprocess.run(command,capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            result=subprocess.run([str(output)],check=True,capture_output=True,text=True,timeout=10)
            self.assertIn('PASS: SD and CF selection',result.stdout)
if __name__=='__main__':unittest.main()
