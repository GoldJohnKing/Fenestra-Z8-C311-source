"""One LLVM default, one tool-name resolution and one checked runner for every builder.

Pure stdlib module: the isolated v0.5.1 recipe workers import it with `python3 -I`
and no site-packages.  The default path keeps its historical Windows value; pass
`--llvm`/`--llvm-bin` explicitly on any other host, exactly as the build documents do.
"""
from pathlib import Path
import subprocess

DEFAULT_LLVM = Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/Llvm/x64/bin')


def tool(llvm, name):
    """Resolve a tool path under an LLVM bin directory, probing the Windows .exe suffix."""
    path = Path(llvm) / name
    if path.with_suffix('.exe').is_file():
        return path.with_suffix('.exe')
    return path


def run(llvm, name, *args, timeout=60):
    """Run one LLVM tool with the checked, 60-second contract the builders share."""
    return subprocess.check_output([str(tool(llvm, name)), *map(str, args)], text=True, timeout=timeout)
