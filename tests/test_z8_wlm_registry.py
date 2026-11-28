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

    def test_components_and_bits(self):
        self.assertEqual(registry.COMPONENTS,
                         ('framing', 'prores', 'h265', 'log_colour', 'photo_tools'))
        self.assertEqual(registry.BITS,
                         {'framing': 1, 'prores': 2, 'h265': 4, 'log_colour': 8, 'photo_tools': 16})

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

    def test_packaging_topology(self):
        base = ['shared.locale', 'shared.menu', 'shared.movie']
        self.assertEqual(registry.PACKAGING, {
            'framing': base, 'log_colour': base, 'photo_tools': base,
            'prores': ['shared.locale', 'shared.menu', 'shared.quality', 'shared.movie'],
            'h265': ['shared.locale', 'shared.menu', 'shared.quality', 'shared.movie']})

    def test_export_prefixes(self):
        self.assertEqual(registry.MOVIE_OPEN_PREFIX, 'controls.movie_open.')
        self.assertEqual(registry.MOVIE_CLOSE_PREFIX, 'controls.movie_close.')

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


if __name__ == '__main__':
    unittest.main()
