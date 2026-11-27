"""Z8 C3.11 complete native profile: manifest access and frozen literals.

Missing native addresses are errors. A Z9 address is never a fallback.
Static correspondence and compiled support do not imply hardware qualification.
"""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'targets/z8-c311-native.json'
SHA256='2b43a31c9de838f84b12416de4348a7004e65be07f853ec56ec2b10f3a8e3853'

def native_manifest():
 p=json.loads(MANIFEST.read_text())
 if p.get('target')!='z8-c311' or p.get('inputs',{}).get('z8')!=SHA256:raise ValueError('wrong Z8 complete native address manifest')
 return p

def mapped_address(address):
 p=native_manifest();key=hex(address)
 record=p['mappings'].get(key)
 if not record:raise ValueError('unresolved complete Z8 native address '+key)
 return int(record['address'],16)

def card_capacity_profile():
 # Frozen snapshot of tests/data/golden-z8-native/card-capacity.json. The call
 # sites are independently rechecked against the original image by
 # platform_profiles.verify_card_capacity.
 chain=[(0x402dd534,0x408b6878),(0x408b68b8,0x408b8578),(0x408b85c8,0x408ba0d4)]
 return chain,0x408ba124,0x408b85f0
