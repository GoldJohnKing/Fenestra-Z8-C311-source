"""Run the photo journal swap and recheck semantics against synthetic records."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from toolchain import host_compiler

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nativepacks/z8_photo_menu"


class Z8PhotoJournalTests(unittest.TestCase):
    def test_photo_journal_swaps_and_rechecks_records(self):
        with tempfile.TemporaryDirectory(prefix="photo-journal-") as folder:
            executable = Path(folder) / ("check.exe" if os.name == "nt" else "check")
            subprocess.run([host_compiler("clang"), "-std=c11", "-O2", "-Wall", "-Wextra",
                            "-Werror", "-Wconversion", "-Wshadow", "-I", ROOT / "include",
                            "-I", SOURCE,
                            SOURCE / "photo_journal.c", ROOT / "src" / "memory.c",
                            SOURCE / "test_photo_journal.c",
                            "-o", executable], cwd=folder, check=True, timeout=45)
            result = subprocess.run([executable], capture_output=True, text=True, check=True, timeout=15)
            assert "Journal V1/V2 validated" in result.stdout
            assert result.returncode == 0


if __name__ == "__main__":
    unittest.main()
