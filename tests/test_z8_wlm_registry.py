"""Pin the WLM registry facts to the values the builders used inline."""
import ast
import subprocess
import sys
import unittest
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
import z8_wlm_registry as registry


class Topology(unittest.TestCase):
    maxDiff = None

    def test_slots_preserve_catalog_key_order(self):
        self.assertEqual(list(registry.SLOTS), ['shared.movie', 'prores', 'h265',
                                                'log_colour', 'framing', 'photo_tools', 'shared.locale'])
        self.assertEqual([registry.SLOTS[k] for k in registry.SLOTS],
                         [0x408d0000, 0x408e0000, 0x408f0000, 0x40900000,
                          0x40910000, 0x40920000, 0x40930000])
        self.assertEqual(registry.CONTROLS_DIRS,
                         {'shared.movie': 'bridge', 'shared.locale': 'locale'})

    def test_ranks_selectors_and_names(self):
        self.assertEqual(registry.RANKS,
                         {'framing': 10, 'prores': 11, 'h265': 12, 'log_colour': 13,
                          'photo_tools': 14, 'shared.locale': 90, 'shared.menu': 0,
                          'shared.quality': 0, 'shared.movie': 100})
        self.assertEqual(registry.SELECTORS, {'shared.locale': 2, 'shared.menu': 31, 'shared.quality': 6})
        self.assertEqual(registry.SHARED_LOCALE, 'shared.locale')
        self.assertEqual(registry.SHARED_VIDEO, 'shared.menu')
        self.assertEqual(registry.SHARED_QUALITY, 'shared.quality')

    def test_dependencies(self):
        self.assertEqual(registry.DEPENDENCIES, {
            'framing': {'symbol': 'controls.movie_close_original.framing', 'address': 0x40960870,
                        'unit': 'opengate', 'upstream_symbol': 'writer_close_hook'},
            'prores': {'symbol': 'controls.dependency.tier_republish.prores', 'address': 0x40a41250,
                       'unit': 'quality', 'upstream_symbol': 'tier_star_republish'},
            'h265': {'symbol': 'controls.dependency.tier_republish.h265', 'address': 0x40a41250,
                     'unit': 'quality', 'upstream_symbol': 'tier_star_republish'},
            'photo_tools': {'symbol': 'controls.dependency.psm_worker.photo_tools', 'address': 0x409a4550,
                            'unit': 'pixelshift', 'upstream_symbol': 'psm_worker'}})

    def test_bridge_facts(self):
        self.assertEqual(registry.BRIDGE_ORDER,
                         ('prores', 'h265', 'log_colour', 'framing', 'photo_tools'))
        self.assertEqual(registry.BRIDGE_UPSTREAM_INDEX, 3)
        self.assertEqual(registry.PROVIDER_NAMES, {
            'framing': 'camera.video.framing', 'prores': 'camera.video.prores',
            'h265': 'camera.video.h265', 'log_colour': 'camera.video.log_colour',
            'photo_tools': 'camera.photo.tools'})

    def test_shared_bundle_and_packaging_topology(self):
        # The card-level shared.wlm bundle carries the three resident shared
        # components in fixed order.  Features embed none of it; only prores
        # and h265 still embed shared.quality.
        self.assertEqual(registry.SHARED_BUNDLE,
                         (registry.SHARED_LOCALE, registry.SHARED_VIDEO, registry.MOV_OWNER))
        self.assertEqual(registry.SHARED_BUNDLE,
                         ('shared.locale', 'shared.menu', 'shared.movie'))
        self.assertEqual(registry.PACKAGING, {
            'framing': (), 'log_colour': (), 'photo_tools': (),
            'prores': (registry.SHARED_QUALITY,), 'h265': (registry.SHARED_QUALITY,)})

    def test_manifest_projects_the_shared_bundle(self):
        manifest = registry.manifest()
        self.assertEqual(manifest['shared_bundle'],
                         dict(id='shared',
                              components=['shared.locale', 'shared.menu', 'shared.movie']))
        self.assertEqual(manifest['packaging'],
                         {name: list(deps) for name, deps in registry.PACKAGING.items()})
        self.assertEqual(manifest['packaging'], {
            'framing': [], 'log_colour': [], 'photo_tools': [],
            'prores': ['shared.quality'], 'h265': ['shared.quality']})

    def test_registry_imports_in_isolated_interpreter(self):
        code = ("import sys; sys.path.insert(0, %r); import z8_wlm_registry as r; print(r.COMPONENTS)"
                % str(ROOT / 'host'))
        out = subprocess.run([sys.executable, '-I', '-B', '-c', code],
                             capture_output=True, text=True, check=True)
        self.assertEqual(ast.literal_eval(out.stdout.strip()), registry.COMPONENTS)

    def test_five_component_list_literal_lives_only_in_the_registry(self):
        import re
        pattern = re.compile(r"['\"]framing['\"]\s*,\s*['\"]prores['\"]\s*,\s*['\"]h265['\"]\s*,"
                             r"\s*['\"]log_colour['\"]\s*,\s*['\"]photo_tools['\"]")
        offenders = []
        for group in (ROOT / 'host').glob('*.py'):
            if group.name != 'z8_wlm_registry.py' and pattern.search(group.read_text(encoding='utf-8')):
                offenders.append(group.name)
        for group in (ROOT / 'nativepacks').rglob('*.py'):
            if pattern.search(group.read_text(encoding='utf-8')):
                offenders.append(str(group.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_route_purpose_literal_lives_only_in_the_registry(self):
        offenders = []
        for group in (ROOT / 'host').glob('*.py'):
            if group.name != 'z8_wlm_registry.py' and 'shared native route' in group.read_text(encoding='utf-8'):
                offenders.append(group.name)
        for group in (ROOT / 'nativepacks').rglob('*.py'):
            if 'shared native route' in group.read_text(encoding='utf-8'):
                offenders.append(str(group.relative_to(ROOT)))
        self.assertEqual(offenders, [])


class CrossSourcePins(unittest.TestCase):
    """Pin registry values against their other maintained sources.

    These copies are deliberately kept as literals in their own layers (the
    pinned upstream ABI facts file, the generic arena contract, the C-side
    ABI header); each test makes any silent drift between the layers loud.
    """

    def test_photo_tools_psm_worker_matches_the_registry_dependency(self):
        from z8_photo_tools_profile import V051_SYMBOLS
        self.assertEqual(V051_SYMBOLS['psm_worker'], registry.DEPENDENCIES['photo_tools']['address'])

    def test_locale_export_name_matches_the_arena_contract_and_the_c_macro(self):
        from z8_native_arena import arena_profile
        header = (ROOT / 'include/fenestra_native_locale.h').read_text(encoding='utf-8')
        macro = next(line.split('"')[1] for line in header.splitlines()
                     if line.startswith('#define FX_NATIVE_LOCALE_SYMBOL'))
        self.assertEqual(registry.LOCALE_EXPORT_NAME, macro)
        self.assertEqual(registry.LOCALE_EXPORT_NAME, arena_profile()['locale_contract']['symbol'])

    def test_ui_profile_image_facts_match_the_arena_constants(self):
        # z8_ui_profile keeps its own BASE/INIT facts (fail-closed independence);
        # this pin makes any drift from the arena constants loud.
        from z8_ui_profile import BASE, INIT_BYTES, INIT_FILE, INIT_RAM
        from z8_native_arena import (BASE as ARENA_BASE, INIT_FILE_BEGIN, INIT_FILE_END,
                                     INIT_RAM_BEGIN)
        self.assertEqual(BASE, ARENA_BASE)
        self.assertEqual(INIT_RAM, INIT_RAM_BEGIN)
        self.assertEqual(INIT_FILE, INIT_FILE_BEGIN)
        self.assertEqual(INIT_BYTES, INIT_FILE_END - INIT_FILE_BEGIN)

    def test_wlm_controls_feature_bits_match_the_registry(self):
        header = (ROOT / 'nativepacks/wlm_controls/wlm_controls.h').read_text(encoding='utf-8')
        defines = {}
        for line in header.splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == '#define' and parts[1].startswith('FX_WLM_'):
                defines[parts[1]] = int(parts[2].rstrip('u'), 0)
        for component in registry.COMPONENTS:
            self.assertEqual(defines['FX_WLM_' + component.upper()], registry.BITS[component])


class SharedSites(unittest.TestCase):
    def test_audit_constants(self):
        self.assertEqual(registry.ROUTE_PURPOSE_PREFIX, 'shared native route')
        self.assertEqual(registry.BRIDGE_EXPORT_NAMES,
                         ('controls.video_open_hook', 'controls.video_close_hook'))

    def test_mov_sites(self):
        self.assertEqual(registry.MOV_CLOSE, 0x40ceef10)
        self.assertEqual(registry.MOV_OWNER, 'shared.movie')
        self.assertEqual(registry.MOV_HOOKS, (
            {'address': 0x40cebe3c, 'preimage': 0xf9000268, 'symbol': 'fx_wlm_video_open_hook'},
            {'address': 0x40ceef10, 'preimage': 0xf81e0ff4, 'symbol': 'fx_wlm_video_close_hook'}))

    def test_route_sites_keep_declaration_order(self):
        self.assertEqual(registry.ROUTE_SITES, (
            (0x403a036c, frozenset({'framing', 'photo_tools'})),
            (0x4032dc64, frozenset({'quality', 'photo_tools'})),
            (0x4032dd34, frozenset({'quality', 'photo_tools'}))))
        self.assertEqual(registry.ROUTE_CODE, 0x40980100)
        self.assertEqual(registry.route_sites_for('framing'), (0x403a036c,))
        self.assertEqual(registry.route_sites_for('photo_tools'),
                         (0x403a036c, 0x4032dc64, 0x4032dd34))
        self.assertEqual(registry.route_sites_for('quality'), (0x4032dc64, 0x4032dd34))

    def test_route_provider_validation(self):
        self.assertIsNone(registry.route_providers_allowed(
            0x403a036c, frozenset({'framing', 'photo_tools'})))
        self.assertIsNone(registry.route_providers_allowed(0x403a036c, frozenset({'framing'})))
        with self.assertRaisesRegex(
                ValueError,
                r"unexpected providers \['framing', 'h265'\] for shared route 0x403a036c, "
                r"allowed \['framing', 'photo_tools'\]"):
            registry.route_providers_allowed(0x403a036c, frozenset({'framing', 'h265'}))
        with self.assertRaisesRegex(
                ValueError, r'0x40999999 is not a declared shared route site'):
            registry.route_providers_allowed(0x40999999, frozenset({'framing'}))

    def test_refinements_and_quality_routing(self):
        self.assertEqual(registry.ANAMORPHIC_REFINEMENTS,
                         (0x40960c98, 0x40962b58, 0x409616a4, 0x407138d0))
        self.assertEqual(registry.QUALITY_OWNER_ROUTING, {
            0x440c7b58: 'h265', 0x440c7b60: 'h265', 0x40a20000: 'h265', 0x440c7b68: 'prores'})
        self.assertEqual(registry.quality_owner(0x440c7b58), 'h265')
        self.assertEqual(registry.quality_owner(0x440c7b68), 'prores')
        self.assertEqual(registry.quality_owner(0x440c7b70), 'shared.quality')


class Manifest(unittest.TestCase):
    maxDiff = None

    def test_schema_and_component_rows(self):
        manifest = registry.manifest()
        self.assertEqual(manifest['schema'], 'fenestra.wlm-shared-sites/v1')
        self.assertEqual([row['id'] for row in manifest['components']],
                         ['framing', 'prores', 'h265', 'log_colour', 'photo_tools',
                          'shared.locale', 'shared.menu', 'shared.quality', 'shared.movie'])
        self.assertEqual(manifest['components'], [
            dict(id='framing', bit=1, slot='0x40910000', rank=10, controls_dir='framing'),
            dict(id='prores', bit=2, slot='0x408e0000', rank=11, controls_dir='prores'),
            dict(id='h265', bit=4, slot='0x408f0000', rank=12, controls_dir='h265'),
            dict(id='log_colour', bit=8, slot='0x40900000', rank=13, controls_dir='log_colour'),
            dict(id='photo_tools', bit=16, slot='0x40920000', rank=14, controls_dir='photo_tools'),
            dict(id='shared.locale', bit=0, slot='0x40930000', rank=90, controls_dir='locale'),
            dict(id='shared.menu', bit=0, slot=None, rank=0, controls_dir=None),
            dict(id='shared.quality', bit=0, slot=None, rank=0, controls_dir=None),
            dict(id='shared.movie', bit=0, slot='0x408d0000', rank=100, controls_dir='bridge')])

    def test_bridge_section(self):
        bridge = registry.manifest()['bridge']
        self.assertEqual(bridge, dict(
            owner='shared.movie',
            order=['prores', 'h265', 'log_colour', 'framing', 'photo_tools'],
            upstream_index=3,
            opens=['controls.movie_open.prores', 'controls.movie_open.h265',
                   'controls.movie_open.log_colour', 'controls.movie_open.framing',
                   'controls.movie_open.photo_tools'],
            closes=['controls.movie_close.prores', 'controls.movie_close.h265',
                    'controls.movie_close.log_colour', 'controls.movie_close.framing',
                    'controls.movie_close.photo_tools']))
        self.assertEqual(bridge['opens'],
                         [registry.MOVIE_OPEN_PREFIX + name for name in registry.BRIDGE_ORDER])
        self.assertEqual(bridge['closes'],
                         [registry.MOVIE_CLOSE_PREFIX + name for name in registry.BRIDGE_ORDER])

    def test_mov_sites_and_routes(self):
        manifest = registry.manifest()
        self.assertEqual(manifest['mov_sites'], [
            dict(address='0x40cebe3c', owner='shared.movie', preimage='0xf9000268',
                 symbol='fx_wlm_video_open_hook'),
            dict(address='0x40ceef10', owner='shared.movie', preimage='0xf81e0ff4',
                 symbol='fx_wlm_video_close_hook')])
        self.assertEqual(manifest['routes'], [
            dict(address='0x403a036c', providers=['framing', 'photo_tools'], code_base='0x40980100'),
            dict(address='0x4032dc64', providers=['photo_tools', 'quality'], code_base='0x40980100'),
            dict(address='0x4032dd34', providers=['photo_tools', 'quality'], code_base='0x40980100')])
        self.assertEqual(manifest['routes'][0],
                         {'address': '0x403a036c', 'providers': ['framing', 'photo_tools'],
                          'code_base': '0x40980100'})

    def test_refinements_and_packaging(self):
        manifest = registry.manifest()
        self.assertEqual(manifest['refinements'], dict(
            anamorphic=['0x40960c98', '0x40962b58', '0x409616a4', '0x407138d0'],
            quality_owner_routing={'0x440c7b58': 'h265', '0x440c7b60': 'h265',
                                   '0x40a20000': 'h265', '0x440c7b68': 'prores'}))
        self.assertEqual(manifest['packaging'], {
            'framing': [], 'log_colour': [], 'photo_tools': [],
            'prores': ['shared.quality'], 'h265': ['shared.quality']})
        self.assertIn('shared.quality', manifest['packaging']['prores'])
        self.assertEqual(manifest['shared_bundle'],
                         dict(id='shared',
                              components=['shared.locale', 'shared.menu', 'shared.movie']))

    def test_manifest_is_json_round_trippable(self):
        import json
        self.assertEqual(json.loads(json.dumps(registry.manifest())), registry.manifest())


class GeneratedBridgeHeader(unittest.TestCase):
    def test_header_content_is_derivable_from_the_registry(self):
        opens = ','.join(repr(registry.MOVIE_OPEN_PREFIX + name) for name in registry.BRIDGE_ORDER)
        closes = ','.join(repr(registry.MOVIE_CLOSE_PREFIX + name) for name in registry.BRIDGE_ORDER)
        self.assertEqual(opens, repr('controls.movie_open.prores') + ',' +
                         repr('controls.movie_open.h265') + ',' +
                         repr('controls.movie_open.log_colour') + ',' +
                         repr('controls.movie_open.framing') + ',' +
                         repr('controls.movie_open.photo_tools'))
        self.assertEqual(registry.BRIDGE_UPSTREAM_INDEX, registry.BRIDGE_ORDER.index('framing'))
        self.assertEqual(registry.DEPENDENCIES['framing']['symbol'], 'controls.movie_close_original.framing')


if __name__ == '__main__':
    unittest.main()
