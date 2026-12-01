"""Guard the WLM packaging chain against stale records without shared_sites.

package_wlm_native_components must refuse a catalog whose catalog.json
carries no embedded shared_sites record, and package_z8_wlm_plugins must
project its summary from the components manifest.json it actually reads,
never from the live registry module.  The packager must emit the shared
bundle alongside the five feature WLMs, and every 31-mask recomposition
must read shared.wlm plus the chosen feature files.  The packaged
components manifest must also be directory-independent: provenance is
the catalog digest, never a path into the build tree.  The C-composer
verifier must consume that packed six-file set itself, decoding the card
bytes the host driver then composes.  The release verifier reads the card
topology from the manifest's own upgrade_group keys: a 'v051-five'
manifest composes the whole card, a 'shared-six' manifest composes only
that group while its companion rows stay identity and overlap checks.
No device is used; the C driver runs on the host.
"""
import hashlib
import json
from pathlib import Path
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True

from package_wlm_native_components import package_catalog, selected_inputs
from package_z8_wlm_plugins import build
from wlm_bundle import decode_bundle, encode_bundle
from wlm_native import compose_components, encode_component
from z8_native_profile import STOCK_SHA256
from z8_wlm_registry import SHARED_BUNDLE
from test_wlm_shared_baseline import REPACKED_SHA256, SELECTION_SHA256
from toolchain import host_compiler
from verify_wlm_native import verify
from verify_wlm_release import verify as verify_release

TARGET = bytes.fromhex(STOCK_SHA256)
REQUIRED = 7
NAMES = ('framing', 'prores', 'h265', 'log_colour', 'photo_tools')
# The post-pivot manifest topology: features embed nothing but their declared
# quality dependency; the shared bundle carries the other shared components.
PLUGIN_DEPENDENCIES = dict(framing=[], prores=['shared.quality'], h265=['shared.quality'],
                           log_colour=[], photo_tools=[])
FEATURE_SLOTS = dict(framing=0x40910000, prores=0x408e0000, h265=0x408f0000,
                     log_colour=0x40900000, photo_tools=0x40920000)
SHARED_SLOT = 0x408d0000
SENTINEL_SITES = dict(mov_sites='mov-sentinel', routes=['route-sentinel'],
                      refinements={'anamorphic': 'refinement-sentinel'})


def sha(data):
    return hashlib.sha256(data).hexdigest()


from wlm_fixtures import capsule, component, frontend


def feature_blobs():
    return {name: component(name, 1 << index, address=FEATURE_SLOTS[name], rank=index + 10)
            for index, name in enumerate(NAMES)}


def nine_component_blobs():
    """Synthetic blobs for every component the packaging model addresses."""
    blobs = feature_blobs()
    blobs.update({
        'shared.locale': component('shared.locale', 0, address=0x40930000, rank=90),
        'shared.menu': component('shared.menu', 0, address=0x40980000, rank=0),
        'shared.quality': component('shared.quality', 0, address=0x40a41000, rank=0),
        'shared.movie': component('shared.movie', 0, address=SHARED_SLOT, rank=100)})
    return blobs


def write_components_manifest(directory, blobs, include_sites=True):
    ids = (*NAMES, 'shared.locale', 'shared.menu', 'shared.quality', 'shared.movie')
    rows = [dict(id=name, file=name + '.wnc', bytes=len(blobs[name]), sha256=sha(blobs[name]))
            for name in ids]
    selections = []
    for mask in range(1, 32):
        chosen = [name for index, name in enumerate(NAMES) if mask & (1 << index)]
        # The card input set: the shared bundle first, then every chosen
        # feature with its own declared embeds.
        native = [blobs[name] for name in SHARED_BUNDLE]
        for name in chosen:
            native.extend(blobs[embed] for embed in [name, *PLUGIN_DEPENDENCIES[name]])
        private, _ = compose_components(native, target=TARGET, requires_id=REQUIRED)
        selections.append(dict(mask=mask, sha256=sha(private)))
    doc = dict(schema='fenestra.wlm-native-encoded-components/v1', suite='v051',
               target_main_sha256=TARGET.hex(), requires_id=hex(REQUIRED),
               components=rows, plugin_dependencies=dict(PLUGIN_DEPENDENCIES),
               selections=selections)
    if include_sites:
        doc['shared_sites'] = dict(SENTINEL_SITES)
    (directory / 'manifest.json').write_text(json.dumps(doc, indent=2) + '\n')


def write_frontends(directory):
    rows = []
    for index, name in enumerate(('shared', *NAMES)):
        data = frontend(extra=index)
        target = directory / 'frontends' / name
        target.mkdir(parents=True)
        (target / (name + '.frontend')).write_bytes(data)
        rows.append(dict(id=name, file=name + '.frontend', bytes=len(data), sha256=sha(data)))
    (directory / 'artifact-catalog.json').write_text(json.dumps(dict(frontends=rows), indent=2) + '\n')


class SelectedInputs(unittest.TestCase):
    """The packaging model: the shared bundle always contributes first."""

    def setUp(self):
        self.blobs = nine_component_blobs()

    def test_mask_1_is_the_shared_bundle_plus_framing(self):
        rows = selected_inputs(self.blobs, 1)
        self.assertEqual(rows, [self.blobs['shared.locale'], self.blobs['shared.menu'],
                                self.blobs['shared.movie'], self.blobs['framing']])

    def test_mask_31_carries_ten_rows_nine_unique(self):
        rows = selected_inputs(self.blobs, 31)
        self.assertEqual(rows, [self.blobs[name] for name in
                                ('shared.locale', 'shared.menu', 'shared.movie', 'framing',
                                 'prores', 'shared.quality', 'h265', 'shared.quality',
                                 'log_colour', 'photo_tools')])
        self.assertEqual(len(rows), 10)
        # quality rides twice: prores and h265 each declare it as an embed.
        self.assertEqual(rows.count(self.blobs['shared.quality']), 2)
        deduplicated = selected_inputs(self.blobs, 31, duplicates=False)
        self.assertEqual(deduplicated, [self.blobs[name] for name in
                                        ('shared.locale', 'shared.menu', 'shared.movie',
                                         'framing', 'prores', 'shared.quality', 'h265',
                                         'log_colour', 'photo_tools')])
        self.assertEqual(len(deduplicated), 9)


class CatalogPackagingChain(unittest.TestCase):
    @unittest.skipUnless((ROOT / 'build/baseline-registry/catalog/catalog.json').exists(),
                         'baseline registry catalog required')
    def test_a_catalog_without_shared_sites_is_refused(self):
        # Copy the baseline catalog and strip shared_sites in the copy, so the
        # case never depends on the working tree keeping the baseline stale.
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-catalog-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        stale = holder / 'stale-catalog'
        shutil.copytree(ROOT / 'build/baseline-registry/catalog', stale)
        doc = json.loads((stale / 'catalog.json').read_text(encoding='utf-8'))
        doc.pop('shared_sites', None)
        (stale / 'catalog.json').write_text(json.dumps(doc, indent=2) + '\n')
        out = holder / 'out'
        with self.assertRaisesRegex(ValueError, r'catalog\.json.*shared_sites'):
            package_catalog(stale, out)
        self.assertFalse(out.exists())

    @unittest.skipUnless((ROOT / 'build/registry-final/catalog/catalog.json').exists(),
                         'rebuilt registry catalog required')
    def test_a_catalog_whose_shared_sites_content_drifts_is_refused(self):
        # Copy the fixture and mutate one embedded registry value, so the
        # case pins the content comparison itself, never tree freshness.
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-drift-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        drift = holder / 'drift-catalog'
        shutil.copytree(ROOT / 'build/registry-final/catalog', drift)
        doc = json.loads((drift / 'catalog.json').read_text(encoding='utf-8'))
        doc['shared_sites']['registry']['routes'][0]['providers'] = ['framing']
        (drift / 'catalog.json').write_text(json.dumps(doc, indent=2) + '\n')
        out = holder / 'out'
        with self.assertRaisesRegex(ValueError, r'catalog\.json.*registry.*differs'):
            package_catalog(drift, out)
        self.assertFalse(out.exists())

    @unittest.skipUnless((ROOT / 'build/registry-final/catalog/catalog.json').exists(),
                         'rebuilt registry catalog required')
    def test_a_catalog_whose_embedded_audit_report_differs_is_refused(self):
        # Tamper one observed value in the embedded audit report: packaging
        # must recompute the audit and refuse the inconsistent catalog.
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-audit-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        drift = holder / 'drift-catalog'
        shutil.copytree(ROOT / 'build/registry-final/catalog', drift)
        doc = json.loads((drift / 'catalog.json').read_text(encoding='utf-8'))
        doc['shared_sites']['audit']['mov_sites']['0x40cebe3c']['records'] += 1
        (drift / 'catalog.json').write_text(json.dumps(doc, indent=2) + '\n')
        out = holder / 'out'
        with self.assertRaisesRegex(ValueError, r'audit'):
            package_catalog(drift, out)
        self.assertFalse(out.exists())

    @unittest.skipUnless((ROOT / 'build/registry-final/catalog/catalog.json').exists(),
                         'rebuilt registry catalog required')
    def test_the_packaged_manifest_carries_the_shared_set(self):
        # The generation derives from the packaged manifest's own shared
        # component rows, and the 31 packaged plans stay byte-identical to
        # the pinned release baseline: the pivot repacks, it never recomposes.
        from z8_wlm_registry import SHARED_BUNDLE
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-shared-set-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        out = holder / 'out'
        package_catalog(ROOT / 'build/registry-final/catalog', out)
        doc = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
        hashes = {row['id']: row['sha256'] for row in doc['components']}
        generation = sha(''.join(hashes[name] for name in SHARED_BUNDLE).encode('ascii'))
        self.assertEqual(doc['shared_set'], dict(id='shared', components=list(SHARED_BUNDLE),
                                                 generation=generation))
        self.assertEqual({row['mask']: row['sha256'] for row in doc['selections']},
                         SELECTION_SHA256)

    @unittest.skipUnless((ROOT / 'build/registry-final/catalog/catalog.json').exists(),
                         'rebuilt registry catalog required')
    def test_the_packaged_manifest_is_directory_independent(self):
        # Two differently named copies of one catalog must package to
        # byte-identical manifest.json files, so the record stays
        # reproducible across differently named build directories.
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-dual-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        source = ROOT / 'build/registry-final/catalog'
        digests = []
        for work in ('left-work', 'right-work'):
            catalog = holder / work / 'catalog'
            shutil.copytree(source, catalog)
            out = holder / work / 'out'
            package_catalog(catalog, out)
            text = (out / 'manifest.json').read_text(encoding='utf-8')
            doc = json.loads(text)
            self.assertNotIn('source_catalog', doc)
            self.assertNotIn(ROOT.as_posix(), text)
            self.assertEqual(doc['source_catalog_sha256'],
                             sha((catalog / 'catalog.json').read_bytes()))
            digests.append(sha(text.encode('utf-8')))
        self.assertEqual(digests[0], digests[1])


class PluginPackagingChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = Path(tempfile.mkdtemp(prefix='chain-inputs-'))
        blobs = nine_component_blobs()
        components = cls.inputs / 'components'
        components.mkdir()
        for name, blob in blobs.items():
            (components / (name + '.wnc')).write_bytes(blob)
        write_components_manifest(components, blobs)
        frontends = cls.inputs / 'frontend-set'
        write_frontends(frontends)
        cls.components = components
        cls.frontends = frontends

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.inputs, ignore_errors=True)

    def _new_output(self):
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-out-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        return holder / 'out'

    def test_the_summary_is_projected_from_the_packaged_manifest(self):
        out = self._new_output()
        report = build(self.components, self.frontends, out)
        self.assertEqual(sorted(report['shared_sites']),
                         ['mov_sites', 'refinements', 'routes'])
        self.assertEqual(report['shared_sites'], SENTINEL_SITES)
        written = json.loads((out / 'plugins.json').read_text(encoding='utf-8'))
        self.assertEqual(written['shared_sites'], SENTINEL_SITES)
        self.assertEqual([row['id'] for row in report['plugins']], ['shared', *NAMES])

    def test_a_manifest_without_shared_sites_is_refused(self):
        stale = Path(tempfile.mkdtemp(prefix='chain-stale-'))
        self.addCleanup(lambda: shutil.rmtree(stale, ignore_errors=True))
        shutil.copytree(self.components, stale / 'components')
        shutil.copytree(self.frontends, stale / 'frontends')
        doc = json.loads((stale / 'components' / 'manifest.json').read_text(encoding='utf-8'))
        del doc['shared_sites']
        (stale / 'components' / 'manifest.json').write_text(json.dumps(doc, indent=2) + '\n')
        out = self._new_output()
        with self.assertRaisesRegex(ValueError, r'manifest\.json.*shared_sites'):
            build(stale / 'components', stale / 'frontends', out)
        self.assertFalse(out.exists())

    def test_build_emits_the_shared_bundle_plus_five_feature_wlms(self):
        out = self._new_output()
        report = build(self.components, self.frontends, out)
        card = out / 'FENESTRA'
        self.assertEqual(sorted(path.name for path in card.iterdir()),
                         sorted(name + '.wlm' for name in ('shared', *NAMES)))
        shared = decode_bundle((card / 'shared.wlm').read_bytes(),
                               module_id='shared', target=TARGET)
        self.assertEqual(shared['module_id'], 'shared')
        self.assertEqual([row['id'] for row in shared['components']], list(SHARED_BUNDLE))
        self.assertEqual(shared['frontend'],
                         (self.frontends / 'frontends' / 'shared' / 'shared.frontend').read_bytes())
        embeds = dict(framing=['framing'], prores=['prores', 'shared.quality'],
                      h265=['h265', 'shared.quality'], log_colour=['log_colour'],
                      photo_tools=['photo_tools'])
        for name in NAMES:
            with self.subTest(name=name):
                decoded = decode_bundle((card / (name + '.wlm')).read_bytes(),
                                        module_id=name, target=TARGET)
                self.assertEqual([row['id'] for row in decoded['components']], embeds[name])
                self.assertEqual(decoded['frontend'],
                                 (self.frontends / 'frontends' / name / (name + '.frontend')).read_bytes())
        rows = {row['id']: row for row in report['plugins']}
        self.assertEqual(sorted(rows), sorted(('shared', *NAMES)))
        self.assertEqual(rows['shared']['file'], 'shared.wlm')
        self.assertEqual(rows['shared']['frontend_sha256'], shared['frontend_sha256'])
        manifest = json.loads((self.components / 'manifest.json').read_text(encoding='utf-8'))
        component_rows = {row['id']: row for row in manifest['components']}
        self.assertEqual([component['id'] for component in rows['shared']['components']],
                         list(SHARED_BUNDLE))
        self.assertEqual([component['sha256'] for component in rows['shared']['components']],
                         [component_rows[name]['sha256'] for name in SHARED_BUNDLE])

    def test_recomposition_reads_shared_plus_the_chosen_features(self):
        out = self._new_output()
        report = build(self.components, self.frontends, out)
        card = out / 'FENESTRA'
        manifest = json.loads((self.components / 'manifest.json').read_text(encoding='utf-8'))
        expected = {row['mask']: row['sha256'] for row in manifest['selections']}
        rows = {row['mask']: row for row in report['selections']}
        for mask in range(1, 32):
            with self.subTest(mask=mask):
                chosen = [name for index, name in enumerate(NAMES) if mask & (1 << index)]
                native = [row['data'] for name in ('shared', *chosen)
                          for row in decode_bundle((card / (name + '.wlm')).read_bytes(),
                                                   module_id=name, target=TARGET)['components']]
                private, _ = compose_components(native, target=TARGET, requires_id=REQUIRED)
                self.assertEqual(sha(private), expected[mask])
                self.assertEqual(rows[mask]['plugin_ids'], ['shared', *chosen])
                self.assertEqual(rows[mask]['private_plan_sha256'], expected[mask])


class VerifyWlmNativePlugins(unittest.TestCase):
    """The C-composer verifier reads the packed card set, not a components dir."""

    @classmethod
    def setUpClass(cls):
        (ROOT / 'build').mkdir(exist_ok=True)
        cls.holder = Path(tempfile.mkdtemp(prefix='chain-verify-', dir=ROOT / 'build'))
        # Same driver sources and flags as the wlm_native composition tests.
        cls.exe = cls.holder / ('driver.exe' if os.name == 'nt' else 'driver')
        clang = host_compiler('clang')
        command = [clang, '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-Wconversion',
                   '-Wshadow', '-Wno-misleading-indentation', '-I' + str(ROOT / 'include'),
                   *[str(ROOT / part) for part in ('tests/test_wlm_native_driver.c',
                                                   'src/wlm_native.c', 'src/memory.c',
                                                   'src/sha256.c')],
                   '-o', str(cls.exe)]
        subprocess.run(command, check=True, capture_output=True, timeout=45)
        # A synthetic card with the release topology: the shared bundle plus
        # the five features, quality riding only prores and h265.
        blobs = nine_component_blobs()
        embeds = dict(framing=['framing'], prores=['prores', 'shared.quality'],
                      h265=['h265', 'shared.quality'], log_colour=['log_colour'],
                      photo_tools=['photo_tools'])
        card = cls.holder / 'FENESTRA'
        card.mkdir()
        for index, name in enumerate(('shared', *NAMES)):
            ids = list(SHARED_BUNDLE) if name == 'shared' else embeds[name]
            blob = encode_bundle(frontend(extra=index), name,
                                 [blobs[component] for component in ids], TARGET)
            (card / (name + '.wlm')).write_bytes(blob)
        cls.card = card
        cls.blobs = blobs

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.holder, ignore_errors=True)

    def _new_output(self):
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-verify-out-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        return holder / 'out'

    def test_all_31_masks_from_the_packed_set_match_the_reference(self):
        out = self._new_output()
        report = verify(self.card, self.exe, out)
        self.assertTrue(report['passed'])
        self.assertEqual([row['mask'] for row in report['cases']], list(range(1, 32)))
        # Provenance is the digest of the six card files, in packing order.
        self.assertEqual(report['plugins_sha256'],
                         hashlib.sha256(b''.join(
                             hashlib.sha256((self.card / (name + '.wlm')).read_bytes()).digest()
                             for name in ('shared', *NAMES))).hexdigest())
        rows = {row['mask']: row for row in report['cases']}
        for mask in range(1, 32):
            with self.subTest(mask=mask):
                # The independent reference keeps the duplicated quality the
                # card model feeds: the verifier's deduplication must not
                # change the composed plan.
                chosen = [name for index, name in enumerate(NAMES) if mask & (1 << index)]
                native = [self.blobs[name] for name in SHARED_BUNDLE]
                for name in chosen:
                    native.extend(self.blobs[embed]
                                  for embed in [name, *PLUGIN_DEPENDENCIES[name]])
                expected, meta = compose_components(native, target=TARGET, requires_id=REQUIRED)
                row = rows[mask]
                self.assertTrue(row['passed'])
                self.assertEqual(row['sha256'], sha(expected))
                self.assertEqual(row['bytes'], len(expected))
                self.assertEqual(row['entries'], meta['entries'])
                self.assertEqual((out / (str(mask) + '.fnc')).read_bytes(), expected)
        # Component bytes leave the bundles once, cached one .wnc per unique id.
        self.assertEqual(sorted(path.name for path in out.glob('*.wnc')),
                         sorted(name + '.wnc' for name in
                                (*NAMES, 'shared.locale', 'shared.menu', 'shared.quality',
                                 'shared.movie')))
        self.assertEqual(sorted(path.name for path in out.glob('*.fnc')),
                         sorted(str(mask) + '.fnc' for mask in range(1, 32)))
        self.assertTrue((out / 'report.json').is_file())

    @unittest.skipUnless((ROOT / 'build/shared-wlm-chain/final/FENESTRA/shared.wlm').exists(),
                         'packed six-file set required')
    def test_the_packed_release_set_composes_the_pinned_baseline(self):
        # The final directory is the published form: record coalescing has
        # merged capsule records, so the digests to pin are the repacked
        # baseline (the 2026-11-26 release files), not the pre-repack
        # packaging invariant SELECTION_SHA256 covers.
        out = self._new_output()
        report = verify(ROOT / 'build/shared-wlm-chain/final/FENESTRA', self.exe, out)
        self.assertTrue(report['passed'])
        self.assertEqual({row['mask']: row['sha256'] for row in report['cases']},
                         REPACKED_SHA256)


# Pre-shared-wlm packaging topology, frozen as a historical fact (the registry
# values before the shared bundle pivot): every feature embedded all shared
# components it needed inside its own wlm, and prores/h265 also embedded
# shared.quality.  Kept verbatim so the equivalence proof below can replay the
# old card ownership model against the current one.
OLD_PACKAGING = {
    'framing': ('shared.locale', 'shared.menu', 'shared.movie'),
    'log_colour': ('shared.locale', 'shared.menu', 'shared.movie'),
    'photo_tools': ('shared.locale', 'shared.menu', 'shared.movie'),
    'prores': ('shared.locale', 'shared.menu', 'shared.quality', 'shared.movie'),
    'h265': ('shared.locale', 'shared.menu', 'shared.quality', 'shared.movie')}


# The two release card shapes the manifest's upgrade_group names select.
# A 'v051-five' feature embeds the shared components it needs, so the whole
# card (features plus companions) is one composition input list.  A
# 'shared-six' card carries them in shared.wlm: that group alone composes,
# and the companion rows stay identity and overlap checks.
FIVE_FILE_EMBEDS = {name: (name, *OLD_PACKAGING[name]) for name in NAMES}
SIX_FILE_EMBEDS = dict(shared=SHARED_BUNDLE, framing=('framing',),
                       prores=('prores', 'shared.quality'), h265=('h265', 'shared.quality'),
                       log_colour=('log_colour',), photo_tools=('photo_tools',))
COMPANION_EMBEDS = dict(cube_lut=('jpeg_lut',), card_wav=('card_wav',),
                        portrait_video=('portrait_video', 'shared.fxlog'))


def companion_blobs():
    """Standalone companion components with selector bits outside the feature mask.

    The bits answer only a selection that includes them, exactly like the
    real standalone plugins: decoding them for the overlap check needs the
    everything-installed selection, never the feature-group composition's.
    """
    return {
        'jpeg_lut': encode_component(
            'jpeg_lut', 1, 0x100, 200,
            [dict(mask=0x100, value=0x100, capsule=capsule(0x40b00000))],
            target=TARGET, requires_id=REQUIRED),
        'card_wav': encode_component(
            'card_wav', 1, 0x20, 201,
            [dict(mask=0x20, value=0x20, capsule=capsule(0x40b10000))],
            target=TARGET, requires_id=REQUIRED),
        'portrait_video': encode_component(
            'portrait_video', 1, 0x40, 202,
            [dict(mask=0x40, value=0x40, capsule=capsule(0x40b20000))],
            target=TARGET, requires_id=REQUIRED),
        'shared.fxlog': component('shared.fxlog', 0, address=0x40b30000, rank=203)}


def write_release_card(directory, embeds):
    """One .wlm per card entry, a distinct frontend in front of its components."""
    directory.mkdir(parents=True)
    blobs = {**nine_component_blobs(), **companion_blobs()}
    for index, (name, ids) in enumerate(embeds.items()):
        (directory / (name + '.wlm')).write_bytes(
            encode_bundle(frontend(extra=index), name, [blobs[i] for i in ids], TARGET))
    return blobs


def release_manifest(card, groups, required=REQUIRED):
    """A release manifest recorded from a card directory, rows in group order."""
    rows = []
    for name, group in groups.items():
        data = (card / (name + '.wlm')).read_bytes()
        rows.append(dict(file='FENESTRA/' + name + '.wlm', bytes=len(data), sha256=sha(data),
                         upgrade_group=group))
    return dict(schema='fenestra.z8-wlm-release/v1', stock_main_sha256=TARGET.hex(),
                requires_id=hex(required), plugins=rows)


FIVE_GROUPS = {name: 'v051-five' for name in FIVE_FILE_EMBEDS}
FIVE_GROUPS.update({name: 'companion' for name in COMPANION_EMBEDS})
SIX_GROUPS = {name: 'shared-six' for name in SIX_FILE_EMBEDS}
SIX_GROUPS.update({name: 'companion' for name in COMPANION_EMBEDS})


class VerifyWlmReleaseManifests(unittest.TestCase):
    """The release verifier reads the card topology from the manifest itself."""

    @classmethod
    def setUpClass(cls):
        cls.holder = Path(tempfile.mkdtemp(prefix='chain-release-'))
        cls.blobs = {**nine_component_blobs(), **companion_blobs()}
        cls.five = cls.holder / 'five' / 'FENESTRA'
        write_release_card(cls.five, {**FIVE_FILE_EMBEDS, **COMPANION_EMBEDS})
        cls.six = cls.holder / 'six' / 'FENESTRA'
        write_release_card(cls.six, {**SIX_FILE_EMBEDS, **COMPANION_EMBEDS})

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.holder, ignore_errors=True)

    def _new_output(self):
        (ROOT / 'build').mkdir(exist_ok=True)
        holder = Path(tempfile.mkdtemp(prefix='chain-release-out-', dir=ROOT / 'build'))
        self.addCleanup(lambda: shutil.rmtree(holder, ignore_errors=True))
        return holder / 'out'

    def test_a_v051_five_manifest_composes_the_whole_card(self):
        # The November 28 shape: every feature embeds the shared components
        # it needs, so the release composition is the whole card in one
        # input list and the cold scanner reads every file.
        out = self._new_output()
        report = verify_release(self.five, release_manifest(self.five, FIVE_GROUPS), out)
        views = [self.blobs[i] for name in NAMES for i in FIVE_FILE_EMBEDS[name]]
        views += [self.blobs[i] for ids in COMPANION_EMBEDS.values() for i in ids]
        expected, _ = compose_components(views, target=TARGET, requires_id=REQUIRED)
        self.assertEqual(report['schema'], 'fenestra.z8-wlm-release-verification/v1')
        self.assertEqual(report['plugin_count'], 8)
        self.assertEqual(report['input_component_views'], len(views))
        self.assertEqual(report['composition_sha256'], sha(expected))
        self.assertEqual((out / 'production.fnc').read_bytes(), expected)
        self.assertEqual(report['overlap_scope'],
                         'v051-five IMAGE pages versus companion IMAGE pages')
        self.assertEqual(report['overlapping_image_pages'], 0)
        self.assertEqual([row['scan_files'] for row in report['cold_scan']], [8, 8])
        self.assertEqual(len(list(out.glob('*.wnc'))), len(views))

    def test_a_shared_six_manifest_composes_only_that_group(self):
        # The packed shape: shared.wlm carries the shared components, the
        # shared-six group is the composition and the scanner input, and
        # the companion rows never join them.  Their selector bits sit
        # outside the feature mask, so the overlap check must decode under
        # the everything-installed selection.
        out = self._new_output()
        report = verify_release(self.six, release_manifest(self.six, SIX_GROUPS), out)
        views = [self.blobs[i] for i in SHARED_BUNDLE]
        for name in NAMES:
            views.extend(self.blobs[i] for i in (name, *PLUGIN_DEPENDENCIES[name]))
        expected, _ = compose_components(views, target=TARGET, requires_id=REQUIRED)
        whole, _ = compose_components(
            views + [self.blobs[i] for ids in COMPANION_EMBEDS.values() for i in ids],
            target=TARGET, requires_id=REQUIRED)
        self.assertNotEqual(sha(whole), sha(expected))
        self.assertEqual(report['plugin_count'], 9)
        self.assertEqual(report['input_component_views'], len(views))
        self.assertEqual(report['composition_sha256'], sha(expected))
        self.assertEqual((out / 'production.fnc').read_bytes(), expected)
        self.assertEqual(report['overlap_scope'],
                         'shared-six IMAGE pages versus companion IMAGE pages')
        self.assertEqual(report['overlapping_image_pages'], 0)
        self.assertEqual([row['scan_files'] for row in report['cold_scan']], [6, 6])
        self.assertEqual(len(list(out.glob('*.wnc'))), len(views))

    def test_a_manifest_that_mixes_or_names_unknown_groups_is_refused(self):
        rows = release_manifest(self.six, SIX_GROUPS)['plugins']
        base = release_manifest(self.six, SIX_GROUPS)
        with self.subTest(shape='mixed feature groups'):
            mixed = [dict(rows[0], upgrade_group='v051-five'), *rows[1:]]
            with self.assertRaisesRegex(ValueError, 'mixes five-file and six-file'):
                verify_release(self.six, dict(base, plugins=mixed), self._new_output())
        with self.subTest(shape='unknown group'):
            with self.assertRaisesRegex(ValueError, 'unknown upgrade_group'):
                verify_release(self.six, dict(base, plugins=[dict(rows[0], upgrade_group='v062-ten')]),
                               self._new_output())

    @unittest.skipUnless((ROOT / 'build/shared-wlm-chain/final/FENESTRA/shared.wlm').exists(),
                         'packed six-file set required')
    def test_the_packed_release_set_verifies_as_six_files(self):
        # Rows are recorded from the packed set itself, including the
        # requires_id its components carry: the shared-six group must
        # compose the pinned mask-31 repacked baseline, with the three
        # standalone files riding along as identity and overlap checks.
        card = ROOT / 'build/shared-wlm-chain/final/FENESTRA'
        required = decode_bundle((card / 'shared.wlm').read_bytes(),
                                 module_id='shared', target=TARGET)['components'][0]['requires_id']
        out = self._new_output()
        report = verify_release(card, release_manifest(card, SIX_GROUPS, required), out)
        self.assertEqual(report['plugin_count'], 9)
        self.assertEqual(report['input_component_views'], 10)
        self.assertEqual(report['composition_sha256'], REPACKED_SHA256[31])
        self.assertEqual(report['overlapping_image_pages'], 0)
        self.assertEqual([row['scan_files'] for row in report['cold_scan']], [6, 6])


class OldVsNewModelEquivalence(unittest.TestCase):
    @unittest.skipUnless((ROOT / 'build/registry-final/components/manifest.json').exists(),
                          'rebuilt components manifest required')
    def test_both_packaging_models_compose_identical_plans(self):
        # The pivot changes which card files contribute each component, never
        # the composed plans: for every mask the old embedded model and the
        # new bundle model compose byte-identical private plans, equal to the
        # pinned release baseline.
        directory = ROOT / 'build/registry-final/components'
        doc = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
        blobs = {row['id']: (directory / row['file']).read_bytes()
                 for row in doc['components']}
        for row in doc['components']:
            self.assertEqual(sha(blobs[row['id']]), row['sha256'])
        target = bytes.fromhex(doc['target_main_sha256'])
        required = int(doc['requires_id'], 0)
        for mask in range(1, 32):
            with self.subTest(mask=mask):
                old_rows = selected_inputs(blobs, mask, dependencies=OLD_PACKAGING, shared=())
                new_rows = selected_inputs(blobs, mask)
                old_plan, _ = compose_components(old_rows, target=target, requires_id=required)
                new_plan, _ = compose_components(new_rows, target=target, requires_id=required)
                self.assertEqual(sha(old_plan), sha(new_plan))
                self.assertEqual(sha(new_plan), SELECTION_SHA256[mask])


if __name__ == '__main__':
    unittest.main()
