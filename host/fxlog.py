"""Build the Z8 fxlog directory component."""
import hashlib
import struct

from wlm_native import encode_component
from z8_native_capsule import IMAGE, WRITE, Patch, encode

FXLOG_DIR = 0x40bcf000
PAGE_BYTES = 4096
ABI = 1
TICKS_PER_MS = 24000
DIRECTORY_MAGIC = b'FXLOGDIR'
HEADER_BYTES = SLOT_BYTES = 64
SLOT_COUNT = 32

_DIRECTORY = struct.Struct('<8s6IQ24x')


def directory_page() -> bytes:
    """Return the canonical initial page, with an empty slot table."""
    header = _DIRECTORY.pack(DIRECTORY_MAGIC, ABI, HEADER_BYTES, SLOT_BYTES,
                             SLOT_COUNT, TICKS_PER_MS, 0, 0)
    return header.ljust(PAGE_BYTES, b'\0')


def shared_component(target: bytes, requires_id: int) -> bytes:
    """Encode the same data-only component for every Z8 WLM that uses fxlog."""
    page = directory_page()
    package_id = int.from_bytes(hashlib.sha256(page).digest()[:8], 'little') or 1
    capsule = encode([Patch(IMAGE, WRITE, FXLOG_DIR, bytes(PAGE_BYTES), page)],
                     package_id, requires_id)
    return encode_component('shared.fxlog', version=1, selector_bit=0, rank=95,
                            variants=[dict(mask=0, value=0, capsule=capsule)],
                            target=target, requires_id=requires_id)
