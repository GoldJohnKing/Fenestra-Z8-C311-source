"""Z8-native card-wrapper behavioral execution; the pinned local original application is optional."""
import sys
from pathlib import Path
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'host'))
import verify_z8_card_abi as card_abi
from platform_profiles import PROFILES

INPUT = ROOT / 'inputs/z8-c311-main.bin'


@unittest.skipUnless(INPUT.is_file(), 'requires the operator-provided exact original Z8 application')
class Z8CardAbiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = INPUT.read_bytes()
        cls.report = card_abi.verify(cls.application)
        cls.cases = {row['case']: row for row in cls.report['checks']}

    def test_all_nine_card_bindings_execute_original_instructions(self):
        interfaces = self.report['interfaces']
        self.assertEqual(len(interfaces), 9)
        for row in interfaces:
            self.assertEqual(row['entry'], hex(PROFILES['z8-c311']['functions'][row['name']]))
        self.assertEqual(self.report['target'], 'z8-c311')
        self.assertEqual(self.report['application_sha256'], PROFILES['z8-c311']['sha256'])
        self.assertFalse(self.report['runtime_ready'])
        self.assertTrue(self.report['engine'].startswith('Unicorn '))
        self.assertEqual(len(self.report['checks']), 50)
        self.assertTrue(all(row['original_instructions_executed'] > 0 for row in self.report['checks']))
        self.assertEqual(self.report['address_flag_update'], 'none')

    def test_read_accumulates_progress_and_reports_it_with_errors(self):
        full = self.cases['read.partial_then_full']
        self.assertEqual(full['return_u32'], 0)
        self.assertEqual(full['details']['final_actual'], 7)
        self.assertEqual([(row['buffer_delta'], row['request']) for row in full['details']['calls']],
                         [(0, 7), (3, 4)])
        self.assertEqual(full['details']['count_pointer'], 'caller-actual')
        self.assertTrue(full['details']['payload_preserved'])
        error = self.cases['read.error_with_partial_progress']
        self.assertEqual(error['return_u32'], 0x80000002)
        self.assertEqual(error['details']['final_actual'], 3)
        self.assertEqual(len(error['details']['calls']), 1)
        self.assertEqual(self.cases['read.zero_progress']['details']['final_actual'], 0)
        self.assertEqual(self.cases['read.immediate_error']['return_u32'], 0x80000002)

    def test_read_error_path_accumulation_is_wrapper_owned(self):
        case = self.cases['read.partial_then_error']
        self.assertEqual(case['return_u32'], 0x80000002)
        self.assertEqual(len(case['details']['calls']), 2)
        self.assertEqual([(row['buffer_delta'], row['request']) for row in case['details']['calls']],
                         [(0, 7), (3, 4)])
        self.assertEqual(case['details']['final_actual'], 4)
        # The fixture wrote only 1 into the caller pointer on the last call.
        # The wrapper overwrote it with the accumulated total of 4.
        self.assertEqual(case['details']['calls'][1]['amount'], 1)
        self.assertEqual(case['details']['count_pointer'], 'caller-actual')

    def test_write_backpressure_is_distinct_from_generic_error(self):
        self.assertEqual(self.cases['write.full_generic_error']['return_u32'], 0x80000002)
        self.assertEqual(self.cases['write.full_generic_error']['details']['final_actual'], 7)
        self.assertEqual(self.cases['write.full_with_backpressure']['return_u32'], 0)
        self.assertEqual(self.cases['write.backpressure_then_success']['return_u32'], 0)
        self.assertEqual(len(self.cases['write.backpressure_then_success']['details']['calls']), 2)
        self.assertEqual(self.cases['write.repeated_backpressure']['return_u32'], 0x80005010)
        self.assertEqual(len(self.cases['write.repeated_backpressure']['details']['calls']), 2)
        self.assertEqual(self.cases['write.second_backpressure_at_full']['return_u32'], 0x80005010)
        self.assertEqual(self.cases['write.second_backpressure_at_full']['details']['final_actual'], 7)
        reset = self.cases['write.backpressure_reset_by_success']
        self.assertEqual(reset['return_u32'], 0x80005010)
        self.assertEqual(len(reset['details']['calls']), 4)
        self.assertEqual(reset['details']['final_actual'], 5)
        self.assertEqual(self.cases['write.error_with_partial_progress']['return_u32'], 0x80000002)
        self.assertEqual(self.cases['write.error_with_partial_progress']['details']['final_actual'], 3)
        self.assertEqual(len(self.cases['write.error_with_partial_progress']['details']['calls']), 1)
        self.assertEqual(self.cases['write.fifth_argument_ignored']['return_u32'], 0)
        self.assertEqual(self.cases['write.fifth_argument_ignored']['details']['final_actual'], 7)
        self.assertTrue(all(row['details']['count_pointer'] == 'wrapper-local'
                            for case, row in self.cases.items() if case.startswith('write.')))

    def test_seek64_round_trips_a_full_64bit_offset(self):
        for origin in (0, 1, 2):
            success = self.cases['seek64.%d.0x1' % origin]
            self.assertEqual(success['details']['backend_arguments'][1], 0x123456789abcdef0)
            self.assertEqual(success['details']['backend_argument_order'],
                             ['fd', 'offset64', 'position64_pointer', 'origin'])
            self.assertEqual(success['return_u32'], 1)
            self.assertEqual(success['details']['output_position'], 0xfedcba9876543210)
            failure = self.cases['seek64.%d.0x0' % origin]
            self.assertEqual(failure['return_u32'], 0)
            self.assertEqual(failure['details']['output_position'], 0x1111111111111111)
            noncanonical = self.cases['seek64.%d.0x80000002' % origin]
            self.assertEqual(noncanonical['return_u32'], 1)
            self.assertEqual(noncanonical['details']['output_position'], 0x1111111111111111)
            self.assertEqual(noncanonical['details']['fixture_kind'], 'noncanonical-normalization-only')

    def test_directory_end_marker_passes_through_unchanged(self):
        end = self.cases['directory.next.0x80000030']
        self.assertEqual(end['return_u32'], 0x80000030)
        self.assertTrue(end['details']['output_untouched'])
        self.assertEqual([call['name'] for call in end['intercepted_boundaries']],
                         ['card.mutex.acquire', 'card.backend', 'card.mutex.release'])
        error = self.cases['directory.next.0x80005000']
        self.assertEqual(error['return_u32'], 0x80005000)
        self.assertTrue(error['details']['output_untouched'])
        success = self.cases['directory.next.0x0']
        self.assertEqual(success['return_u32'], 0)
        self.assertTrue(success['details']['payload_preserved'])

    def test_serialized_mutex_pairs_on_success_and_error_paths(self):
        self.assertTrue(all(row['mutex_acquire_release_balanced'] for row in self.report['checks']))
        self.assertEqual({row['mutex'] for row in self.report['checks']}, {'0xa02e81dd8'})
        for row in self.report['interfaces']:
            self.assertEqual(row['guard_acquire'], '0x40d2bfb4')
            self.assertEqual(row['guard_release'], '0x40d2bf60')
            self.assertEqual(row['acquire_call_sites'], 1)
            self.assertEqual(row['release_call_sites'], 1)

    def test_scalar_forwarding_and_open_flag_truncation(self):
        opened = self.cases['open.0x1f']
        self.assertEqual(opened['return_u32'], 0x1f)
        self.assertEqual(opened['details']['arguments'][1:], [0x123, 0x20])
        self.assertEqual(self.cases['open.0x80000901']['return_u32'], 0x80000901)
        handle = self.cases['directory.open.0x0']
        self.assertEqual(handle['details']['handle_output'], 31)
        untouched = self.cases['directory.open.0x80005000']
        self.assertTrue(untouched['details']['output_untouched'])
        renamed = self.cases['rename.0x0']
        self.assertEqual(len(renamed['details']['arguments']), 2)

    def test_wrong_whole_image_rejected_before_emulation(self):
        changed = bytearray(self.application)
        changed[0] ^= 1
        with mock.patch.object(card_abi, 'discover_wrappers', side_effect=AssertionError('must not run')):
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                card_abi.verify(bytes(changed))


if __name__ == '__main__':
    unittest.main()
