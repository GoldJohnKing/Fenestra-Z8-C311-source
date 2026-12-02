"""Reject component records that overlap pinned peer destinations.

Also pin the peer-corpus loaders themselves: the committed manifest's
flattening order, its target guard, the reserved arena slots and the
deduplicating bundle-decoding path of peer_destinations.  The manifest
enforcement cases pin the release-build check that keeps the committed
manifest in lockstep with the peer WLMs it pins.
"""
import hashlib
import json
import shutil
import sys
import tempfile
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
from z8_wlm_v051_validation import (PEER_ARENA, PEER_MANIFEST, REVOKED, peer_corpus_evidence,
                                    peer_destinations, peer_manifest_rows, read_peers,
                                    verify_peer_isolation, verify_peer_manifest,
                                    write_peer_manifest)

TARGET = bytes.fromhex(STOCK_SHA256)
REQUIRED = 7
MANIFEST = ROOT / 'host/data/peer-destinations-v051.json'
# The peer corpus in plugin order: the three published companions plus sp_af,
# which joined after the 2026-11-26 release.
PLUGINS = ('card_wav', 'cube_lut', 'portrait_video', 'sp_af')
PUBLISHED = ('card_wav', 'cube_lut', 'portrait_video')
PENDING = ('sp_af',)


def read_peer_rows():
    """Committed peer manifest as verify_peer_isolation rows."""
    manifest = json.loads(MANIFEST.read_text())
    return {name: {'spans': [(int(begin, 16), int(end, 16)) for begin, end in row['spans']]}
            for name, row in manifest.items()}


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
    def test_peer_corpus_evidence_reports_the_sorted_plugin_corpus(self):
        evidence = peer_corpus_evidence()
        self.assertEqual(sorted(evidence), ['plugins', 'sha256'])
        self.assertEqual(evidence['plugins'], list(PLUGINS))

    def test_committed_peer_rows_are_isolated(self):
        self.assertIsNone(verify_peer_isolation(read_peer_rows()))

    def test_overlapping_peer_records_are_rejected(self):
        rows = {'card_wav': {'spans': [(0x4032e244, 0x4032e248)]},
                'portrait_video': {'spans': [(0x4032e246, 0x4032e250)]}}
        with self.assertRaisesRegex(ValueError, 'card_wav.*portrait_video|portrait_video.*card_wav'):
            verify_peer_isolation(rows)

    def test_a_peer_record_in_a_core_slot_is_rejected(self):
        rows = {'card_wav': {'spans': [(0x408d0004, 0x408d0008)]}}
        with self.assertRaisesRegex(ValueError, '0x408d0004'):
            verify_peer_isolation(rows)

    def test_a_peer_record_in_a_v051_arena_page_is_rejected(self):
        rows = {'card_wav': {'spans': [(0x40960004, 0x40960008)]}}
        with self.assertRaisesRegex(ValueError, '0x40960004'):
            verify_peer_isolation(rows)

    def test_the_pinned_manifest_flattens_in_plugin_order(self):
        manifest = json.loads(MANIFEST.read_text())
        expected = [(int(begin, 16), int(end, 16))
                    for plugin in PLUGINS for begin, end in manifest[plugin]['spans']]
        self.assertEqual(read_peers(), expected)

    def test_manifest_spans_are_merged_intervals(self):
        manifest = json.loads(MANIFEST.read_text())
        for row in manifest.values():
            spans = [(int(begin, 16), int(end, 16)) for begin, end in row['spans']]
            self.assertEqual(spans, sorted(spans))
            for previous, current in zip(spans, spans[1:]):
                self.assertLess(previous[1], current[0])

    def test_read_peers_rejects_any_other_target(self):
        self.assertEqual(read_peers(bytes.fromhex(STOCK_SHA256)), read_peers())
        with self.assertRaisesRegex(ValueError, 'pinned peer manifest targets the published stock MAIN'):
            read_peers(b'\x11' * 32)

    def test_the_pinned_manifest_shape(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(set(manifest), set(PLUGINS))
        for row in manifest.values():
            self.assertEqual(set(row), {'spans'})
            self.assertTrue(row['spans'])
            for begin, end in row['spans']:
                self.assertLess(int(begin, 16), int(end, 16))

    def test_peer_arena_reserves_the_documented_slots(self):
        # whole peer slots stay reserved even where a variant records less
        expected = [(0x40940000, 0x40950000, 'card_wav'),
                    (0x409b0000, 0x409c0000, 'sp_af'),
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
        beta, beta_data = peer_component('beta', ((3, 1, 0x40952000),))
        expected = [(begin, end) for begin, end, _ in PEER_ARENA]
        expected += [(0x40955000, 0x40955004), (0x40956000, 0x40956004), (0x40952000, 0x40952004)]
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
                     for plugin in PLUGINS for begin, end in manifest[plugin]['spans']]
        corpus = peer_destinations(read_peers())
        self.assertEqual(corpus, expected)
        # The whole-slot reservations and the fine-grained manifest spans of
        # card_wav and sp_af overlap on purpose; both layers stay present.
        self.assertIn((0x40940000, 0x40950000), corpus)
        self.assertIn((0x409b0000, 0x409c0000), corpus)
        first = manifest['card_wav']['spans'][0]
        self.assertIn((int(first[0], 16), int(first[1], 16)), corpus)


def synthetic_peer_bundles(directory, names_and_selections):
    """Write tiny peer WLM blobs and return the decoded {path: bundle} mapping.

    Each entry is (name, selections) with selections as (mask, value, address)
    tuples; every selection contributes one 4-byte record span.
    """
    bundles = {}
    for name, selections in names_and_selections:
        variants = [dict(mask=mask, value=value,
                         capsule=encode([Patch(IMAGE, EXEC, address, bytes(4), b'\xa5\xa5\xa5\xa5')],
                                        1, REQUIRED, 0))
                    for mask, value, address in selections]
        blob = encode_component(name, 1, 0, 10, variants, target=TARGET, requires_id=REQUIRED)
        data = decode_component(blob, target=TARGET)
        path = Path(tempfile.mkdtemp(dir=directory)) / (name + '.wlm')
        path.write_bytes(blob)
        bundles[path] = {'components': [dict(data, data=blob,
                                             sha256=hashlib.sha256(blob).hexdigest(),
                                             variants=variants)]}
    return bundles


class PeerManifestEnforcement(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.holder = Path(tempfile.mkdtemp(prefix='peer-manifest-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(self.holder, ignore_errors=True))
        self.manifest = self.holder / 'peer-destinations.json'
        # Two plugins, deliberately unsorted addresses so sorting is observable.
        self.bundles = synthetic_peer_bundles(
            self.holder,
            [('alpha', ((3, 1, 0x40956000), (3, 2, 0x40955000))),
             ('beta', ((3, 1, 0x40952000),))])

    def test_rows_derive_merged_coverage_intervals(self):
        rows = peer_manifest_rows(self.bundles)
        self.assertEqual(set(rows), {'alpha', 'beta'})
        self.assertEqual(rows['alpha']['spans'], [(0x40955000, 0x40955004), (0x40956000, 0x40956004)])
        self.assertEqual(rows['beta']['spans'], [(0x40952000, 0x40952004)])

    def test_write_then_verify_round_trip(self):
        write_peer_manifest(self.bundles, self.manifest)
        document = json.loads(self.manifest.read_text())
        self.assertEqual(list(document), ['alpha', 'beta'])
        self.assertEqual(document['alpha']['spans'],
                         [['0x40955000', '0x40955004'], ['0x40956000', '0x40956004']])
        self.assertNotIn('sha256', document['alpha'])
        verify_peer_manifest(self.bundles, self.manifest)

    def test_verify_rejects_a_span_drift(self):
        write_peer_manifest(self.bundles, self.manifest)
        document = json.loads(self.manifest.read_text())
        document['alpha']['spans'][0][1] = '0x40955008'
        self.manifest.write_text(json.dumps(document, indent=2) + '\n')
        with self.assertRaisesRegex(ValueError, 'peer manifest differs for alpha'):
            verify_peer_manifest(self.bundles, self.manifest)

    def test_record_partitioning_does_not_matter_only_coverage(self):
        # One 8-byte record and two adjacent 4-byte records cover the same
        # bytes; a manifest written from either verifies against both.  This
        # is what keeps the manifest stable across the release repacking.
        def component_with(patches):
            capsule = encode(patches, 1, REQUIRED, 0)
            blob = encode_component('gamma', 1, 0, 10, [dict(mask=3, value=1, capsule=capsule)],
                                    target=TARGET, requires_id=REQUIRED)
            return dict(decode_component(blob, target=TARGET), data=blob)

        path = self.holder / 'gamma.wlm'
        merged = {path: {'components': [component_with(
            [Patch(IMAGE, EXEC, 0x40958000, bytes(8), b'\xa5' * 8)])]}}
        split = {path: {'components': [component_with(
            [Patch(IMAGE, EXEC, 0x40958000, bytes(4), b'\xa5' * 4),
             Patch(IMAGE, EXEC, 0x40958004, bytes(4), b'\xa5' * 4)])]}}
        write_peer_manifest(merged, self.manifest)
        verify_peer_manifest(merged, self.manifest)
        verify_peer_manifest(split, self.manifest)

    def test_verify_rejects_a_plugin_set_drift(self):
        write_peer_manifest(self.bundles, self.manifest)
        document = json.loads(self.manifest.read_text())
        document['gamma'] = document['beta']
        self.manifest.write_text(json.dumps(document, indent=2) + '\n')
        with self.assertRaisesRegex(ValueError, 'peer manifest plugins differ'):
            verify_peer_manifest(self.bundles, self.manifest)

    def test_verify_rejects_duplicate_peer_names(self):
        source = next(path for path in self.bundles if path.stem == 'alpha')
        bundle = self.bundles[source]
        first = Path(tempfile.mkdtemp(dir=self.holder)) / 'alpha.wlm'
        second = Path(tempfile.mkdtemp(dir=self.holder)) / 'alpha.wlm'
        first.write_bytes(source.read_bytes())
        second.write_bytes(source.read_bytes())
        with self.assertRaisesRegex(ValueError, 'duplicate peer names'):
            peer_manifest_rows({first: bundle, second: bundle})

    @unittest.skipUnless(all((ROOT / f'build/release-check/FENESTRA/{name}.wlm').exists()
                             for name in PUBLISHED),
                         'published release WLMs required')
    def test_the_committed_manifest_pins_the_published_release(self):
        from wlm_bundle import decode_bundle
        bundles = {ROOT / f'build/release-check/FENESTRA/{name}.wlm':
                   decode_bundle((ROOT / f'build/release-check/FENESTRA/{name}.wlm').read_bytes(),
                                 module_id=name, target=TARGET)
                   for name in PUBLISHED}
        # The published release predates sp_af.  Its three rows must still pin
        # exactly; the only plugin the committed manifest may carry beyond the
        # release is the pending one, whose row tests/test_sp_af_build.py pins
        # against the component the sp_af builder produces.
        committed = json.loads(PEER_MANIFEST.read_text())
        self.assertEqual(set(committed) - set(PUBLISHED), set(PENDING))
        published = self.holder / 'published-peer-manifest.json'
        published.write_text(json.dumps({name: committed[name] for name in PUBLISHED}, indent=2) + '\n',
                             encoding='utf-8')
        verify_peer_manifest(bundles, published)


if __name__ == '__main__':
    unittest.main()
