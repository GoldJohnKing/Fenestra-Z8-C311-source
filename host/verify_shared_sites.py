"""Audit a built WLM native component catalog against the shared-sites registry.

The seven pure checks take decoded capsule patches or recipe window metadata
as plain data, so they are unit-testable without build inputs.  verify_catalog
wires them to a catalog directory and raises ValueError naming the site or
owner on any violation.  Imports stay host-only: the catalog builder runs
this inside its `python3 -I` recipe worker.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import struct
import sys

from z8_native_capsule import HOOK, INSTRUCTION, branch_target, decode
from z8_wlm_registry import (ANAMORPHIC_REFINEMENTS, BITS, BRIDGE_EXPORT_NAMES, COMPONENTS,
                              MOV_HOOKS, MOV_OWNER, MOVIE_CLOSE_PREFIX, MOVIE_OPEN_PREFIX,
                              QUALITY_OWNER_ROUTING, ROUTE_CODE, ROUTE_PURPOSE_PREFIX, ROUTE_SITES,
                              SHARED_VIDEO, SLOTS, route_providers_allowed)
# The merged anamorphic refinements belong to the framing component; the
# registry lists the sites, the framing owner is a recipe-level fact.
REFINEMENT_OWNER = 'framing'


def check_mov_records(patches_by_owner):
    """Validate the shared movie hooks among decoded capsule patches.

    Every registry MOV site needs a covering patch, and every patch whose
    byte span covers a MOV site must be an instruction hook owned by the
    movie bridge and carry the registry preimage at the covered offset.
    The replacement bytes hold the bridge branch and are checked by
    check_mov_branches against the catalog controls metadata.
    """
    preimages = {hook['address']: struct.pack('<I', hook['preimage']) for hook in MOV_HOOKS}
    covered = set()
    for owner, patches in patches_by_owner.items():
        for patch in patches:
            end = patch.address + len(patch.new)
            sites = [site for site in preimages if patch.address < site + 4 and site < end]
            if not sites:
                continue
            for site in sites:
                if owner != MOV_OWNER:
                    raise ValueError(f'{owner} patches the shared movie site {site:#x}, '
                                     f'expected {MOV_OWNER}')
                if patch.kind != HOOK or patch.flags != INSTRUCTION:
                    raise ValueError(f'shared movie site {site:#x} is not an instruction hook')
                offset = site - patch.address
                if offset < 0 or offset + 4 > len(patch.old) or patch.old[offset:offset + 4] != preimages[site]:
                    raise ValueError(f'shared movie site {site:#x} preimage differs')
                covered.add(site)
    for site in preimages:
        if site not in covered:
            raise ValueError(f'shared movie site {site:#x} has no patch, expected {MOV_OWNER}')
    return None


def check_mov_branches(patches_by_owner, controls_meta):
    """Validate the MOV replacement words branch to the bridge exports.

    Every shared movie site's replacement bytes must be a B/BL immediate
    whose target lies inside the movie bridge slot and equals the paired
    bridge export address from the catalog controls metadata.
    """
    if len(BRIDGE_EXPORT_NAMES) != len(MOV_HOOKS):
        raise ValueError('bridge export names and movie hooks disagree')
    exports = controls_meta.get(MOV_OWNER, {}).get('exports')
    if not exports:
        raise ValueError(f'{MOV_OWNER} controls metadata is missing')
    addresses = {}
    for export in exports:
        if export['name'] in addresses:
            raise ValueError(f'{MOV_OWNER} exports {export["name"]} twice')
        addresses[export['name']] = export['address']
    slot_begin, slot_end = SLOTS[MOV_OWNER], SLOTS[MOV_OWNER] + 65536
    for name, hook in zip(BRIDGE_EXPORT_NAMES, MOV_HOOKS):
        site = hook['address']
        if name not in addresses:
            raise ValueError(f'{MOV_OWNER} does not export {name}')
        covering = [patch for patch in patches_by_owner.get(MOV_OWNER, ())
                    if patch.address < site + 4 and site < patch.address + len(patch.new)]
        for patch in covering:
            offset = site - patch.address
            if offset < 0 or offset + 4 > len(patch.new):
                raise ValueError(f'shared movie site {site:#x} replacement is truncated')
            word = struct.unpack_from('<I', patch.new, offset)[0]
            target = branch_target(site, word)
            if target is None:
                raise ValueError(f'shared movie site {site:#x} replacement is not a branch')
            if not slot_begin <= target < slot_end:
                raise ValueError(f'shared movie site {site:#x} branches to {target:#x} '
                                 f'outside the bridge slot')
            if target != addresses[name]:
                raise ValueError(f'shared movie site {site:#x} branches to {target:#x} '
                                 f'instead of the {name} export {addresses[name]:#x}')
    return None


def _covering_window(windows, site):
    """Return the one window whose byte span covers `site`, or None."""
    covering = [window for window in windows
                if int(window['address'], 16) <= site < int(window['address'], 16) + window['bytes']]
    if len(covering) > 1:
        raise ValueError(f'overlapping windows cover shared site {site:#x}')
    return covering[0] if covering else None


def check_route_windows(windows, routes_detail):
    """Validate the declared route windows and their provider detail.

    Every declared route site needs one shared.menu window whose purpose
    names the route and one providers entry in the detail; every detail
    entry must sit on a declared site with a provider subset the registry
    allows, carry a target inside the shared trampoline bases, and have a
    shared.menu window covering that target.
    """
    declared = dict(ROUTE_SITES)
    trampoline_bases = {ROUTE_CODE, ROUTE_CODE + 0x40, ROUTE_CODE + 0x80}
    for site in declared:
        window = _covering_window(windows, site)
        if window is None:
            raise ValueError(f'shared route site {site:#x} has no window')
        if window['owner'] != SHARED_VIDEO:
            raise ValueError(f'shared route {site:#x} is owned by {window["owner"]}, '
                             f'expected {SHARED_VIDEO}')
        if not window['purpose'].startswith(ROUTE_PURPOSE_PREFIX):
            raise ValueError(f'shared route {site:#x} purpose {window["purpose"]!r} differs')
        entry = routes_detail.get(hex(site))
        if entry is None or 'providers' not in entry:
            raise ValueError(f'shared route site {site:#x} has no providers entry')
        if 'target' not in entry:
            raise ValueError(f'shared route site {site:#x} has no target')
        target = int(entry['target'], 16)
        if target not in trampoline_bases:
            raise ValueError(f'shared route {site:#x} target {target:#x} is outside the '
                             f'trampoline bases {sorted(hex(base) for base in trampoline_bases)}')
        trampoline = _covering_window(windows, target)
        if trampoline is None or trampoline['owner'] != SHARED_VIDEO:
            raise ValueError(f'shared route {site:#x} target {target:#x} has no shared trampoline '
                             f'window')
    for key, entry in routes_detail.items():
        route_providers_allowed(int(key, 16), frozenset(entry.get('providers', ())))
    for window in windows:
        if window['purpose'].startswith(ROUTE_PURPOSE_PREFIX) and int(window['address'], 16) not in declared:
            raise ValueError(f'undeclared shared route window at {window["address"]}')
    return None


def check_route_providers_complete(routes_detail):
    """Validate that every route site carries its full declared provider set.

    The all-owners recipe is what the catalog audit consumes; a provider
    missing from the detail there means the recipe silently degraded to a
    single-provider direct branch, so equality, not the subset check of
    check_route_windows, is required.
    """
    declared = dict(ROUTE_SITES)
    for key, entry in routes_detail.items():
        site = int(key, 16)
        allowed = declared.get(site)
        if allowed is None:
            raise ValueError(f'{site:#x} is not a declared shared route site')
        if frozenset(entry.get('providers', ())) != allowed:
            raise ValueError(f'shared route {site:#x} providers {sorted(frozenset(entry.get("providers", ())))} '
                             f'differ from the declared {sorted(allowed)}')
    for site in declared:
        if hex(site) not in routes_detail:
            raise ValueError(f'shared route site {site:#x} has no providers entry')
    return None


def check_refinement_windows(windows):
    """Validate anamorphic refinement windows keep both merged contributions."""
    for site in ANAMORPHIC_REFINEMENTS:
        window = _covering_window(windows, site)
        if window is None:
            raise ValueError(f'anamorphic refinement {site:#x} has no window')
        if window['owner'] != REFINEMENT_OWNER:
            raise ValueError(f'anamorphic refinement {site:#x} is owned by {window["owner"]}, '
                             f'expected {REFINEMENT_OWNER}')
        if '; ' not in window['purpose']:
            raise ValueError(f'anamorphic refinement {site:#x} purpose {window["purpose"]!r} '
                             f'lost a merged contribution')
    return None


def check_quality_owners(windows):
    """Validate quality routing windows carry their declared owners."""
    for site, owner in QUALITY_OWNER_ROUTING.items():
        window = _covering_window(windows, site)
        if window is None:
            raise ValueError(f'quality window {site:#x} is missing')
        if window['owner'] != owner:
            raise ValueError(f'quality window {site:#x} is owned by {window["owner"]}, '
                             f'expected {owner}')
    return None


def check_bridge_exports(controls_meta):
    """Validate the movie bridge and component export names in catalog controls.

    The bridge exports exactly the two video hook names; every feature
    component exports its movie open and close entry points.
    """
    bridge = controls_meta.get(MOV_OWNER)
    if bridge is None:
        raise ValueError(f'{MOV_OWNER} controls metadata is missing')
    names = [export['name'] for export in bridge['exports']]
    expected = list(BRIDGE_EXPORT_NAMES)
    if names != expected:
        raise ValueError(f'{MOV_OWNER} exports {names} instead of {expected}')
    for component in COMPONENTS:
        entry = controls_meta.get(component)
        if entry is None:
            raise ValueError(f'{component} controls metadata is missing')
        names = [export['name'] for export in entry['exports']]
        for expected in (MOVIE_OPEN_PREFIX + component, MOVIE_CLOSE_PREFIX + component):
            if expected not in names:
                raise ValueError(f'{component} does not export {expected}')
    return None


def verify_catalog(catalog_dir, catalog_file='catalog.json'):
    """Audit a built catalog directory against the shared-sites registry.

    Reads the named catalog file, the all-owners recipe and every capsule,
    runs the seven checks and returns the report dict.  Raises ValueError
    naming the site or owner on any violation.  The catalog builder audits
    its pending file before the final catalog.json exists, so the file name
    stays a parameter; every other caller keeps the default.
    """
    catalog_dir = Path(catalog_dir)
    catalog = json.loads((catalog_dir / catalog_file).read_text(encoding='utf-8'))
    recipe_name = catalog.get('full_recipe', {}).get('file', 'all-owners-recipe.json')
    recipe = json.loads((catalog_dir / recipe_name).read_text(encoding='utf-8'))
    if recipe.get('mask') != sum(BITS.values()):
        raise ValueError(f'{recipe_name} is not the all-owners recipe')
    windows = recipe['windows']
    routes_detail = recipe['detail']['routes']
    patches_by_owner = {}
    capsules = 0
    for component in catalog['components']:
        for variant in component['variants']:
            owner = PurePosixPath(variant['capsule']).parts[0]
            blob = (catalog_dir / variant['capsule']).read_bytes()
            patches_by_owner.setdefault(owner, []).extend(decode(blob)['patches'])
            capsules += 1
    check_mov_records(patches_by_owner)
    check_mov_branches(patches_by_owner, catalog['controls'])
    check_route_windows(windows, routes_detail)
    check_route_providers_complete(routes_detail)
    check_refinement_windows(windows)
    check_quality_owners(windows)
    check_bridge_exports(catalog['controls'])
    return _report(patches_by_owner, windows, routes_detail, catalog['controls'], capsules)


def _report(patches_by_owner, windows, routes_detail, controls_meta, capsules):
    """Summarise what the audit observed, keyed for catalog embedding."""
    mov_sites = {}
    for hook in MOV_HOOKS:
        hooks = [patch for patch in patches_by_owner.get(MOV_OWNER, ())
                 if patch.address == hook['address']]
        mov_sites[hex(hook['address'])] = dict(owner=MOV_OWNER, preimage=hex(hook['preimage']),
                                               records=len(hooks))
    routes = {}
    for site in dict(ROUTE_SITES):
        entry = routes_detail.get(hex(site), {})
        routes[hex(site)] = dict(owner=_covering_window(windows, site)['owner'],
                                 providers=sorted(entry.get('providers', {})))
    refinements = {hex(site): _covering_window(windows, site)['owner']
                   for site in ANAMORPHIC_REFINEMENTS}
    quality_routing = {hex(site): _covering_window(windows, site)['owner']
                       for site in QUALITY_OWNER_ROUTING}
    bridge_exports = {owner: [export['name'] for export in controls_meta[owner]['exports']]
                      for owner in (MOV_OWNER, *COMPONENTS)}
    return dict(mov_sites=mov_sites, routes=routes, refinements=refinements,
                quality_routing=quality_routing, bridge_exports=bridge_exports,
                capsules=dict(owners=sorted(patches_by_owner), capsules=capsules,
                              patches=sum(len(patches) for patches in patches_by_owner.values())))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, required=True,
                        help='built native component catalog directory')
    args = parser.parse_args(argv)
    try:
        report = verify_catalog(args.catalog)
    except ValueError as error:
        print(f'shared-sites audit failed: {error}', file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
