"""Z8-native golden snapshots for the profile, generated bindings, card capacity and core roots; no camera transport."""
from pathlib import Path
import json
import shutil
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
import platform_profiles
from platform_profiles import card_capacity_profile
from wlm_record_coalesce import _CORE_ROOTS
GOLDEN=ROOT/'tests/data/golden-z8-native'

class Z8NativeGoldenTests(unittest.TestCase):
    def test_profile_golden_matches_the_live_derived_profile(self):
        golden=json.loads((GOLDEN/'profile.json').read_text())
        # JSON round-trip first: tables values are tuples and native_pages.kinds keys are ints.
        live=json.loads(json.dumps(platform_profiles.PROFILES['z8-c311']))
        self.assertEqual(golden,live)
        # Insertion order is load-bearing: it fixes platform_bindings.h line order and bindings.json record order.
        self.assertEqual(list(golden),list(live))
        self.assertEqual(list(golden['functions']),list(live['functions']))
        self.assertEqual(list(golden['tables']),list(live['tables']))
        self.assertEqual(list(golden['native_pages']['kinds']),list(live['native_pages']['kinds']))
    def test_card_capacity_golden_matches_the_live_derived_chain(self):
        chain,loop,error=card_capacity_profile()
        self.assertEqual({'chain':[[hex(a),hex(b)] for a,b in chain],'loop':hex(loop),'error':hex(error)},
                         json.loads((GOLDEN/'card-capacity.json').read_text()))
    def test_core_roots_golden_matches_the_live_derived_roots(self):
        self.assertEqual([[hex(a),s] for a,s in _CORE_ROOTS],
                         json.loads((GOLDEN/'core-roots.json').read_text()))
    def test_z9_profile_dict_retired(self):
        self.assertNotIn('z9-c532', platform_profiles.PROFILES)
    def test_generated_bindings_are_byte_identical_to_the_goldens(self):
        source=ROOT/'inputs/z8-c311-main.bin'
        if not source.is_file():self.skipTest('optional exact local stock MAIN is absent')
        out=ROOT/'build/test-z8-native-golden-bindings'  # generate() needs a fresh dir under the repo ROOT
        shutil.rmtree(out,ignore_errors=True);self.addCleanup(shutil.rmtree,out,ignore_errors=True)
        platform_profiles.generate('z8-c311',source,out)
        self.assertEqual((out/'bindings.json').read_bytes(),(GOLDEN/'bindings.json').read_bytes())
        self.assertEqual((out/'platform_bindings.h').read_bytes(),(GOLDEN/'platform-bindings.h').read_bytes())

if __name__=='__main__':unittest.main()
