"""Pin the WLM release baseline the shared.wlm bundle must reproduce.

The values below are the 2026-11-28 release-parity baseline: the
per-mask digests and component digests of the release pinned by
docs/releases/wlm-current-20261128-manifest.json, re-derived locally
from the hash-checked release files and equal to the rebuilt fixture
build/registry-final.  Any later rebuild must stay
byte-identical: every per-mask private plan digest and every component
.wnc digest must match these literals exactly.  The rebuild comparison
in the shared bundle work imports SELECTION_SHA256 and COMPONENT_SHA256
from here, so the pin has a single maintained copy.
The baseline is two-tier: SELECTION_SHA256 pins the packaging invariant
(the compositions of the components manifest, which the packager itself
enforces), while REPACKED_SHA256 pins the published form (the
compositions of the 2026-11-28 release files, whose record coalescing
happens at catalog period).  Since the 2026-11-28 generation the chain
merges records at catalog period, so the two tiers coincide: they pin
the same coalesced form through two gate paths, the components manifest
and the repacked card set.  The repack step stays in the pipeline as an
idempotent formality on the catalog-coalesced bundles.
"""
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

MANIFEST = ROOT / 'build/registry-final/components/manifest.json'

SELECTION_SHA256 = {
    1: 'd0e745aad9caf3b7819bd9230af06c8ce9a13d6ea39ecc517aa4934cd23ae2c9',
    2: '0f3ebf36bc3a449d49b9f2c6e67edfde24c13a77fa84b71cb39df589c6d3ef95',
    3: 'f9ef131de6eb30f94b6f8e75a97e05e059c02a7e21b867829455fe3ad50e2e7d',
    4: '8cccd3164dc36056d54eece6cbddb6972487f6087b39e15f69f5556bf454148c',
    5: '2762e2f5e11fd04f5fdca539deb8a0e9ab226fda2377775edc636bc9d1780dc9',
    6: '0736050d905e5a837eaa02104626ca26f2ad26847bfa9631f1cd9b8cd67b723d',
    7: '16e5801f5d3842ccbab628210d905c1536f98e894adcc8e58ca6f28f94636327',
    8: 'd0d70305a420991d6223feffdcc81204700b10e1b8fca034f10e584454e1fcf0',
    9: '1b478731ff11059ebf2e1c9c5e7c3933fa1cdd3a5ea95dec746a24d68110e834',
    10: '13b6d2c5aecfcae13ac8710d61ca56bf0abca8f950623e69a762c561ec17b0cc',
    11: '018bcb445b60141bd3fe85d3e8f137b780c294248f23883ef6a4ca5dadc3aad0',
    12: '0cf513c1a48bbca570750ef1bf04d2f43915f6701d97b786e2c38cfea32dfea4',
    13: '0ee17c95346bfd3c6a0606d5c2e649961547c8dd40b6f753f9b17345bf3ee58c',
    14: '3878fec65ce26da7b2bda579bb9055d8275b8d90419496c985f91fe644d7f795',
    15: 'b2531c18015c9309d15d57f3b5d5c55ad5bcac608d189fc7f12eb0a263046537',
    16: '7cc4a6ca6e46787c1917712bb29c930b30cea2461c941bd99d72926cb9c4c82d',
    17: '7304b4821d01cd17eb9d55b717c9da603b0c4984b1bb36d1c328d548518009d4',
    18: '492e45d2017c72a3e1f1bca84216ed3b902a4bd8c39dafc81fa660e4647676bf',
    19: 'b53bdb30eef4490f5dd69e652532970e603c417c82dd89bce50d77511f8bcbbe',
    20: 'cdd5b18fca1a66c87f0b4b3768d6709b49a1715f22cfe2f94ede097d240caba2',
    21: '2d83d48ac48b8aa4c35160f05877e2c6f499eb2f5ee89cf79d8a7b507af3e843',
    22: 'dd07e6f4805eaefb44b31022b1a4d291230d1fd37aa10708416f96d3b3de36ec',
    23: 'c50de5b2db9100bc0a3b1beb1e9d1d081768ebfafe273388e97ad8a0b4f825d3',
    24: 'fee3474429c15e61a6ca5afa84a93a22a893b550d318f7168d7cdf113e068195',
    25: '40d38ddf1b1ef736212dbeb01c6fc5143db20bb5c34e5ac6f11a7dc399a627f9',
    26: 'f2d0e3f6d33bf06cb57a796e0d6c1c742fee1c47ed8ad78a482dcbe5d39d586c',
    27: '8de7ffcb5630cb7139637f68dc60eb9209273b249d08f093be7b4287adfbcebc',
    28: 'c8f3fd1f60bfcad4770088dc60bd5ec49f0ce3f74bb7027707d9e14c7f653f1c',
    29: '6b26be32b52f0651b2ff040f69f7bdbb56b5fb259fe5e087cb92b394d8ab5f9a',
    30: '1910b5b25bf522d0328d4611a58a1b095f4cc251a204a6e2a1e04f9a1fc101c9',
    31: 'a10703bc87f89788117d6840b214dba9850a2934d387112ec243495a3c7120ac'
}

COMPONENT_SHA256 = {
    'framing': '8067f3c10a5cabcb6145cc163fb481d037a0956dc9cf3c8ac8a2bf5fbc27ffb9',
    'prores': 'a18e71e79a74c952278543982e23e21ec7d1968611f7244a8408003738e7371e',
    'h265': '4ffeee683b4d7ca77f91e9151e3d0159a14f063a8fd16829172a9db2cce6c2ac',
    'log_colour': 'd0e6192f7df415dd46895829d386f75156776cd8899069dbd12ef727f7d37970',
    'photo_tools': '7cb2a0bc59728f5ec972063da5960f12cdc349fb784dee9a52c6d329f71af809',
    'shared.locale': '4584de4a307c95e4c7b5ec75e67a79492ee66266c8331c7a3ea8ff2dc1f3d53e',
    'shared.menu': '0f2fa53f7ba602a07de40d27c3819c2c297e60eaa90bbcb1499a7260b039676b',
    'shared.quality': 'e619a1c7885833fe036abd69841b4d3ff1ede61cfea72e0d170015efe970dff1',
    'shared.movie': '9e6fa64cda0c2b5021404cf60372323e0a9beffd095670f6d64d55912e0114b6'
}

# The published form: per-mask private plan digests composed from the
# 2026-11-28 release files (docs/releases/wlm-current-20261128-manifest.json
# pins the exact plugin hashes; the per-mask values are derived from those
# files).  The release merges records at catalog period, so these digests
# equal SELECTION_SHA256; the repacked card set of the shared bundle must
# match these literals exactly.
REPACKED_SHA256 = {
    1: 'd0e745aad9caf3b7819bd9230af06c8ce9a13d6ea39ecc517aa4934cd23ae2c9',
    2: '0f3ebf36bc3a449d49b9f2c6e67edfde24c13a77fa84b71cb39df589c6d3ef95',
    3: 'f9ef131de6eb30f94b6f8e75a97e05e059c02a7e21b867829455fe3ad50e2e7d',
    4: '8cccd3164dc36056d54eece6cbddb6972487f6087b39e15f69f5556bf454148c',
    5: '2762e2f5e11fd04f5fdca539deb8a0e9ab226fda2377775edc636bc9d1780dc9',
    6: '0736050d905e5a837eaa02104626ca26f2ad26847bfa9631f1cd9b8cd67b723d',
    7: '16e5801f5d3842ccbab628210d905c1536f98e894adcc8e58ca6f28f94636327',
    8: 'd0d70305a420991d6223feffdcc81204700b10e1b8fca034f10e584454e1fcf0',
    9: '1b478731ff11059ebf2e1c9c5e7c3933fa1cdd3a5ea95dec746a24d68110e834',
    10: '13b6d2c5aecfcae13ac8710d61ca56bf0abca8f950623e69a762c561ec17b0cc',
    11: '018bcb445b60141bd3fe85d3e8f137b780c294248f23883ef6a4ca5dadc3aad0',
    12: '0cf513c1a48bbca570750ef1bf04d2f43915f6701d97b786e2c38cfea32dfea4',
    13: '0ee17c95346bfd3c6a0606d5c2e649961547c8dd40b6f753f9b17345bf3ee58c',
    14: '3878fec65ce26da7b2bda579bb9055d8275b8d90419496c985f91fe644d7f795',
    15: 'b2531c18015c9309d15d57f3b5d5c55ad5bcac608d189fc7f12eb0a263046537',
    16: '7cc4a6ca6e46787c1917712bb29c930b30cea2461c941bd99d72926cb9c4c82d',
    17: '7304b4821d01cd17eb9d55b717c9da603b0c4984b1bb36d1c328d548518009d4',
    18: '492e45d2017c72a3e1f1bca84216ed3b902a4bd8c39dafc81fa660e4647676bf',
    19: 'b53bdb30eef4490f5dd69e652532970e603c417c82dd89bce50d77511f8bcbbe',
    20: 'cdd5b18fca1a66c87f0b4b3768d6709b49a1715f22cfe2f94ede097d240caba2',
    21: '2d83d48ac48b8aa4c35160f05877e2c6f499eb2f5ee89cf79d8a7b507af3e843',
    22: 'dd07e6f4805eaefb44b31022b1a4d291230d1fd37aa10708416f96d3b3de36ec',
    23: 'c50de5b2db9100bc0a3b1beb1e9d1d081768ebfafe273388e97ad8a0b4f825d3',
    24: 'fee3474429c15e61a6ca5afa84a93a22a893b550d318f7168d7cdf113e068195',
    25: '40d38ddf1b1ef736212dbeb01c6fc5143db20bb5c34e5ac6f11a7dc399a627f9',
    26: 'f2d0e3f6d33bf06cb57a796e0d6c1c742fee1c47ed8ad78a482dcbe5d39d586c',
    27: '8de7ffcb5630cb7139637f68dc60eb9209273b249d08f093be7b4287adfbcebc',
    28: 'c8f3fd1f60bfcad4770088dc60bd5ec49f0ce3f74bb7027707d9e14c7f653f1c',
    29: '6b26be32b52f0651b2ff040f69f7bdbb56b5fb259fe5e087cb92b394d8ab5f9a',
    30: '1910b5b25bf522d0328d4611a58a1b095f4cc251a204a6e2a1e04f9a1fc101c9',
    31: 'a10703bc87f89788117d6840b214dba9850a2934d387112ec243495a3c7120ac'
}


class ReleaseBaseline(unittest.TestCase):
    maxDiff = None

    @unittest.skipUnless(MANIFEST.exists(), 'rebuilt components manifest required')
    def test_the_baseline_shape_is_pinned(self):
        # The literals themselves are the pinned record; guard their shape
        # so a truncated edit cannot pass silently.
        self.assertEqual(len(SELECTION_SHA256), 31)
        self.assertEqual(sorted(SELECTION_SHA256), list(range(1, 32)))
        self.assertEqual(len(REPACKED_SHA256), 31)
        self.assertEqual(sorted(REPACKED_SHA256), list(range(1, 32)))
        self.assertEqual(len(COMPONENT_SHA256), 9)

    @unittest.skipUnless(MANIFEST.exists(), 'rebuilt components manifest required')
    def test_selection_digests_match_the_release_baseline(self):
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual({r['mask']: r['sha256'] for r in manifest['selections']},
                         SELECTION_SHA256)

    @unittest.skipUnless(MANIFEST.exists(), 'rebuilt components manifest required')
    def test_component_digests_match_the_release_baseline(self):
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual({c['id']: c['sha256'] for c in manifest['components']},
                         COMPONENT_SHA256)


if __name__ == '__main__':
    unittest.main()
