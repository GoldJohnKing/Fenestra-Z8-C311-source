"""Reject component records that overlap pinned peer destinations."""
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))

from build_wlm_native_components import verify_collection
from z8_native_capsule import EXEC, IMAGE, Patch, encode
from z8_wlm_native_recipes import NativeRecipe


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


if __name__ == '__main__':
    unittest.main()
