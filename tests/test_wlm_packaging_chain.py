"""Guard the WLM packaging chain against stale records without shared_sites.

package_wlm_native_components must refuse a catalog whose catalog.json
carries no embedded shared_sites record, and package_z8_wlm_plugins must
project its summary from the components manifest.json it actually reads,
never from the live registry module.  The packaged components manifest
must also be directory-independent: provenance is the catalog digest,
never a path into the build tree.  No device or native invocation.
"""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
sys.dont_write_bytecode = True

from package_wlm_native_components import package_catalog
from package_z8_wlm_plugins import build
from wlm_native import compose_components, encode_component
from z8_native_capsule import Patch, IMAGE, EXEC, encode
from z8_native_profile import STOCK_SHA256

TARGET = bytes.fromhex(STOCK_SHA256)
REQUIRED = 7
NAMES = ('framing', 'prores', 'h265', 'log_colour', 'photo_tools')
FEATURE_SLOTS = dict(framing=0x40910000, prores=0x408e0000, h265=0x408f0000,
                     log_colour=0x40900000, photo_tools=0x40920000)
SHARED_SLOT = 0x408d0000
SENTINEL_SITES = dict(mov_sites='mov-sentinel', routes=['route-sentinel'],
                      refinements={'anamorphic': 'refinement-sentinel'})


def sha(data):
    return hashlib.sha256(data).hexdigest()


def frontend():
    data = bytearray(156)
    data[:8] = b'FENESTRA'
    struct.pack_into('<4I', data, 8, 3, 128, 1, 1)
    data[24:56] = TARGET
    struct.pack_into('<5IQ', data, 88, len(data), 4096, 0, 1, 0, 0)
    struct.pack_into('<I', data, 116, 1)
    struct.pack_into('<2I', data, 120, 32768, 4096)
    struct.pack_into('<6I', data, 128, 0, 152, 4, 4096, 5, 4096)
    data[152:156] = bytes.fromhex('c0035fd6')
    data[56:88] = hashlib.sha256(data[128:]).digest()
    return bytes(data)


def capsule(address):
    return encode([Patch(IMAGE, EXEC, address, bytes(4), bytes.fromhex('c0035fd6'))],
                  1, REQUIRED, address)


def feature_blobs():
    return {name: encode_component(name, 1, 1 << index, index + 10,
                                   [dict(mask=0, value=0, capsule=capsule(FEATURE_SLOTS[name]))],
                                   target=TARGET, requires_id=REQUIRED)
            for index, name in enumerate(NAMES)}


def shared_blob():
    return encode_component('shared.movie', 1, 0, 100,
                            [dict(mask=0, value=0, capsule=capsule(SHARED_SLOT))],
                            target=TARGET, requires_id=REQUIRED)


def write_components_manifest(directory, blobs, include_sites=True):
    rows = [dict(id=name, file=name + '.wnc', bytes=len(blobs[name]), sha256=sha(blobs[name]))
            for name in (*NAMES, 'shared.movie')]
    selections = []
    for mask in range(1, 32):
        chosen = [name for index, name in enumerate(NAMES) if mask & (1 << index)]
        native = [blob for name in chosen for blob in (blobs[name], blobs['shared.movie'])]
        private, _ = compose_components(native, target=TARGET, requires_id=REQUIRED)
        selections.append(dict(mask=mask, sha256=sha(private)))
    doc = dict(schema='fenestra.wlm-native-encoded-components/v1', suite='v051',
               target_main_sha256=TARGET.hex(), requires_id=hex(REQUIRED),
               components=rows, plugin_dependencies={name: ['shared.movie'] for name in NAMES},
               selections=selections)
    if include_sites:
        doc['shared_sites'] = dict(SENTINEL_SITES)
    (directory / 'manifest.json').write_text(json.dumps(doc, indent=2) + '\n')


def write_frontends(directory):
    rows = []
    for name in NAMES:
        data = frontend()
        target = directory / 'frontends' / name
        target.mkdir(parents=True)
        (target / (name + '.frontend')).write_bytes(data)
        rows.append(dict(id=name, file=name + '.frontend', bytes=len(data), sha256=sha(data)))
    (directory / 'artifact-catalog.json').write_text(json.dumps(dict(frontends=rows), indent=2) + '\n')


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
        blobs = {**feature_blobs(), 'shared.movie': shared_blob()}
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
        self.assertEqual(len(report['plugins']), len(NAMES))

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


if __name__ == '__main__':
    unittest.main()
