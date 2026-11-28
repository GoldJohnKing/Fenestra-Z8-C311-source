"""Portable Fenestra build and local ciphertext-patch generation entry point."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent/'host'))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command', required=True)
    build = commands.add_parser('build', help='build/independently verify a core from an original application component')
    make = commands.add_parser('make-patch', help='decode, build, verify, re-encode and produce ciphertext replacements')
    for c in (build, make):
        c.add_argument('--target', choices=('z8-c311',), required=True)
        c.add_argument('--firmware', type=Path, required=True)
    build.add_argument('--output', type=Path, required=True)
    make.add_argument('--external-project',type=Path,help='Z8 only: explicitly selected source-hash-pinned NikonFirmwarePatch reader/writer')
    make.add_argument('--work', type=Path, required=True)
    make.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    from repack import build_core
    if args.command == 'build':
        result = build_core(args.target, args.firmware.resolve(), args.output)
        print(result)
    elif args.target=='z8-c311':
        if args.external_project is None:p.error('Z8 make-patch requires --external-project')
        from z8_repack import produce_from_original
        result=produce_from_original(args.firmware,args.external_project,args.work,args.output)
        print(json.dumps(result,indent=2))
    else:
        raise ValueError('unknown target')

if __name__ == '__main__':
    main()
