"""Pin the WLM release baseline the shared.wlm bundle must reproduce.

The values below are the release-parity baseline captured from the
release chain manifest (build/current-wlm/components/manifest.json,
verified equal to the rebuilt fixture build/registry-final) before the
shared.wlm packaging topology changes.  Any later rebuild must stay
byte-identical: every per-mask private plan digest and every component
.wnc digest must match these literals exactly.  The rebuild comparison
in the shared bundle work imports SELECTION_SHA256 and COMPONENT_SHA256
from here, so the pin has a single maintained copy.
"""
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

MANIFEST = ROOT / 'build/registry-final/components/manifest.json'

SELECTION_SHA256 = {
    1: '396791a6c13d134a03f7890b0eb027237ccb6b7b4cd47f0405b95846d8fcd7e1',
    2: '3bb2e9c765426b613a328929fa20581e617e9d14c642ba7041d0eb8e79642ad4',
    3: '68f3e5f79ab0eef4366984f5ff0f0721e12f6f2425a3fd315c3095b3e1a9970c',
    4: '8757250b71e9ca80c41d4d3fe0411450998b6a8d70ee83045143021b2e65b3c1',
    5: '799a9aadadf96a5bd5dbc63585333a01b90cf1e06056715bb547489a5d28c94b',
    6: '64ebe311f834a0b49a7f62d75c54b0cefa66183f4a6e4ec869cd0d1fa4a03090',
    7: '8d92f1c44593b7b43dbc48d9765dc1473b22cc4dc3805d6e6e10ab4c0047a932',
    8: 'f8cc0dabb001186dafc712d1430ee6087425ed884cc07e818d2f6f0c34d278c2',
    9: '44c27a4ee51ab5cadca6ef07d1f78dc573ad65ad6c653617121f55561588d3c2',
    10: 'eed8b27070aa6b50105db43bf48198539a6b492f7bce9004d8c1affe39dbc8f5',
    11: '0089a0fb635baea9f992249f236978205ddae042f2c124f48fcfc8ebddaac8b9',
    12: '0112dd4f36773cd721ec56e487c046d2b5ad7b0a40563e434fcb8d5aad35e0d0',
    13: 'e80feaadb6b86ee4b2e818b1ad35e50fd66a9ca0df0d3af7434db54e00dfc2da',
    14: '9a317166b4bc08b6353f96e3416c8b9bcb9e251b6bf09127b2106a4ba50a267f',
    15: '5c5fb57bf370fc7c2b2cdf1fd99bfc2b111d045318bc65b12b37c12160b5a539',
    16: '54bd5e6e5b85167593094384fec1be7f346a4af9301b2eb340e5fcac86bfdff1',
    17: 'c93f340d013e3db1a17597a96882464db22e27a8f7c5e79245fcf70e5f5e19ee',
    18: '0665f079cdf8f701b9219ff35daee17f6705a8a00c1c4158e575f41eb61ca1fe',
    19: 'f1542db11e38edf123d95a8e8f47de44cb76851cbdc25674de9f2b96308d3ea1',
    20: '2998c555e83cd58f94f6b7d69985ef686807c302af969800a0a1cc27b14b0afc',
    21: '7e038a280f046e14686550525e11ada9d1162e2d92bd8980b4c94847e6de7350',
    22: '1ae82ff98b52a63daf3acd3494ddf0c576a8db93cd7841d9069f665ce6895359',
    23: 'e00ffe53e4cbb51efefd58015119ecef798ef52288f17726a8d79060cbec5247',
    24: 'd7ee7608552004d8a913423be09b762df6ae947887e6e75c7fdcd43e86a8521d',
    25: 'a558623d48bf9f49db3c7e34ae651e34a5e7cd14630dae6eef029a166f153f24',
    26: '093e2c358672d76ad2c3bf19408ec52836ac80f85f4490cb1288baebed9c6e1c',
    27: 'e097bffbde966acd91b4c910cbc68f4219ee26d76fd7456866b0145ed4857338',
    28: '16088ba7699098495e4a67bcf26f8c6e75bebcc28eed5328fa4aa00d96b17377',
    29: 'ed9a00db28389af62b765a59c443368d1d36ddc2cc6534f59a713bd16820a000',
    30: '08ac323ed9084741ea765b86d9b20d7afcc0ff2fa53befa1a61ab1917b043d35',
    31: 'f52be264c3a7bdbfc4819f83896f0faad36ff8bdf175210b60e4a456e86362f1'
}

COMPONENT_SHA256 = {
    'framing': 'e3a5474e566d973e37ffe6602165b6a506aea2b1ca6910b46c7c71ff0790ad11',
    'prores': '957db32dffd30acfcca5fe9f1b12722ffa15f51cfc17b11e4ffa5007dc5b34e1',
    'h265': '19fa714ed8b3d90acab865aaa1a92298910f4c5eff7d023cc03ba15e86c8e013',
    'log_colour': 'ee1804b99fda56ff58900e3231d0e80cb978225f4b44283bfe68b4ee332b7fe8',
    'photo_tools': '64f8f948aa75d946b38c3a2e00e3880c73dc1f983769b86a34da0a8ebbde164e',
    'shared.locale': 'b4248c357ca49bd4c3a1ee046ebc89df17a6d62b60bd52519acf6f393fdb9c93',
    'shared.menu': '53ecdea2634c49a79bb8cfd51a9f03da4dac7f734f2b7a20a174a8290e5e458a',
    'shared.quality': 'b47f02b32b458161b4b7651662b71090dd14bee5bd622efc1996e24ef316f6a9',
    'shared.movie': '4256ef1aae262fd66ba62c25e80c8da2c44f1a38564c875a75d36c662a9c9165'
}


class ReleaseBaseline(unittest.TestCase):
    maxDiff = None

    @unittest.skipUnless(MANIFEST.exists(), 'rebuilt components manifest required')
    def test_the_baseline_shape_is_pinned(self):
        # The literals themselves are the pinned record; guard their shape
        # so a truncated edit cannot pass silently.
        self.assertEqual(len(SELECTION_SHA256), 31)
        self.assertEqual(sorted(SELECTION_SHA256), list(range(1, 32)))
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
