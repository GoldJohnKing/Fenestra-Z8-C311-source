"""Independent image reconstruction and linked-entry checks, without a camera."""
import argparse
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--target',required=True);p.add_argument('--firmware',required=True)
    p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.target=='z8-c311':
        from verify_z8_core import main as verify_z8
        return verify_z8(['--firmware',a.firmware,'--build',str(a.build),'--output',str(a.output)])
    raise ValueError('unknown target')

if __name__=='__main__':main()
