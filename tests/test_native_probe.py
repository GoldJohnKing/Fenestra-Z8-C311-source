"""Compile actual SDK/profile and read-only plugin with synthetic copied replies."""
from pathlib import Path
import os,shutil,subprocess,tempfile,unittest
from toolchain import host_compiler
ROOT=Path(__file__).resolve().parents[1]
class NativeProbeTests(unittest.TestCase):
    def test_copied_protocols(self):
        cc=host_compiler()
        for name in ('test_native_profile.c','test_native_probe_module.c'):
            with self.subTest(source=name),tempfile.TemporaryDirectory(prefix='fenestra-native-profile-') as folder:
                exe=Path(folder)/('probe.exe' if os.name=='nt' else 'probe')
                result=subprocess.run([cc,'-std=c11','-O1','-Wall','-Wextra','-Werror','-Wconversion','-Wshadow',
                    '-I'+str(ROOT/'include'),str(ROOT/'tests'/name),str(ROOT/'src/memory.c'),'-o',str(exe)],capture_output=True,text=True,timeout=45)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertIn('PASS:',result.stdout)
if __name__=='__main__':unittest.main()
