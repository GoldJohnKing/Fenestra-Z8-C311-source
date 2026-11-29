"""Synthetic tests of the actual photo-tools provider/native bridge and WLM."""
from pathlib import Path
import os, shutil, subprocess, tempfile, unittest
from toolchain import host_compiler
ROOT=Path(__file__).resolve().parents[1]
class PhotoToolsTests(unittest.TestCase):
    def probe(self,name):
        cc=host_compiler()
        with tempfile.TemporaryDirectory(prefix="fenestra-photo-") as folder:
            out=Path(folder);exe=out/("probe.exe" if os.name=="nt" else "probe")
            result=subprocess.run([cc,"-std=c11","-O1","-Wall","-Wextra","-Werror","-I"+str(ROOT/"include"),"-I"+str(out),str(ROOT/"tests"/name),str(ROOT/"src/photo_tools.c"),str(ROOT/"src/memory.c"),"-o",str(exe)],capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn("PASS:",result.stdout)
    def test_native_gui_claim_lifetime(self):self.probe("test_photo_tools.c")
    def test_actual_module_async_ui(self):self.probe("test_photo_tools_module.c")
if __name__=="__main__":unittest.main()
