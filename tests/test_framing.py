"""Run the real framing provider and module against an explicit synthetic backend."""
from pathlib import Path
import os,shutil,subprocess,tempfile,unittest
from toolchain import host_compiler
ROOT=Path(__file__).resolve().parents[1]
class FramingTests(unittest.TestCase):
    def test_actual_provider_and_async_module(self):
        cc=host_compiler()
        with tempfile.TemporaryDirectory(prefix='fenestra-framing-',dir=ROOT/'build') as folder:
            exe=Path(folder)/('probe.exe' if os.name=='nt' else 'probe')
            result=subprocess.run([cc,'-std=c11','-O1','-Wall','-Wextra','-Werror','-I'+str(ROOT/'include'),
                str(ROOT/'tests/test_framing_module.c'),str(ROOT/'src/framing.c'),str(ROOT/'src/memory.c'),'-o',str(exe)],capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('PASS:',result.stdout)
if __name__=='__main__':unittest.main()
