"""Pin the WLM release baseline the shared.wlm bundle must reproduce.

The values below are the release-parity baseline captured from the
release chain manifest (build/current-wlm/components/manifest.json,
verified equal to the rebuilt fixture build/registry-final) before the
shared.wlm packaging topology changes.  Any later rebuild must stay
byte-identical: every per-mask private plan digest and every component
.wnc digest must match these literals exactly.  The rebuild comparison
in the shared bundle work imports SELECTION_SHA256 and COMPONENT_SHA256
from here, so the pin has a single maintained copy.
The baseline is two-tier: SELECTION_SHA256 pins the pre-repack
packaging invariant (the compositions of the components manifest, which
the packager itself enforces), while REPACKED_SHA256 pins the published
form (the compositions of the 2026-11-26 release files after record
coalescing, the letter of design Goal 2).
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

# The published form: per-mask private plan digests composed from the
# 2026-11-26 release files (build/current-wlm/final/FENESTRA) after record
# coalescing.  Record merging changes the capsule record tables, so these
# digests differ from SELECTION_SHA256 by design; the repacked card set of
# the shared bundle must match these literals exactly.
REPACKED_SHA256 = {
    1: 'b9cf03184250553d2179702ddd448ebc33176d430c14d17313a71e9bf0ed47f1',
    2: '8d5fa6262d16a1b4bc059410787ae3aee055c767d00099d84bbf8d98915fe18c',
    3: '1b7eb86d5699075d8c6b42c2b6ce09769d78851fcaee4055a391913bf7085d4b',
    4: '915dc90c79461aea8b1ed7e6f6bd32ea27ae1c6bfd7e37880c2c468dc3a6e512',
    5: '03d9a17184036ccd7015ca26263a21b764ce71785bc9ae78cf907988619f478e',
    6: '7467334f17cc0fc06a1cff04b1a06476eeb5b9022d394888a47f3a38a114f8b9',
    7: '8fd49a42ba6ead6eb4409a03f88a8619602af919cfd7342d85f20f757c2cc43c',
    8: 'bf793682178f6431553115e3f945a3c27790c95aad9b94450fce01b8f392e824',
    9: '7ee4939c10af48dbb91ed6d335727248636caa8a40eb91525f42de293cc39ed2',
    10: '532fbec6a588afd146bde51b064db3597af8ac00b2fd60762c17e3f4d34f19aa',
    11: '1c61825abc3c35a43b42697a0559b9c4f43a9d0a63be412303790921cacb11cf',
    12: '2213aa92934ea519af6bfe93508144f4081218b898e69246b655cb70755556f8',
    13: '105af983b72f52a1dcee2a8d80daa1a45318925d08069f118b543887c6764632',
    14: 'edaeaabe37fb09fcdbe004427e96a067666f83d3664e27b4ef8ca97d39140ca2',
    15: '6b4ac3238d4d81c2e9cc1ca82afcdc6eddda63e806e71bf999d68336c8c4d24d',
    16: '6760a3224f14c2c3f31d48307564d1375c66a8de3424d6d0afff28e0cd4d8956',
    17: 'a9e31b4cb8533494b07563469529f3412dcfb2dd8e509637868542e475950bf1',
    18: '168c9db4fd5a0a7ec4140516a39ccd2f2ab4fa37f6b7f68c3c58400f1f608849',
    19: 'ff932116eaada1a4cd6a724e503815df3eeec4cf9d78f19a283f65b04c69bd40',
    20: 'eba1b24a32383ae682089db629330155375a1578a3d891591eee4a6d1f9e418d',
    21: '642d0036042fe9b6affdd4e0416bbf9636306a804397a1edb1836e115dd3a5c1',
    22: '01676c902f534f33dea2de505868c216390b9f2d6422d13f4e51e023014b52ca',
    23: 'aac0548f31ee824ed1205b675784459b9491f61d85d09912600aa1647d93cdeb',
    24: 'e138b44ba4809a8b49e4aa00355fe128f2d627eccd27c164c08c051fb4711fb8',
    25: '32a16ddc8a536f86fbf1180c108226076cec35e9fa0c1972fdf6431ba1bbf733',
    26: 'a0875ff0ab82c4efff2fd98c3cd6460baa9aca659e27c0fa84606be88c2f6fa5',
    27: '4af087fe8f47a7865c504c2f18c1fdde1ca488801c52600232b1915a72f17fb8',
    28: '8b3992e58a69db650c0bfc3a5c68aabee5b21b0d784759f0ee4c3d712190cbf6',
    29: 'e5e295d1079522eda7fc894ee473c2d91c39cc57ea326b2c94b069106734b180',
    30: '6843861e57c1d3da637e0c530f5b5a23a3af3d636ce016536f3530fddfc70de7',
    31: '7b1337176800e5c29779f7ff49e867d17d6d98b15ebb1e58314b72f2c2dd8d2c'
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
