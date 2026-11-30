"""Run the pytest-native test modules from the unittest suite.

test_cube_lut_menu, test_jpeg_cube_neon and test_rear_color_neon use pytest
fixtures (tmp_path, tmp_path_factory, module-level fixtures), so unittest
discover cannot collect them directly.  Each test below runs one module with
this interpreter's pytest and fails on any nonzero exit, so the default
suite command executes them too.  The environment is inherited, so the
FX_Z8_PHOTO_MENU_BUILD gate keeps its opt-in semantics.  A missing pytest
skips with a message instead of silently passing.
"""
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PYTEST_MODULES = (
    "test_cube_lut_menu.py",
    "test_jpeg_cube_neon.py",
    "test_rear_color_neon.py",
)


class PytestModuleTests(unittest.TestCase):
    def run_pytest_module(self, name):
        if importlib.util.find_spec("pytest") is None:
            self.skipTest("pytest is not installed; run " + name + " with pytest manually")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", str(ROOT / "tests" / name)],
            cwd=ROOT, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_pytest_cube_lut_menu_module(self):
        self.run_pytest_module("test_cube_lut_menu.py")

    def test_pytest_jpeg_cube_neon_module(self):
        self.run_pytest_module("test_jpeg_cube_neon.py")

    def test_pytest_rear_color_neon_module(self):
        self.run_pytest_module("test_rear_color_neon.py")


if __name__ == "__main__":
    unittest.main()
