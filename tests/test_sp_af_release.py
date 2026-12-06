"""Release registrations of the sp_af plugin.

The user doc (docs/plugins/sp_af.md) names the page the module actually
publishes, every toggle row of host/data/sp-af-persist.json, the single
photo/video switch, the four known limitations, the single-writer rule, the
co-install rule and the upstream provenance.  The release-notes draft, the two
build docs, both inventories and the pinned peer test register the plugin the
same way, and EXCEPTIONS.md stays free of third-party licensors.  The release
verifier (scripts/verify_wlm_release.py) accepts the published card with
sp_af.wlm added: in the 2026-11-26 card shape sp_af joins the production C
composition and the frozen cold scanner; in the shared.wlm shape it rides as
the fourth companion.  No device is used; the C drivers run on the host.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'host'), str(ROOT / 'tests'), str(ROOT / 'scripts')]

from test_wlm_shared_baseline import REPACKED_SHA256
from verify_wlm_release import verify as verify_release
from wlm_bundle import decode_bundle
from wlm_native import compose_components
from z8_native_capsule import decode
from z8_native_profile import STOCK_SHA256
from z8_wlm_v051_validation import PEER_MANIFEST, verify_peer_manifest

DOC = ROOT / 'docs/plugins/sp_af.md'
ADDRESSES = ROOT / 'docs/plugins/sp_af-addresses.md'
TEST_RECORD = ROOT / 'docs/plugins/sp_af-test-record.md'
BUILD_DOC = ROOT / 'docs/z8-build.zh-CN.md'
CHAIN_DOC = ROOT / 'docs/wlm-current-build.zh-CN.md'
DRAFT_NOTES = ROOT / 'docs/releases/wlm-shared-release-notes.md'
# The published release notes are records of what shipped; sp_af is not in them.
PUBLISHED_NOTES = ('docs/releases/wlm-current-20261126.md', 'docs/releases/wlm-current-20261128.md',
                   'docs/releases/wlm-current-20261128-manifest.json',
                   'docs/releases/wlm-current-20261128-verification.json')
MODULE = ROOT / 'modules/sp_af/module.c'
PERSIST = ROOT / 'host/data/sp-af-persist.json'
LOCK = ROOT / 'vendor/SP-z8-spd-v36lite.lock.json'
PREPARE = 'scripts/prepare_sp_af_toolkit.py'
SOURCE_INVENTORY = ROOT / 'SOURCE-INVENTORY.json'
PORT_INVENTORY = ROOT / 'Z8-PORT-INVENTORY.json'
EXCEPTIONS = ROOT / 'EXCEPTIONS.md'
# Files this release step adds to the source inventory.
NEW_FILES = ('docs/plugins/sp_af.md', 'tests/test_sp_af_release.py')
# The vendor registration follows the NikonFirmwarePatch precedent: the lock and
# the prepare script are source; the unpacked snapshot stays local.
VENDOR_FILES = ('vendor/SP-z8-spd-v36lite.lock.json', PREPARE)
UPSTREAM = 'https://github.com/South-Bridge/z8-single-point-subject-detection'
UPSTREAM_TAG = 'v36-lite'
UPSTREAM_COMMIT = 'f1f6ac97fc7eff3b04bfbce72c23597a351f88f0'
LICENSE_SENTENCE = 'SP 快照按该项目的 GPL-3.0 许可使用'

FEATURES = ('photo_tools', 'framing', 'prores', 'h265', 'log_colour')
COMPANIONS = ('cube_lut', 'card_wav', 'portrait_video')
# The 2026-11-26 card composes to the record count its release notes state
# (docs/releases/wlm-current-20261126.md); sp_af adds one IMAGE and 17 HOOKs.
PUBLISHED_RECORDS = 901
SP_AF_RECORDS = 18
SP_AF_ENTRY = 0x409B03E0
TARGET = bytes.fromhex(STOCK_SHA256)
FOUNDATION = ROOT / 'inputs/cold-retry3-main.bin'
VENDOR = ROOT / 'vendor/SP-z8-spd-v36lite'
LLVM = ROOT.parent.parent / 'tools/LLVM-19.1.5-Linux-X64/bin'
RELEASE = ROOT / 'build/release-check/FENESTRA'
SHARED_SIX = ROOT / 'build/shared-wlm-chain/final/FENESTRA'
# The upstream public source pins its Windows x64 build of the same v2 plugin;
# the Linux build of this tree is deterministic but not byte-identical to it
# (see the version note in docs/plugins/sp_af-test-record.md).
FRONTEND_COMMAND = 'python host/build_sdk_module.py modules/sp_af/module.c --id sp_af --required 0x3f0000 --target z8-c311'
BUILDER_COMMAND = 'python host/build_z8_sp_af.py --foundation'
FINAL_SHA256 = 'abd200f121aee7d59de1bea628ec9807e5a62113eb2e0f137db25df9d983c4ff'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_text(path):
    return path.read_text(encoding='utf-8')


def page_label():
    """The label the module puts on its page, which is the Z8Mouldes entry."""
    match = re.search(r'if\(stage==PAGE\)\s*\{[^\n]*text\(c\.label,"([^"]+)"\)', read_text(MODULE))
    if not match:
        raise AssertionError('modules/sp_af/module.c no longer labels its page in the PAGE branch')
    return match.group(1)


def sections(text):
    """{'## heading': body} for one Markdown document."""
    return {match.group(1): match.group(2) for match in re.finditer(r'^## (.+?)\n(.*?)(?=^## |\Z)', text, re.M | re.S)}


class SpAfPluginDoc(unittest.TestCase):
    def setUp(self):
        self.assertTrue(DOC.is_file(), f'{DOC.relative_to(ROOT)} is missing')
        self.text = read_text(DOC)
        self.sections = sections(self.text)

    def test_the_header_names_the_file_and_the_page_the_module_publishes(self):
        # card_wav.md's header form: file, entry path, foundation, install link
        label = page_label()
        self.assertRegex(self.text, r'^# [^\n]+\n\n\*\*文件\*\* `sp_af\.wlm`，\*\*入口\*\* 设定菜单 → Z8Mouldes → '
                         + re.escape(label) + r'。\n')
        self.assertIn('Z8Mouldes → ' + label, self.text)
        self.assertIn('cold-retry3', self.text)
        self.assertIn('../z8-usage.zh-CN.md#安装插件', self.text)
        self.assertIn('../releases/wlm-shared-release-notes.md', self.text)

    def test_every_toggle_row_of_the_persist_data_is_explained(self):
        self.assertIn('逐模式开关', self.sections)
        body = self.sections['逐模式开关']
        rows = json.loads(read_text(PERSIST))['rows']
        for row in rows:
            self.assertIn(row['label'], body, row['label'])
        self.assertEqual(len(rows), 11)
        for value in ('0x5F0', '0x6F0', '默认值'):
            self.assertIn(value, body, value)
        self.assertEqual(len(re.findall(r'^\d+\. ', body, re.M)), 0, 'the rows read as a list or a table, not steps')

    def test_photo_and_video_share_one_switch(self):
        body = self.sections['逐模式开关']
        self.assertIn('照片和视频', body)
        self.assertIn('同一个开关', body)
        # rows that exist in one domain only write that domain
        self.assertIn('只写照片', body)
        self.assertIn('只写视频', body)
        self.assertIn('单点AF', body)

    def test_the_four_known_limitations_are_stated(self):
        self.assertIn('已知限制', self.sections)
        body = self.sections['已知限制']
        # four bullets, each opening with the limitation it names (topic sentence first)
        leads = [match.group(1) for match in re.finditer(r'^- ([^。]+)。', body, re.M)]
        self.assertEqual(len(leads), 4, 'four limitation bullets')
        heads = [lead[:10] for lead in leads]
        for note in ('不自动刷新', '取电池', '库切换', '恢复出厂'):
            self.assertEqual(sum(note in head for head in heads), 1, f'exactly one limitation bullet opens with {note}')
        # a reset or a bank switch rewrites the record slot together with the
        # marker, so the next boot seeds the defaults again instead of all-off
        self.assertIn('回到默认值', body)
        self.assertIn('不是全部关闭', body)
        self.assertIn('正常关机', body, 'the battery-pull note names the clean path that keeps the changes')

    def test_the_page_is_the_only_writer_of_the_mask_words(self):
        body = self.sections['已知限制']
        self.assertIn('唯一的写入方', body)
        self.assertIn('原厂菜单', body)

    def test_the_co_install_rule_matches_card_wav(self):
        self.assertIn('shared.wlm', self.text)
        self.assertIn('card_wav', self.text)
        self.assertIn('装载失败', self.text)

    def test_the_verification_status_is_stated_honestly(self):
        self.assertIn('验证状态', self.sections)
        body = self.sections['验证状态']
        self.assertIn('z8-qemu', body)
        self.assertIn('真机', body)
        self.assertIn('上游', body)
        # Only the v1 build has camera evidence.
        self.assertIn('v1 的真机核验已完成', body)
        self.assertIn('v2 尚未经过真机核验', body)
        self.assertIn('已发布整合包', body)
        self.assertIn('未做专项核验', body)

    def test_the_provenance_section_names_the_upstream_release_and_license(self):
        self.assertIn('功能来源与移植', self.sections)
        body = self.sections['功能来源与移植']
        self.assertIn(UPSTREAM, body)
        self.assertIn(UPSTREAM_TAG, body)
        self.assertIn(UPSTREAM_COMMIT[:8], body)
        self.assertIn('GPL-3.0', body)
        self.assertIn('sp_af-addresses.md', body)
        # the cited facts are the locked ones
        lock = json.loads(read_text(LOCK))
        self.assertEqual((lock['repository'], lock['release_tag'], lock['source_commit']), (UPSTREAM, UPSTREAM_TAG, UPSTREAM_COMMIT))
        self.assertEqual(lock['license'], 'GPL-3.0-only')


class SpAfRegistrations(unittest.TestCase):
    def test_the_release_draft_carries_the_sp_af_entry(self):
        text = read_text(DRAFT_NOTES)
        row = re.search(r'^\| `sp_af\.wlm` \| (.+) \|$', text, re.M)
        self.assertIsNotNone(row, 'no sp_af.wlm row in the draft plugin table')
        self.assertIn('单点', row.group(1))
        self.assertIn('10 个 WLM', text)
        self.assertIn('四个独立插件', text)
        # the draft's install rules carry the co-install requirement
        rules = sections(text)['安装规则']
        self.assertIn('sp_af', rules)
        self.assertIn('shared.wlm', rules)

    def test_the_published_release_notes_do_not_name_sp_af(self):
        for name in PUBLISHED_NOTES:
            self.assertNotIn('sp_af', read_text(ROOT / name), name)

    def test_the_build_doc_states_the_sp_license_in_the_nikonfirmwarepatch_form(self):
        text = read_text(BUILD_DOC)
        self.assertIn(LICENSE_SENTENCE, text)
        self.assertIn(UPSTREAM + '/tree/' + UPSTREAM_TAG, text)
        # what is needed, then what the script does, then the license sentence, then the command
        self.assertRegex(text, LICENSE_SENTENCE + r'。\n\n```sh\npython scripts/prepare_sp_af_toolkit\.py --fetch\n```')
        self.assertIn('f1f6ac97', text)

    def test_exceptions_md_names_no_third_party_licensor(self):
        text = read_text(EXCEPTIONS)
        for word in ('South-Bridge', 'GPL', 'NikonFirmwarePatch', 'z8-single-point', 'sp_af', 'card-wav'):
            self.assertNotIn(word, text, word)

    def test_the_prepare_script_locks_the_cited_upstream(self):
        source = read_text(ROOT / PREPARE)
        self.assertIn(f"REPOSITORY = '{UPSTREAM}'", source)
        self.assertIn(f"TAG = '{UPSTREAM_TAG}'", source)
        self.assertIn(f"EXPECTED_COMMIT = '{UPSTREAM_COMMIT}'", source)

    def test_the_build_chain_passes_sp_af_to_the_release_catalog(self):
        text = read_text(CHAIN_DOC)
        command = next(line for line in text.splitlines() if 'build_wlm_native_components.py' in line and '--peer-wlms' in line)
        peers = [Path(p).name for p in re.findall(r'\S+\.wlm', command)]
        self.assertEqual(peers, ['cube_lut.wlm', 'portrait_video.wlm', 'card_wav.wlm', 'sp_af.wlm'])
        self.assertEqual(command.count('--peer-wlms'), 1, 'the release catalog command names its peer list once')
        # the chain documents how the fourth peer comes to exist before that command
        self.assertIn(PREPARE, text)
        self.assertLess(text.index('host/build_z8_sp_af.py'), text.index('--peer-wlms'))
        self.assertIn('--frontend', text)
        self.assertIn('build_sdk_module.py modules/sp_af/module.c', text)
        self.assertIn('10 文件卡集', text)
        self.assertIn('四个独立插件', text)

    def test_the_addresses_doc_pins_the_copy_binding_layout(self):
        # Task 7 review: the read binding's arg[0] must be FX_BIND_COPY; a CALL
        # op on a TABLE binding returns FX_CAPABILITY and the module exits.  The
        # layout sentence must agree with the data file the module is tested against.
        text = read_text(ADDRESSES)
        call = json.loads(read_text(PERSIST))['paths']['read']['call']
        self.assertEqual((call['op'], call['offset'], call['count']), ('FX_BIND_COPY', 0, 8))
        self.assertRegex(text, rf'arg\[0\] 是 {call["op"]}（值 4）')
        self.assertNotRegex(text, r'arg\[0\] 是 FX_BIND_CALL')
        self.assertRegex(text, r'arg\[0\] 写成 FX_BIND_CALL[^。\n]*FX_CAPABILITY')

    def test_the_camera_checklist_names_every_stock_mode_row(self):
        # Ruling U-4: checklist item 6 (原厂行为回归) of the test record must name every
        # AF-area row of the mode table except 单点AF, which item 5 covers, using the exact
        # row labels the camera shows, and must state the default-on and default-off expectations.
        text = read_text(TEST_RECORD)
        item = re.search(r'(?m)^6\. 原厂行为回归：(.+)$', text)
        self.assertIsNotNone(item, 'checklist item 6 (原厂行为回归) is missing from the test record')
        body = item.group(1)
        rows = json.loads(read_text(PERSIST))['rows']
        self.assertEqual(len(rows), 11)
        for row in rows:
            if row['label'] != '单点AF':
                self.assertIn(row['label'], body, f'checklist item 6 does not name {row["label"]}')
        self.assertNotIn('单点AF', body, 'item 6 is the stock-behaviour regression; 单点AF is item 5')
        self.assertIn('默认开启', body)
        self.assertIn('默认关闭', body)
        self.assertIn('sp_af.md', body)
        # the result table still carries the item
        self.assertRegex(text, r'(?m)^\| 6 原厂行为回归')

    def test_the_pinned_peer_test_counts_sp_af_among_the_published_peers(self):
        import test_z8_peer_overlap as peer_test
        self.assertEqual(peer_test.PLUGINS, ('card_wav', 'cube_lut', 'portrait_video', 'sp_af'))
        self.assertEqual(peer_test.PUBLISHED, peer_test.PLUGINS)
        self.assertFalse(getattr(peer_test, 'PENDING', ()))

    def test_source_inventory_lists_the_release_files(self):
        rows = {row['path']: row for row in json.loads(read_text(SOURCE_INVENTORY))['files']}
        for name in (*NEW_FILES, *VENDOR_FILES, 'docs/plugins/sp_af-addresses.md', 'host/build_z8_sp_af.py'):
            self.assertTrue(name in rows, f'{name} is not in SOURCE-INVENTORY.json')
            data = (ROOT / name).read_bytes()
            self.assertEqual((rows[name]['bytes'], rows[name]['sha256']), (len(data), sha(data)), name)
        # the unpacked snapshot never becomes source; its lock is the registration
        self.assertEqual([name for name in rows if name.startswith('vendor/SP-z8-spd-v36lite/')], [])

    def test_port_inventory_lists_the_release_files(self):
        rows = json.loads(read_text(PORT_INVENTORY))['files']
        for name in NEW_FILES:
            self.assertTrue(name in rows, f'{name} is not in Z8-PORT-INVENTORY.json')
            self.assertEqual(rows[name], sha((ROOT / name).read_bytes()), name)


class SpAfReleaseVerifier(unittest.TestCase):
    """The release verifier accepts the published card with sp_af.wlm added."""

    @classmethod
    def setUpClass(cls):
        for path in (LLVM, FOUNDATION, VENDOR, MODULE):
            if not path.exists():
                raise unittest.SkipTest(f'{path} missing (local inputs)')
        (ROOT / 'build').mkdir(exist_ok=True)
        cls.holder = Path(tempfile.mkdtemp(prefix='sp-af-release-', dir=ROOT / 'build'))
        cls.addClassCleanup(shutil.rmtree, cls.holder, ignore_errors=True)
        cls.sp_af = cls.holder / 'sp-af' / 'sp_af.wlm'
        cls.build_final(cls.sp_af.parent)
        cls.bundle = decode_bundle(cls.sp_af.read_bytes(), module_id='sp_af', target=TARGET)
        cls.component = [c['data'] for c in cls.bundle['components']]

    @classmethod
    def run_tool(cls, command, timeout=180):
        return subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=timeout, encoding='utf-8')

    @classmethod
    def build_final(cls, out):
        """The final bundle: the frontend from modules/sp_af/module.c, then the Task 6 builder with --frontend."""
        front = cls.holder / 'frontend'
        result = cls.run_tool([sys.executable, '-B', ROOT / 'host/build_sdk_module.py', MODULE, '--id', 'sp_af',
                               '--required', '0x3f0000', '--target', 'z8-c311', '--output-dir', front, '--llvm-bin', LLVM])
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        import build_z8_sp_af
        manifest = build_z8_sp_af.build(FOUNDATION, VENDOR, out, LLVM, frontend=front / 'sp_af.wlm')
        data = (out / 'sp_af.wlm').read_bytes()
        if (manifest['wlm']['sha256'], manifest['wlm']['bytes']) != (sha(data), len(data)):
            raise RuntimeError('the builder manifest does not describe the bundle it wrote')

    def card(self, name, source, plugins):
        """Copy the card files into a fresh FENESTRA/ directory; sp_af comes from the build above."""
        directory = self.holder / name / 'FENESTRA'
        directory.mkdir(parents=True)
        for plugin in plugins:
            origin = self.sp_af if plugin == 'sp_af' else source / f'{plugin}.wlm'
            shutil.copyfile(origin, directory / f'{plugin}.wlm')
        return directory

    @staticmethod
    def manifest(card, groups, required):
        rows = []
        for plugin, group in groups.items():
            data = (card / f'{plugin}.wlm').read_bytes()
            rows.append(dict(file=f'FENESTRA/' + plugin + '.wlm', bytes=len(data), sha256=sha(data), upgrade_group=group))
        return dict(schema='fenestra.z8-wlm-release/v1', stock_main_sha256=STOCK_SHA256,
                    foundation_main_sha256=sha(FOUNDATION.read_bytes()), requires_id=hex(required), plugins=rows)

    @staticmethod
    def decoded(path):
        return decode_bundle(path.read_bytes(), module_id=path.stem, target=TARGET)

    @unittest.skipUnless(all((RELEASE / f'{name}.wlm').exists() for name in COMPANIONS), 'published release WLMs required')
    def test_the_committed_peer_manifest_pins_the_real_sp_af_bundle(self):
        paths = [RELEASE / f'{name}.wlm' for name in COMPANIONS] + [self.sp_af]
        rows = verify_peer_manifest({path: self.decoded(path) for path in paths}, PEER_MANIFEST)
        self.assertEqual(sorted(rows), sorted((*COMPANIONS, 'sp_af')))
        self.assertEqual(len(rows['sp_af']['spans']), SP_AF_RECORDS)

    @unittest.skipUnless(all((RELEASE / f'{name}.wlm').exists() for name in (*FEATURES, *COMPANIONS)),
                         'published release WLMs required')
    def test_the_published_card_plus_sp_af_verifies_as_v051_five(self):
        # The 2026-11-26 shape: every feature embeds the shared components, so
        # the whole card composes in one input list and sp_af's 18 records join
        # the production C composition and the frozen cold scan.
        plugins = (*FEATURES, *COMPANIONS, 'sp_af')
        card = self.card('five', RELEASE, plugins)
        required = self.bundle['components'][0]['requires_id']
        published = [c['data'] for name in (*FEATURES, *COMPANIONS) for c in self.decoded(RELEASE / f'{name}.wlm')['components']]
        plan, _ = compose_components(published, target=TARGET, requires_id=required)
        self.assertEqual(len(decode(plan)['patches']), PUBLISHED_RECORDS, 'the published card composes to its release-notes count')
        plan, meta = compose_components(published + self.component, target=TARGET, requires_id=required)
        self.assertEqual(len(decode(plan)['patches']), PUBLISHED_RECORDS + SP_AF_RECORDS)
        self.assertIn(SP_AF_ENTRY, meta['entries'])
        groups = {name: 'v051-five' for name in FEATURES}
        groups.update({name: 'companion' for name in (*COMPANIONS, 'sp_af')})
        out = self.holder / 'five' / 'out'
        report = verify_release(card, self.manifest(card, groups, required), out, FOUNDATION)
        self.assertEqual(report['schema'], 'fenestra.z8-wlm-release-verification/v1')
        self.assertEqual(report['plugin_count'], len(plugins))
        self.assertEqual(report['records'], PUBLISHED_RECORDS + SP_AF_RECORDS)
        self.assertEqual(report['overlapping_image_pages'], 0)
        self.assertEqual(report['overlap_scope'], 'v051-five IMAGE pages versus companion IMAGE pages')
        self.assertIn(SP_AF_ENTRY, report['production_c']['entries'])
        self.assertEqual(report['composition_sha256'], sha(plan))
        self.assertEqual((out / 'production.fnc').read_bytes(), plan)
        # every sp_af HOOK old and the IMAGE target check against the real foundation
        self.assertEqual(report['foundation_preimages_verified']['file_preimages'], PUBLISHED_RECORDS + SP_AF_RECORDS - 1)
        self.assertEqual([row['scan_files'] for row in report['cold_scan']], [len(plugins)] * 2)
        for row in report['cold_scan']:
            self.assertEqual((row['failed_allocation'], row['failed_free'], row['seal_result'], row['compose_result'], row['scan_result']),
                             (0, 0, 0, 0, 0))
            self.assertLess(row['compose_peak_with_overhead'], row['pool_bytes'])

    @unittest.skipUnless(all((SHARED_SIX / f'{name}.wlm').exists() for name in ('shared', *FEATURES, *COMPANIONS)),
                         'packed six-file set required')
    def test_the_shared_six_card_plus_sp_af_verifies_with_sp_af_as_the_fourth_companion(self):
        # The packed shape: shared.wlm carries the shared components, that group
        # composes alone, and the companions stay identity and overlap checks.
        plugins = ('shared', *FEATURES, *COMPANIONS, 'sp_af')
        card = self.card('six', SHARED_SIX, plugins)
        required = self.decoded(card / 'shared.wlm')['components'][0]['requires_id']
        groups = {name: 'shared-six' for name in ('shared', *FEATURES)}
        groups.update({name: 'companion' for name in (*COMPANIONS, 'sp_af')})
        report = verify_release(card, self.manifest(card, groups, required), self.holder / 'six' / 'out', FOUNDATION)
        self.assertEqual(report['plugin_count'], len(plugins))
        self.assertEqual(report['overlap_scope'], 'shared-six IMAGE pages versus companion IMAGE pages')
        self.assertEqual(report['overlapping_image_pages'], 0)
        # the companion never joins the composition: the shared-six plan is still the pinned mask-31 baseline
        self.assertNotIn(SP_AF_ENTRY, report['production_c']['entries'])
        self.assertEqual(report['composition_sha256'], REPACKED_SHA256[31])
        self.assertEqual([row['scan_files'] for row in report['cold_scan']], [6, 6])
        for row in report['cold_scan']:
            self.assertEqual((row['failed_allocation'], row['seal_result']), (0, 0))


if __name__ == '__main__':
    unittest.main()
