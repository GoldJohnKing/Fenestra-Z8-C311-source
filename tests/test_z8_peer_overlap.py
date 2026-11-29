"""Reject component records that overlap pinned peer destinations.

Also pin the peer-corpus loaders themselves: the committed manifest's
flattening order, its target guard, the reserved arena slots and the
deduplicating bundle-decoding path of peer_destinations.
"""
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))

from build_wlm_native_components import verify_collection
from wlm_native import encode_component, decode_component
from z8_native_arena import ARENA_END
from z8_native_capsule import EXEC, IMAGE, Patch, encode, STOCK_SHA256
from z8_wlm_native_recipes import NativeRecipe
from z8_wlm_v051_validation import PEER_ARENA, REVOKED, peer_destinations, read_peers

TARGET = bytes.fromhex(STOCK_SHA256)
REQUIRED = 7
MANIFEST = ROOT / 'host/data/peer-destinations-v051.json'


def peer_component(name, selections):
    """Encode a synthetic peer component with one 4-byte record per selection."""
    variants = [dict(mask=mask, value=value,
                     capsule=encode([Patch(IMAGE, EXEC, address, bytes(4), b'\xa5\xa5\xa5\xa5')],
                                    1, REQUIRED, 0))
                for mask, value, address in selections]
    blob = encode_component(name, 1, 0, 10, variants, target=TARGET, requires_id=REQUIRED)
    data = decode_component(blob, target=TARGET)
    return blob, data


class PeerOverlap(unittest.TestCase):
    def test_record_inside_peer_span_is_rejected(self):
        spans = json.loads((ROOT / 'host/data/peer-destinations-v051.json').read_text())
        begin, end = (int(value, 16) for value in spans['card_wav']['spans'][0])
        record = encode([Patch(IMAGE, EXEC, begin, bytes(4), b'\x01' * 4)], 1, 0)
        with self.assertRaises(ValueError) as caught:
            verify_collection(b'', NativeRecipe(1, b'', (), {}), {'photo_tools': record},
                              peer_spans=((begin, end),))
        text = str(caught.exception)
        self.assertIn('photo_tools record at', text)
        self.assertIn(f'{begin:#x}', text)
        self.assertIn(f'overlaps peer destination {begin:#x}-{end:#x}', text)

    def test_disjoint_record_is_accepted(self):
        record = encode([Patch(IMAGE, EXEC, 0x40920000, bytes(4), b'\x01' * 4)], 1, 0)
        report = verify_collection(b'', NativeRecipe(1, b'', (), {}), {'photo_tools': record},
                                    peer_spans=((0x4032e130, 0x4032e134),))
        self.assertEqual(report['records'], 1)

    def test_endpoint_touching_records_are_not_overlaps(self):
        spans = json.loads((ROOT / 'host/data/peer-destinations-v051.json').read_text())
        begin, end = (int(value, 16) for value in spans['card_wav']['spans'][0])
        before = encode([Patch(IMAGE, EXEC, begin - 4, bytes(4), b'\x01' * 4)], 1, 0)
        after = encode([Patch(IMAGE, EXEC, end, bytes(4), b'\x01' * 4)], 1, 0)
        recipe = NativeRecipe(1, b'', (), {})
        report = verify_collection(b'', recipe, {'photo_tools': before},
                                    peer_spans=((begin, end),))
        self.assertEqual(report['records'], 1)
        report = verify_collection(b'', recipe, {'photo_tools': after},
                                    peer_spans=((begin, end),))
        self.assertEqual(report['records'], 1)


class PinnedManifest(unittest.TestCase):
    def test_the_pinned_manifest_flattens_in_plugin_order(self):
        manifest = json.loads(MANIFEST.read_text())
        expected = [(int(begin, 16), int(end, 16))
                    for plugin in ('card_wav', 'cube_lut', 'portrait_video')
                    for begin, end in manifest[plugin]['spans']]
        self.assertEqual(read_peers(), expected)

    def test_manifest_spans_keep_duplicates(self):
        manifest = json.loads(MANIFEST.read_text())
        cube = [tuple(span) for span in manifest['cube_lut']['spans']]
        counts = {span: cube.count(span) for span in set(cube)}
        self.assertTrue(any(count > 1 for count in counts.values()))
        flat = read_peers()
        for (begin, end), count in counts.items():
            self.assertEqual(flat.count((int(begin, 16), int(end, 16))), count)

    def test_read_peers_accepts_the_stock_target(self):
        self.assertEqual(read_peers(bytes.fromhex(STOCK_SHA256)), read_peers())

    def test_read_peers_rejects_any_other_target(self):
        with self.assertRaisesRegex(ValueError, 'pinned peer manifest targets the published stock MAIN'):
            read_peers(b'\x11' * 32)

    def test_the_pinned_manifest_shape(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(set(manifest), {'card_wav', 'cube_lut', 'portrait_video'})
        for row in manifest.values():
            self.assertRegex(row['sha256'], r'^[0-9a-f]{64}$')
            self.assertTrue(row['spans'])
            for begin, end in row['spans']:
                self.assertLess(int(begin, 16), int(end, 16))

    def test_peer_arena_reserves_the_documented_slots(self):
        expected = [(0x40940000, 0x40950000, 'card_wav'),
                    (0x40b60000, 0x40b80000, 'z8.photo.menu'),
                    (0x40bcf000, 0x40bd0000, 'fxlog'),
                    (0x40be0000, 0x40be6000, 'portrait_video'),
                    (REVOKED, ARENA_END, 'loader revocation')]
        self.assertEqual(PEER_ARENA, tuple(expected))
        spans = [(begin, end) for begin, end, _ in PEER_ARENA]
        self.assertEqual(spans, sorted(spans))
        for index, (begin, end) in enumerate(spans[1:], start=1):
            self.assertLessEqual(spans[index - 1][1], begin)

    def test_list_input_appends_after_the_reserved_arena(self):
        self.assertEqual(peer_destinations([(0x10, 0x20), (0x30, 0x40)]),
                         [(begin, end) for begin, end, _ in PEER_ARENA] + [(0x10, 0x20), (0x30, 0x40)])

    def test_an_empty_dict_yields_only_the_reserved_arena(self):
        self.assertEqual(peer_destinations({}),
                         [(begin, end) for begin, end, _ in PEER_ARENA])

    def test_dict_input_decodes_every_variant_of_each_unique_component(self):
        # alpha ships in both bundles; its decoded spans must contribute once,
        # while each of its two variant selections still contributes its own span.
        alpha, alpha_data = peer_component('alpha', ((3, 1, 0x40955000), (3, 2, 0x40956000)))
        beta, beta_data = peer_component('beta', ((3, 1, 0x40957000),))
        expected = [(begin, end) for begin, end, _ in PEER_ARENA]
        expected += [(0x40955000, 0x40955004), (0x40956000, 0x40956004), (0x40957000, 0x40957004)]
        bundles = {'a.wlm': {'components': [dict(alpha_data, data=alpha)]},
                   'b.wlm': {'components': [dict(alpha_data, data=alpha),
                                            dict(beta_data, data=beta)]}}
        corpus = peer_destinations(bundles)
        self.assertEqual(corpus, expected)
        self.assertEqual(corpus.count((0x40955000, 0x40955004)), 1)
        self.assertEqual(corpus.count((0x40956000, 0x40956004)), 1)

    def test_the_default_corpus_composes_arena_plus_manifest(self):
        manifest = json.loads(MANIFEST.read_text())
        expected = [(begin, end) for begin, end, _ in PEER_ARENA]
        expected += [(int(begin, 16), int(end, 16))
                     for plugin in ('card_wav', 'cube_lut', 'portrait_video')
                     for begin, end in manifest[plugin]['spans']]
        corpus = peer_destinations(read_peers())
        self.assertEqual(corpus, expected)
        # The whole-slot reservation and the fine-grained manifest spans of
        # card_wav overlap on purpose; both layers stay present.
        self.assertIn((0x40940000, 0x40950000), corpus)
        first = manifest['card_wav']['spans'][0]
        self.assertIn((int(first[0], 16), int(first[1], 16)), corpus)


if __name__ == '__main__':
    unittest.main()
