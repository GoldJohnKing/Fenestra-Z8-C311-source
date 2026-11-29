"""One LLVM default, one tool-name resolution and one checked runner for every builder.

Pure stdlib module: the isolated v0.5.1 recipe workers import it with `python3 -I`
and no site-packages.  The default path keeps its historical Windows value; pass
`--llvm`/`--llvm-bin` explicitly on any other host, exactly as the build documents do.
"""
from pathlib import Path
import subprocess

DEFAULT_LLVM = Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/Llvm/x64/bin')


def tool(llvm, name):
    """Resolve a tool path under an LLVM bin directory, probing the Windows .exe suffix.

    The suffix is appended to the whole tool name ('ld.lld' probes 'ld.lld.exe',
    the real Windows LLVM file name), never spliced into it.
    """
    path = Path(llvm) / name
    if (Path(llvm) / (name + '.exe')).is_file():
        return Path(llvm) / (name + '.exe')
    return path


def run(llvm, name, *args, timeout=60):
    """Run one LLVM tool with the checked, 60-second contract the builders share."""
    return subprocess.check_output([str(tool(llvm, name)), *map(str, args)], text=True, timeout=timeout)
