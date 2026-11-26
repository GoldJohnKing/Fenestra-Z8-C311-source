"""Native capsule record format regression tests."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
import z8_native_capsule as c
from z8_native_arena import arena_profile


def repaired(blob):
    blob=bytearray(blob)
    blob[64:96]=hashlib.sha256(blob[128:]).digest()
    return bytes(blob)


class CapsuleWireTests(unittest.TestCase):
    def sample(self):
        return c.encode([c.Patch(c.IMAGE,c.EXEC,0x408d0000,bytes(4),bytes.fromhex('c0035fd6')),
                         c.Patch(c.HOOK,c.INSTRUCTION,0x40cebe3c,bytes.fromhex('680200f9'),bytes.fromhex('01000014'),0)],1,2,0x408d0000)

    def test_wire_offsets_and_round_trip(self):
        blob=self.sample();got=c.decode(blob)
        self.assertEqual(len(blob),128+112*2+16)
        self.assertEqual(blob[:8],b'FXCAPS1\0')
        self.assertEqual(struct.unpack_from('<4Q',blob,96),(1,2,8,0x408d0000))
        self.assertEqual(got['patches'][1].depends,0)
        self.assertEqual(got['patches'][0].new,bytes.fromhex('c0035fd6'))

    def test_body_and_payload_hashes_are_independently_checked(self):
        blob=bytearray(self.sample());blob[-1]^=1
        with self.assertRaisesRegex(ValueError,'body SHA'):c.decode(bytes(blob))
        with self.assertRaisesRegex(ValueError,'payload SHA'):c.decode(repaired(blob))

    def test_payload_alias_and_destination_overlap_rejected(self):
        blob=bytearray(self.sample())
        struct.pack_into('<I',blob,128+24,struct.unpack_from('<I',blob,128+20)[0])
        # Equal old/new hashes ensure the overlap check itself is reached.
        blob[128+32:128+64]=blob[128+64:128+96]
        with self.assertRaisesRegex(ValueError,'payload windows overlap'):c.decode(repaired(blob))
        blob=bytearray(self.sample());struct.pack_into('<Q',blob,128+112+8,0x408d0000)
        with self.assertRaisesRegex(ValueError,'destination windows overlap'):c.decode(repaired(blob))

    def test_bad_order_dependency_permission_entry_and_boot_kind_rejected(self):
        alterations=((128,3,'unsupported record kind'),(128+4,3,'permissions'),
                     (128+28,0,'dependency'),(128+112+28,1,'dependency'))
        for at,value,message in alterations:
            blob=bytearray(self.sample());struct.pack_into('<I',blob,at,value)
            with self.subTest(at=at),self.assertRaisesRegex(ValueError,message):c.decode(repaired(blob))
        blob=bytearray(self.sample());struct.pack_into('<Q',blob,120,0x408d1000)
        with self.assertRaisesRegex(ValueError,'entry'):c.decode(bytes(blob))
        with self.assertRaisesRegex(ValueError,'IMAGE prefix'):
            c.encode([c.Patch(c.HOOK,c.DATA,0x43000000,b'a',b'b'),c.Patch(c.IMAGE,0,0x408d0000,b'a',b'b')],1,2)

    def test_arena_profile_contract(self):
        profile=arena_profile()
        self.assertEqual(profile['requires_id'],0x81947c592af69a37)
        self.assertIs(profile['locale_contract']['count_hook_permitted'],False)


if __name__=='__main__':unittest.main()
