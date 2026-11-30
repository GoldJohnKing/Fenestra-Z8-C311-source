"""Audit the shared-sites facts of a built native component catalog."""
import json
import shutil
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
import z8_native_capsule as capsule
import z8_wlm_registry as registry
import verify_shared_sites as audit

REPORT_KEYS = ['bridge_exports', 'capsules', 'mov_sites', 'quality_routing', 'refinements', 'routes']
IMAGE_BASE = 0x40160000


def _window(address, owner, purpose, size=4):
    """One recipe window shaped like OwnedWindow.metadata()."""
    return dict(offset=hex(address - IMAGE_BASE), address=hex(address), bytes=size, owner=owner,
                purpose=purpose, old_sha256='00' * 32, new_sha256='11' * 32)


def _hook_patch(address, old, new=b'\xaa\xaa\xaa\xaa'):
    return capsule.Patch(capsule.HOOK, capsule.INSTRUCTION, address, old, new)


def _movie_hooks():
    targets = dict(zip(registry.BRIDGE_EXPORT_NAMES, (0x408d0100, 0x408d0200)))
    return [_hook_patch(hook['address'], struct.pack('<I', hook['preimage']),
                        capsule.branch_word(hook['address'], targets[name]))
            for name, hook in zip(registry.BRIDGE_EXPORT_NAMES, registry.MOV_HOOKS)]


ROUTE_WINDOWS = [_window(site, registry.SHARED_VIDEO, f'shared native route {site:#x}')
                 for site, _ in registry.ROUTE_SITES]
TRAMPOLINE_WINDOWS = [_window(address, registry.SHARED_VIDEO, 'trampoline')
                      for address in (0x40980100, 0x40980140, 0x40980180)]
ROUTE_DETAIL = {'0x403a036c': {'target': '0x40980100',
                               'providers': {'framing': '0x40910000', 'photo_tools': '0x40920000'}},
                '0x4032dc64': {'target': '0x40980140',
                               'providers': {'quality': '0x40a41090', 'photo_tools': '0x40b84000'}},
                '0x4032dd34': {'target': '0x40980180',
                               'providers': {'quality': '0x40a41150', 'photo_tools': '0x40b84080'}}}
REFINEMENT_WINDOWS = [_window(site, 'framing', 'menu rows; help heading')
                       for site in registry.ANAMORPHIC_REFINEMENTS]
QUALITY_WINDOWS = [_window(site, owner, 'NCTG 24h: tier star')
                   for site, owner in registry.QUALITY_OWNER_ROUTING.items()]


def _controls_meta():
    controls = {registry.MOV_OWNER: dict(elf_sha256='22' * 32, entry='0x408d0168', exports=[
        dict(name='controls.video_open_hook', version=1, flags=1, address=0x408d0100),
        dict(name='controls.video_close_hook', version=1, flags=1, address=0x408d0200)])}
    for name in registry.COMPONENTS:
        exports = [dict(name=registry.MOVIE_OPEN_PREFIX + name, version=1, flags=1, address=0x100),
                   dict(name=registry.MOVIE_CLOSE_PREFIX + name, version=1, flags=1, address=0x200)]
        if name in registry.DEPENDENCIES:
            exports.append(dict(name=registry.DEPENDENCIES[name]['symbol'], version=1, flags=1, address=0x300))
        controls[name] = dict(elf_sha256='33' * 32, entry=hex(registry.SLOTS[name] + 0x168), exports=exports)
    return controls


class BaselineCatalog(unittest.TestCase):
    maxDiff = None

    @unittest.skipUnless((ROOT / 'build/baseline-audit/catalog/catalog.json').exists(), 'baseline catalog required')
    def test_the_baseline_catalog_passes_the_shared_sites_audit(self):
        report = audit.verify_catalog(ROOT / 'build/baseline-audit/catalog')
        self.assertEqual(sorted(report), REPORT_KEYS)
        self.assertEqual(sorted(report['mov_sites']),
                         sorted(hex(hook['address']) for hook in registry.MOV_HOOKS))
        self.assertEqual(sorted(report['routes']), sorted(hex(site) for site, _ in registry.ROUTE_SITES))
        self.assertEqual(report['bridge_exports'][registry.MOV_OWNER],
                         ['controls.video_open_hook', 'controls.video_close_hook'])


class PendingCatalogFile(unittest.TestCase):
    """verify_catalog audits the named catalog file; the default stays catalog.json."""

    @unittest.skipUnless((ROOT / 'build/baseline-audit/catalog/catalog.json').exists(),
                         'baseline catalog required')
    def test_a_pending_file_name_is_audited_while_the_final_name_is_absent(self):
        with tempfile.TemporaryDirectory(prefix='shared-sites-') as tmp:
            work = Path(tmp)
            shutil.copytree(ROOT / 'build/baseline-audit/catalog', work, dirs_exist_ok=True)
            pending = work / 'catalog.json.pending'
            pending.write_bytes((work / 'catalog.json').read_bytes())
            (work / 'catalog.json').unlink()
            report = audit.verify_catalog(work, catalog_file='catalog.json.pending')
        self.assertEqual(report, audit.verify_catalog(ROOT / 'build/baseline-audit/catalog'))

    @unittest.skipUnless((ROOT / 'build/baseline-audit/catalog/catalog.json').exists(),
                         'baseline catalog required')
    def test_the_default_catalog_file_name_stays_catalog_json(self):
        with tempfile.TemporaryDirectory(prefix='shared-sites-') as tmp:
            work = Path(tmp)
            shutil.copytree(ROOT / 'build/baseline-audit/catalog', work, dirs_exist_ok=True)
            (work / 'catalog.json').unlink()
            with self.assertRaises(FileNotFoundError):
                audit.verify_catalog(work)

    @unittest.skipUnless((ROOT / 'build/baseline-audit/catalog/catalog.json').exists(),
                         'baseline catalog required')
    def test_the_cli_audits_the_default_catalog_file(self):
        with tempfile.TemporaryDirectory(prefix='shared-sites-') as tmp:
            work = Path(tmp)
            shutil.copytree(ROOT / 'build/baseline-audit/catalog', work, dirs_exist_ok=True)
            with redirect_stdout(StringIO()):
                self.assertEqual(audit.main(['--catalog', str(work)]), 0)
            (work / 'catalog.json').unlink()
            with self.assertRaises(FileNotFoundError):
                audit.main(['--catalog', str(work)])


class MovRecords(unittest.TestCase):
    def test_both_registry_hooks_pass(self):
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9',
                                                    capsule.branch_word(0x40cebe3c, 0x408d0100)),
                                        _hook_patch(0x40ceef10, b'\xf4\x0f\x1e\xf8',
                                                    capsule.branch_word(0x40ceef10, 0x408d0200))]}
        self.assertIsNone(audit.check_mov_records(patches))

    def test_a_covering_record_from_a_foreign_owner_is_rejected(self):
        patches = {'framing': [capsule.Patch(capsule.HOOK, capsule.INSTRUCTION, 0x40cebe38,
                                             bytes(4) + b'\x68\x02\x00\xf9',
                                             bytes(4) + capsule.branch_word(0x40cebe3c, 0x408d0100))]}
        with self.assertRaisesRegex(ValueError, 'framing'):
            audit.check_mov_records(patches)

    def test_a_covering_record_with_the_wrong_preimage_is_rejected(self):
        patches = {registry.MOV_OWNER: [capsule.Patch(capsule.HOOK, capsule.INSTRUCTION, 0x40cebe38,
                                                      bytes(8), bytes(8))]}
        with self.assertRaisesRegex(ValueError, '0x40cebe3c'):
            audit.check_mov_records(patches)

    def test_other_movie_records_do_not_disturb_the_hook_check(self):
        image = capsule.Patch(capsule.IMAGE, capsule.EXEC, registry.SLOTS[registry.MOV_OWNER],
                              bytes(16), bytes(16))
        self.assertIsNone(audit.check_mov_records({registry.MOV_OWNER: [image, *_movie_hooks()]}))

    def test_a_foreign_owner_at_a_mov_site_is_rejected(self):
        patches = {'framing': [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9')]}
        with self.assertRaisesRegex(ValueError, 'framing'):
            audit.check_mov_records(patches)

    def test_a_wrong_preimage_is_rejected(self):
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, bytes(4))]}
        with self.assertRaisesRegex(ValueError, '0x40cebe3c'):
            audit.check_mov_records(patches)

    def test_a_missing_mov_site_is_rejected(self):
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9',
                                                    capsule.branch_word(0x40cebe3c, 0x408d0100))]}
        with self.assertRaisesRegex(ValueError, '0x40ceef10'):
            audit.check_mov_records(patches)


class MovBranches(unittest.TestCase):
    def test_mov_branches_match_the_bridge_exports(self):
        self.assertIsNone(audit.check_mov_branches({registry.MOV_OWNER: _movie_hooks()}, _controls_meta()))

    def test_a_nop_replacement_is_rejected(self):
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9', b'\x1f\x20\x03\xd5')]}
        with self.assertRaisesRegex(ValueError, 'not a branch'):
            audit.check_mov_branches(patches, _controls_meta())

    def test_a_branch_outside_the_bridge_slot_is_rejected(self):
        word = capsule.branch_word(0x40cebe3c, 0x40960000)
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9', word)]}
        with self.assertRaisesRegex(ValueError, 'bridge slot'):
            audit.check_mov_branches(patches, _controls_meta())

    def test_a_branch_to_the_wrong_address_is_rejected(self):
        word = capsule.branch_word(0x40cebe3c, 0x408d0300)
        patches = {registry.MOV_OWNER: [_hook_patch(0x40cebe3c, b'\x68\x02\x00\xf9', word)]}
        with self.assertRaisesRegex(ValueError, 'controls.video_open_hook'):
            audit.check_mov_branches(patches, _controls_meta())


class RouteWindows(unittest.TestCase):
    def test_declared_route_windows_and_provider_detail_pass(self):
        self.assertIsNone(audit.check_route_windows(
            [dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], ROUTE_DETAIL))

    def test_a_route_target_outside_the_trampoline_bases_is_rejected(self):
        detail = json.loads(json.dumps(ROUTE_DETAIL))
        detail['0x403a036c']['target'] = '0x41000000'
        with self.assertRaisesRegex(ValueError, '0x41000000'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], detail)

    def test_a_missing_trampoline_window_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '0x403a036c'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS], ROUTE_DETAIL)

    def test_a_foreign_owner_at_a_route_site_is_rejected(self):
        windows = [dict(w) for w in ROUTE_WINDOWS]
        windows[0]['owner'] = 'framing'
        with self.assertRaisesRegex(ValueError, '0x403a036c'):
            audit.check_route_windows(windows, ROUTE_DETAIL)

    def test_an_unexpected_provider_is_rejected(self):
        detail = {key: dict(value) for key, value in ROUTE_DETAIL.items()}
        detail['0x403a036c'] = dict(
            target='0x40980100',
            providers={'framing': '0x40910000', 'photo_tools': '0x40920000', 'h265': '0x408f0000'})
        with self.assertRaisesRegex(ValueError, '0x403a036c'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], detail)

    def test_a_missing_route_window_is_rejected(self):
        windows = [dict(w) for w in ROUTE_WINDOWS if int(w['address'], 16) != 0x4032dd34]
        with self.assertRaisesRegex(ValueError, '0x4032dd34'):
            audit.check_route_windows([dict(w) for w in windows + TRAMPOLINE_WINDOWS], ROUTE_DETAIL)

    def test_a_providers_detail_entry_without_target_is_rejected(self):
        detail = {key: dict(value) for key, value in ROUTE_DETAIL.items()}
        del detail['0x4032dd34']['target']
        with self.assertRaisesRegex(ValueError, '0x4032dd34'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], detail)

    def test_a_missing_providers_detail_entry_is_rejected(self):
        detail = {key: value for key, value in ROUTE_DETAIL.items() if key != '0x4032dc64'}
        with self.assertRaisesRegex(ValueError, '0x4032dc64'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], detail)

    def test_a_providers_detail_entry_without_providers_is_rejected(self):
        detail = {key: dict(value) for key, value in ROUTE_DETAIL.items()}
        detail['0x4032dd34'] = dict(target='0x40980180')
        with self.assertRaisesRegex(ValueError, '0x4032dd34'):
            audit.check_route_windows([dict(w) for w in ROUTE_WINDOWS + TRAMPOLINE_WINDOWS], detail)

    def test_provider_completeness_on_the_all_owners_recipe(self):
        self.assertIsNone(audit.check_route_providers_complete(ROUTE_DETAIL))

    def test_a_missing_provider_is_rejected_by_completeness(self):
        detail = json.loads(json.dumps(ROUTE_DETAIL))
        del detail['0x403a036c']['providers']['framing']
        with self.assertRaisesRegex(ValueError, '0x403a036c'):
            audit.check_route_providers_complete(detail)

    def test_an_extra_provider_is_rejected_by_completeness(self):
        detail = json.loads(json.dumps(ROUTE_DETAIL))
        detail['0x403a036c']['providers']['h265'] = '0x408f0000'
        with self.assertRaisesRegex(ValueError, '0x403a036c'):
            audit.check_route_providers_complete(detail)


class RefinementWindows(unittest.TestCase):
    def test_declared_refinements_pass(self):
        self.assertIsNone(audit.check_refinement_windows([dict(w) for w in REFINEMENT_WINDOWS]))

    def test_an_unmerged_refinement_purpose_is_rejected(self):
        windows = [dict(w) for w in REFINEMENT_WINDOWS]
        windows[0]['purpose'] = 'menu rows only'
        with self.assertRaisesRegex(ValueError, hex(registry.ANAMORPHIC_REFINEMENTS[0])):
            audit.check_refinement_windows(windows)


class QualityOwners(unittest.TestCase):
    def test_declared_quality_owners_pass(self):
        self.assertIsNone(audit.check_quality_owners([dict(w) for w in QUALITY_WINDOWS]))

    def test_a_rerouted_quality_window_is_rejected(self):
        windows = [dict(w) for w in QUALITY_WINDOWS]
        for window in windows:
            if window['address'] == hex(0x440c7b58):
                window['owner'] = 'prores'
        with self.assertRaisesRegex(ValueError, '0x440c7b58'):
            audit.check_quality_owners(windows)


class BridgeExports(unittest.TestCase):
    def test_declared_export_names_pass(self):
        self.assertIsNone(audit.check_bridge_exports(_controls_meta()))

    def test_a_tampered_bridge_export_name_is_rejected(self):
        meta = _controls_meta()
        meta[registry.MOV_OWNER]['exports'][0]['name'] = 'controls.video_open_hookx'
        with self.assertRaisesRegex(ValueError, 'shared.movie'):
            audit.check_bridge_exports(meta)

    def test_an_extra_bridge_export_is_rejected(self):
        meta = _controls_meta()
        meta[registry.MOV_OWNER]['exports'].append(
            dict(name='controls.video_open_hookx', version=1, flags=1, address=0))
        with self.assertRaises(ValueError):
            audit.check_bridge_exports(meta)

    def test_a_tampered_component_export_name_is_rejected(self):
        meta = _controls_meta()
        for export in meta['framing']['exports']:
            if export['name'] == registry.MOVIE_OPEN_PREFIX + 'framing':
                export['name'] = registry.MOVIE_OPEN_PREFIX + 'framingx'
        with self.assertRaisesRegex(ValueError, 'framing'):
            audit.check_bridge_exports(meta)


if __name__ == '__main__':
    unittest.main()
