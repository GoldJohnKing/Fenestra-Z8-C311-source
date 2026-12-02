"""Offline admission, preimage and page checks for the cold-retry3 WLM port."""

import json
from bisect import bisect_left
from pathlib import Path

from z8_native_arena import ARENA_BEGIN, ARENA_END, BASE, COPY_END_NEW, COPY_END_SITE, image_offsets
from z8_native_arena import INIT_FILE_BEGIN, INIT_FILE_END, INIT_RAM_BEGIN, arena_profile, verify_arena
from z8_native_capsule import (DATA, HOOK, IMAGE, INSTRUCTION, NONE, POINTER, STOCK_SHA256,
                               V051_ARENA_PERMISSIONS, Patch, decode, sha)
from wlm_native import decode_component
from z8_wlm_registry import SLOTS

ROOT = Path(__file__).resolve().parents[1]
FOUNDATION = ROOT / 'build/cold-retry-20261107/foundation-3/z8-core.main'
from z8_container import FOUNDATION_SHA256 as FOUNDATION_SHA
CORE_ID = 'f06231d84970cda74ff6afcdb2aad7d03f6fe0bc4a3ec76c15a9cfd40654579a'
PAGE = 4096
REVOKED = 0x40BFF000
COUNT_ADDRESS = 0xA0281CD5C
TEXT_COUNT = 3251
TEXT_ACCEPTED = (3136, 8192)
# cold-retry3 fx_z8_capsule_locale_stage: unsigned range check on d.text_count.
TEXT_RANGE_SITE = 0x401E77AC
TEXT_RANGE_CODE = bytes.fromhex('0a00841229010a0b0a7882123f010a6b83fcff54')
# Pinned record coverage of the published standalone peers. The release
# catalog build verifies the committed manifest against the peer WLMs it is
# given, so the whole set updates together with this manifest.
PEER_MANIFEST = ROOT / 'host/data/peer-destinations-v051.json'
# Treat whole peer slots as occupied even if a particular variant uses less.
# z8.photo.menu and shared.fxlog are embedded components of cube_lut.wlm and
# portrait_video.wlm; their slots are covered only by this reservation.
PEER_ARENA = (
    (0x40940000, 0x40950000, 'card_wav'),
    (0x409B0000, 0x409C0000, 'sp_af'),
    (0x40B60000, 0x40B80000, 'z8.photo.menu'),
    (0x40BCF000, 0x40BD0000, 'fxlog'),
    (0x40BE0000, 0x40BE6000, 'portrait_video'),
    (REVOKED, ARENA_END, 'loader revocation'),
)
CORE_CELLS = ((COUNT_ADDRESS, 4), (0xA02F2AC40, 8), (0xA02F2AC50, 8), (COPY_END_SITE, 8))


def image_bytes(main, address, count):
    """Reverse the checked MAIN to initialized-RAM translation."""
    main_offset, init_offset = image_offsets(address)
    if init_offset is not None and address + count <= INIT_RAM_BEGIN + INIT_FILE_END - INIT_FILE_BEGIN:
        offset = init_offset
    elif (main_offset is not None and address + count <= BASE + len(main)
          and (address + count <= BASE + INIT_FILE_BEGIN or address >= BASE + INIT_FILE_END)):
        offset = main_offset
    else:
        raise ValueError(f'no MAIN preimage at {address:#x}+{count:#x}')
    return main[offset:offset + count]


def foundation_gate(stock, path=FOUNDATION):
    verify_arena(stock)
    path = Path(path)
    main = path.read_bytes()
    if sha(main) != FOUNDATION_SHA or bytes.fromhex(CORE_ID) not in main:
        raise ValueError('exact cold-retry3 MAIN and its embedded build identity are required')
    if image_bytes(main, COUNT_ADDRESS, 4) != b'\xff\xff\x00\x00':
        raise ValueError('unexpected static native text count sentinel')
    if (image_bytes(main, TEXT_RANGE_SITE, len(TEXT_RANGE_CODE)) != TEXT_RANGE_CODE
            or not TEXT_ACCEPTED[0] <= TEXT_COUNT <= TEXT_ACCEPTED[1]):
        raise ValueError('cold-retry3 native locale descriptor limit differs')
    if image_bytes(main, COPY_END_SITE, 8) != COPY_END_NEW:
        raise ValueError('cold-retry3 loader arena reservation differs')
    if any(image_bytes(main, ARENA_BEGIN, ARENA_END - ARENA_BEGIN)):
        raise ValueError('cold-retry3 arena is not empty')
    return main


def read_peers(target=None):
    """Return the committed destination spans of the published peer set.

    The manifest is the coverage-verified default corpus for the pinned
    stock MAIN; an explicit target must match that MAIN. Live WLM decoding
    stays available through peer_destinations with decoded bundles. The
    per-plugin rows run through verify_peer_isolation before the spans
    flatten, so a drifted manifest cannot hide a peer collision.
    """
    if target is not None and target != bytes.fromhex(STOCK_SHA256):
        raise ValueError('pinned peer manifest targets the published stock MAIN')
    manifest = json.loads(PEER_MANIFEST.read_text())
    rows = {plugin: {'spans': [(int(begin, 16), int(end, 16)) for begin, end in row['spans']]}
            for plugin, row in manifest.items()}
    verify_peer_isolation(rows)
    spans = []
    for plugin in sorted(rows):
        spans.extend(rows[plugin]['spans'])
    return spans


def peer_corpus_evidence():
    """Record which committed peer corpus a catalog was checked against.

    The digest and plugin names come straight from the committed manifest,
    so a catalog consumer can see which peer generation produced it.
    """
    data = PEER_MANIFEST.read_bytes()
    return dict(sha256=sha(data), plugins=sorted(json.loads(data)))


def verify_peer_isolation(rows):
    """Fail closed unless peer record spans stay isolated.

    rows is {plugin: {'spans': [(begin, end), ...]}} in the shape of
    peer_manifest_rows. Spans of different plugins must not overlap each
    other, and no span may touch a core component slot or any v0.5.1 arena
    allocation page, so a peer can never race the core components for the
    same bytes at install time.
    """
    core_zones = list(V051_ARENA_PERMISSIONS)
    core_zones.extend((slot, slot + 65536) for slot in SLOTS.values())
    names = sorted(rows)
    for index, first in enumerate(names):
        for begin, end in rows[first]['spans']:
            for zone in core_zones:
                if begin < zone[1] and zone[0] < end:
                    raise ValueError(f'{first} peer record at {begin:#x} overlaps the core '
                                     f'zone {zone[0]:#x}-{zone[1]:#x}')
            for second in names[index + 1:]:
                for other in rows[second]['spans']:
                    if begin < other[1] and other[0] < end:
                        raise ValueError(f'{first} peer record at {begin:#x}-{end:#x} overlaps '
                                         f'{second} peer record at {other[0]:#x}-{other[1]:#x}')
    return None


def peer_destinations(peers):
    """Merge peer spans with the reserved PEER_ARENA slots.

    peers is either the pinned manifest spans from read_peers or decoded
    companion bundles; every variant of each decoded component contributes
    its record destinations. The manifest covers only the standalone WLMs
    (card_wav, cube_lut, portrait_video and sp_af), so the embedded menu and
    fxlog slots stay covered by PEER_ARENA.
    """
    destinations = [(begin, end) for begin, end, _ in PEER_ARENA]
    if not isinstance(peers, dict):
        destinations.extend(peers)
        return destinations
    seen = set()
    for bundle in peers.values():
        for component in bundle['components']:
            if component['sha256'] in seen:
                continue
            seen.add(component['sha256'])
            destinations.extend(_variant_spans([component]))
    return destinations


def _variant_spans(components):
    """Every patch span of every variant of each given component."""
    spans = []
    for component in components:
        for variant in component['variants']:
            raw = decode_component(component['data'], selection=variant['value'])['capsule']
            spans.extend((p.address, p.address + len(p.new)) for p in decode(raw)['patches'])
    return spans


def peer_manifest_rows(bundles):
    """Derive each peer's record coverage from decoded bundles.

    One row per WLM path, keyed by the file stem.  Adjacent and overlapping
    spans merge into maximal intervals, so a row pins the exact covered
    bytes.  Coverage is stable across build hosts (frontend bytes differ)
    and across the release record repacking (it joins adjacent records
    without extending coverage), so the manifest verifies from any stage.
    """
    rows = {}
    for path, bundle in bundles.items():
        coverage = []
        for begin, end in sorted(_variant_spans(bundle['components'])):
            if coverage and begin <= coverage[-1][1]:
                coverage[-1][1] = max(coverage[-1][1], end)
            else:
                coverage.append([begin, end])
        rows[Path(path).stem] = dict(spans=[(begin, end) for begin, end in coverage])
    if len(rows) != len(bundles):
        raise ValueError('duplicate peer names in the given WLM paths')
    return rows


def verify_peer_manifest(bundles, manifest_path=PEER_MANIFEST):
    """Fail closed unless the committed manifest pins exactly these peers.

    The plugin set and each plugin's record coverage must match, and the
    rows must stay isolated.  Whole-file
    and component digests are deliberately not compared: they change with
    the build host and with the release record repacking, while the coverage
    the overlap checks consume does not.
    """
    rows = peer_manifest_rows(bundles)
    verify_peer_isolation(rows)
    manifest = json.loads(manifest_path.read_text())
    if set(rows) != set(manifest):
        raise ValueError('peer manifest plugins differ: committed '
                         + ', '.join(sorted(manifest)) + ' versus peers ' + ', '.join(sorted(rows)))
    for name, row in rows.items():
        coverage = [(int(begin, 16), int(end, 16)) for begin, end in manifest[name]['spans']]
        if row['spans'] != coverage:
            raise ValueError(f'peer manifest differs for {name}: the committed record coverage '
                             'does not match the given WLM; re-run with --update-peer-manifest '
                             'and commit the manifest together with the peer change')
    return rows


def write_peer_manifest(bundles, manifest_path=PEER_MANIFEST):
    """Rewrite the committed manifest from the given peer bundles."""
    rows = peer_manifest_rows(bundles)
    document = {name: dict(spans=[[hex(begin), hex(end)] for begin, end in row['spans']])
                for name, row in sorted(rows.items())}
    manifest_path.write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')
    return document


def validate_record(patch, stock, foundation, *, candidate):
    address = patch.address
    size = len(patch.new)
    end = address + size
    if any(address < cell + width and cell < end for cell, width in CORE_CELLS):
        raise ValueError(f'WLM record touches cold-retry3 core cell at {address:#x}')
    if address < ARENA_END and REVOKED < end:
        raise ValueError(f'WLM record touches loader revocation page at {address:#x}')
    if patch.kind == IMAGE:
        if not ARENA_BEGIN <= address < end <= ARENA_END:
            raise ValueError(f'IMAGE escapes native arena at {address:#x}')
    else:
        root = arena_profile()['resource_roots'][0]
        if (address, size, patch.flags) == (int(root['address'], 0), root['bytes'], POINTER):
            return  # Exact cold-bootstrap resource-root supplement checks its runtime preimage.
        admitted = (0x40200000 <= address < end <= ARENA_BEGIN
                    or ARENA_END <= address < end <= 0x44F6495D
                    or (INIT_RAM_BEGIN <= address < end <= INIT_RAM_BEGIN + INIT_FILE_END - INIT_FILE_BEGIN
                        and patch.flags != INSTRUCTION))
        if not admitted:
            raise ValueError(f'HOOK outside cold-retry3 policy at {address:#x}+{size:#x}')
    if patch.old != image_bytes(foundation, address, size):
        raise ValueError(f'cold-retry3 preimage differs at {address:#x}+{size:#x}')
    if candidate and patch.old != image_bytes(stock, address, size):
        raise ValueError(f'stock MAIN preimage differs at {address:#x}+{size:#x}')


def coalesce(patches, stock, foundation, blocked):
    """Join small same-owner runs within a page, preserving stock gap bytes."""
    spans = []
    for begin, end in sorted(blocked):
        if spans and begin <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(end, spans[-1][1]))
        else:
            spans.append((begin, end))
    starts = [start for start, _ in spans]
    result = []
    for patch in sorted(patches, key=lambda p: p.address):
        if result:
            previous = result[-1]
            end = previous.address + len(previous.new)
            gap = patch.address - end
            stop = patch.address + len(patch.new)
            neighbor = bisect_left(starts, patch.address) - 1
            available = not gap or neighbor < 0 or spans[neighbor][1] <= end
            if (previous.kind == patch.kind and previous.flags == patch.flags
                    and (patch.kind == IMAGE or (patch.kind == HOOK and patch.flags == DATA))
                    and previous.depends == patch.depends == NONE and 0 <= gap <= 64
                    and previous.address // PAGE == (stop - 1) // PAGE and available):
                preimage = image_bytes(stock, end, gap) if gap else b''
                if not gap or preimage == image_bytes(foundation, end, gap):
                    result[-1] = Patch(patch.kind, patch.flags, previous.address,
                                       previous.old + preimage + patch.old,
                                       previous.new + preimage + patch.new)
                    continue
        result.append(patch)
    return sorted(result, key=lambda p: (p.kind, p.address))


def patch_pages(patch):
    last = patch.address + len(patch.new) - 1
    return range(patch.address & -PAGE, (last & -PAGE) + PAGE, PAGE)


def budget(patches, fnc_bytes):
    """Count each virtual page as cold-retry3 does, including its revoked page."""
    pages = {REVOKED}
    flags = {}
    for patch in patches:
        for page in patch_pages(patch):
            if page == REVOKED:
                raise ValueError('WLM record occupies loader revocation page')
            pages.add(page)
            if patch.kind == IMAGE:
                old = flags.setdefault(page, patch.flags)
                if old != patch.flags:
                    raise ValueError(f'RX/RO/RW conflict on arena page {page:#x}')
    writes = sum(len(p.new) for p in patches)
    if len(patches) >= 1024 or len(pages) >= 1536 or writes > 8 << 20 or fnc_bytes > 16 << 20:
        raise ValueError(f'cold-retry3 budget: {len(patches)} records, {len(pages)} pages, '
                         f'{writes} writes, {fnc_bytes} FNC bytes')
    return dict(records=len(patches), pages=len(pages), write_bytes=writes, fnc_bytes=fnc_bytes)
