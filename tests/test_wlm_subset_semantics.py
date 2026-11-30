"""Pin the subset and migration semantics of the six-file WLM packaging.

The components below are synthetic but their variant tables mirror the
release tables measured from build/registry-final: shared.menu matches
(31, v) for v in 1..31, shared.locale (2, 0) and (2, 2), shared.movie
(0, 0), shared.quality (6, 2), (6, 4), (6, 6), and each feature
component carries its feature bit with a single (0, 0) variant.  No
build fixture is needed, so these cases pin the composition semantics
on their own: the shared bundle plus any non-empty feature subset
composes, the shared bundle alone fails loudly, features without the
shared bundle compose partially, and mixed old/new files dedup when the
shared bytes are identical.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
sys.dont_write_bytecode = True

from wlm_fixtures import TARGET, capsule, component
from wlm_native import compose_components, encode_component
from z8_native_capsule import decode
from z8_wlm_registry import BITS, COMPONENTS, RANKS, SHARED_BUNDLE, SLOTS

REQUIRED = 7
# Capsule addresses: registry slots where the registry defines one,
# synthetic bases otherwise.  Every variant record sits at its own
# 4-byte-aligned address, so chosen variants never overlap and capsule
# entries stay unique across every selection.
MENU_BASE = 0x40980000
QUALITY_BASE = 0x40a41000
LOCALE_BASE = SLOTS['shared.locale']
MOVIE_BASE = SLOTS['shared.movie']
CARD_WAV_ADDRESS = 0x40b00000
# The release variant tables (see the module docstring).
MENU_TABLE = tuple((31, value) for value in range(1, 32))
LOCALE_TABLE = ((2, 0), (2, 2))
MOVIE_TABLE = ((0, 0),)
QUALITY_TABLE = ((6, 2), (6, 4), (6, 6))


def shared_like_components():
    """Build the synthetic nine-component set with the release tables.

    The feature components come from wlm_fixtures.component with their
    registry bit, slot and rank.  Each shared component packs the
    variant table above into one encode_component call, and every
    variant capsule is a single record at its own non-overlapping
    synthetic address, so whichever variant a selection chooses, the
    composed patches and capsule entries never collide.
    """
    blobs = {name: component(name, BITS[name], address=SLOTS[name], rank=RANKS[name])
             for name in COMPONENTS}
    shared = (('shared.menu', MENU_TABLE, MENU_BASE),
              ('shared.locale', LOCALE_TABLE, LOCALE_BASE),
              ('shared.movie', MOVIE_TABLE, MOVIE_BASE),
              ('shared.quality', QUALITY_TABLE, QUALITY_BASE))
    for name, table, base in shared:
        variants = [dict(mask=mask, value=value, capsule=capsule(base + 4 * index))
                    for index, (mask, value) in enumerate(table)]
        blobs[name] = encode_component(name, 1, 0, RANKS[name], variants,
                                       target=TARGET, requires_id=REQUIRED)
    return blobs


class SubsetSemantics(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.blobs = shared_like_components()

    def test_shared_bundle_with_any_feature_subset_composes(self):
        # Masks 1, 2, 16 and 31 are the required minimum; the loop pins
        # every non-empty subset, which is the documented install rule.
        trio = [self.blobs[name] for name in SHARED_BUNDLE]
        for mask in range(1, 32):
            chosen = [name for name in COMPONENTS if mask & BITS[name]]
            package, report = compose_components(
                trio + [self.blobs[name] for name in chosen],
                target=TARGET, requires_id=REQUIRED)
            self.assertIsNotNone(package, mask)
            self.assertEqual(report['selection'], mask)
            self.assertEqual(set(report['components']),
                             set(chosen) | set(SHARED_BUNDLE), mask)

    def test_shared_bundle_alone_fails_loudly(self):
        # shared.wlm alone leaves the feature selection at 0, and no
        # shared.menu variant (31, v) with v >= 1 matches 0: zero
        # matches is the loud whole-group failure the install rules
        # rely on (the cold composer reports FX_CAPABILITY).
        rows = [self.blobs[name] for name in SHARED_BUNDLE]
        with self.assertRaisesRegex(ValueError, 'no unique component variant'):
            compose_components(rows, target=TARGET, requires_id=REQUIRED)

    def test_features_without_shared_bundle_compose_partially(self):
        # Accepted limitation, design doc section 8a
        # (docs/superpowers/specs/2026-11-30-shared-wlm-design.md): when
        # feature wlm files are present but shared.wlm is missing, the
        # composition succeeds and applies the feature and quality
        # records only.  The locale, menu and movie records stay absent,
        # so the features run degraded instead of failing cleanly.  This
        # test pins that behavior as accepted; it is not a bug to fix.
        rows = [self.blobs[name] for name in COMPONENTS]
        rows.append(self.blobs['shared.quality'])
        package, report = compose_components(rows, target=TARGET, requires_id=REQUIRED)
        self.assertIsNotNone(package)
        self.assertEqual(set(report['components']), set(COMPONENTS) | {'shared.quality'})
        self.assertFalse(set(SHARED_BUNDLE) & set(report['components']))
        # Exactly the six present records apply: one patch per capsule,
        # and none of the addresses belongs to the shared trio.
        quality = QUALITY_BASE + 4 * QUALITY_TABLE.index((6, 6))
        expected = {SLOTS[name] for name in COMPONENTS} | {quality}
        self.assertEqual({patch.address for patch in decode(package)['patches']},
                         expected)

    def test_mixed_old_and_new_files_dedup_to_unique_components(self):
        # Migration: an old five-family framing.wlm embeds framing plus
        # the same shared bytes the new shared.wlm carries.  Identical
        # bytes dedup, so the mixed card composes instead of being
        # rejected as a conflicting install.
        old_family = [self.blobs['framing'], *[self.blobs[name] for name in SHARED_BUNDLE]]
        new_shared = [self.blobs[name] for name in SHARED_BUNDLE]
        package, report = compose_components(old_family + new_shared,
                                             target=TARGET, requires_id=REQUIRED)
        self.assertIsNotNone(package)
        self.assertEqual(len(report['components']), 4)
        self.assertEqual(set(report['components']), {'framing'} | set(SHARED_BUNDLE))
        self.assertEqual(report['selection'], 1)

    def test_shared_bundle_with_bitless_component_still_fails(self):
        # All five features disabled plus shared present: an independent
        # card_wav-style component carries no feature bit, so the
        # selection stays 0 and shared.menu still matches nothing.  The
        # whole group fails the same loud way, independent plugins
        # included.
        standalone = component('card_wav', 0, address=CARD_WAV_ADDRESS, rank=50)
        rows = [self.blobs[name] for name in SHARED_BUNDLE] + [standalone]
        with self.assertRaisesRegex(ValueError, 'no unique component variant'):
            compose_components(rows, target=TARGET, requires_id=REQUIRED)


if __name__ == '__main__':
    unittest.main()
