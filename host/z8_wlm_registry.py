"""Shared WLM registry: the component topology every builder agrees on.

Pure data and pure functions, no imports, so `python3 -I` workers can
read it without site-packages.  These are the values the builders used inline: slots and
ranks from build_wlm_native_components, selector masks from its V051
table, the shared bundle and packaging embed topology that
package_wlm_native_components routes through here, provider
names and the movie bridge dispatch order from nativepacks/wlm_controls.
DEPENDENCIES maps each owner to its exact upstream dependency; log_colour
has none.  The shared sites below are this repository's arbitration
decisions (movie hook delegation, route trampolines, anamorphic
refinements, quality owner routing), not upstream-internal layering.
ROUTE_PURPOSE_PREFIX is the single source of the route purpose text: the
recipe composer imports it, and BRIDGE_EXPORT_NAMES holds the bridge
export contract, so the audit reads them here instead of keeping its own
copies.  manifest() projects the
whole registry as plain data for build outputs.
"""

COMPONENTS = ('framing', 'prores', 'h265', 'log_colour', 'photo_tools')
BITS = {'framing': 1, 'prores': 2, 'h265': 4, 'log_colour': 8, 'photo_tools': 16}
SHARED_LOCALE = 'shared.locale'
SHARED_VIDEO = 'shared.menu'
SHARED_QUALITY = 'shared.quality'
SLOTS = {'shared.movie': 0x408d0000, 'prores': 0x408e0000, 'h265': 0x408f0000,
         'log_colour': 0x40900000, 'framing': 0x40910000, 'photo_tools': 0x40920000,
         'shared.locale': 0x40930000}
CONTROLS_DIRS = {'shared.movie': 'bridge', 'shared.locale': 'locale'}
RANKS = {'framing': 10, 'prores': 11, 'h265': 12, 'log_colour': 13, 'photo_tools': 14,
         'shared.locale': 90, 'shared.menu': 0, 'shared.quality': 0, 'shared.movie': 100}
SELECTORS = {'shared.locale': 2, 'shared.menu': 31, 'shared.quality': 6}
DEPENDENCIES = {
    'framing': {'symbol': 'controls.movie_close_original.framing', 'address': 0x40960870,
                'unit': 'opengate', 'upstream_symbol': 'writer_close_hook'},
    'prores': {'symbol': 'controls.dependency.tier_republish.prores', 'address': 0x40a41250,
               'unit': 'quality', 'upstream_symbol': 'tier_star_republish'},
    'h265': {'symbol': 'controls.dependency.tier_republish.h265', 'address': 0x40a41250,
             'unit': 'quality', 'upstream_symbol': 'tier_star_republish'},
    'photo_tools': {'symbol': 'controls.dependency.psm_worker.photo_tools', 'address': 0x409a4550,
                    'unit': 'pixelshift', 'upstream_symbol': 'psm_worker'}}
PROVIDER_NAMES = {'framing': 'camera.video.framing', 'prores': 'camera.video.prores',
                  'h265': 'camera.video.h265', 'log_colour': 'camera.video.log_colour',
                  'photo_tools': 'camera.photo.tools'}
BRIDGE_ORDER = ('prores', 'h265', 'log_colour', 'framing', 'photo_tools')
BRIDGE_UPSTREAM_INDEX = 3
MOVIE_OPEN_PREFIX = 'controls.movie_open.'
MOVIE_CLOSE_PREFIX = 'controls.movie_close.'
MOV_CLOSE = 0x40ceef10
MOV_OWNER = 'shared.movie'
# The card-level shared.wlm bundle: the three resident shared components in
# fixed order.  The packaging model always includes them, so every installed
# feature set sees them exactly once, whatever feature wlm files are present.
SHARED_BUNDLE = (SHARED_LOCALE, SHARED_VIDEO, MOV_OWNER)
# What each feature still embeds inside its own wlm next to itself: nothing
# but its declared quality dependency.  The shared bundle carries the rest.
PACKAGING = {
    'framing': (),
    'log_colour': (),
    'photo_tools': (),
    'prores': (SHARED_QUALITY,),
    'h265': (SHARED_QUALITY,)}
MOV_HOOKS = (
    {'address': 0x40cebe3c, 'preimage': 0xf9000268, 'symbol': 'fx_wlm_video_open_hook'},
    {'address': 0x40ceef10, 'preimage': 0xf81e0ff4, 'symbol': 'fx_wlm_video_close_hook'})
# The movie bridge exports exactly this name pair (movie_bridge.c); the
# audit compares catalog controls metadata against it.
BRIDGE_EXPORT_NAMES = ('controls.video_open_hook', 'controls.video_close_hook')
# The resident locale pack exports exactly this DATA symbol name (locale.c
# uses the FX_NATIVE_LOCALE_SYMBOL macro with the same value).  The arena
# locale contract in z8_native_arena.py keeps its own literal on purpose:
# it is a generic prerequisite, independent of the WLM feature producers.
LOCALE_EXPORT_NAME = 'camera.locale.text'
# Declaration order is a byte-level fact: it reproduces the insertion order
# of the routes dict in _compose_recipe_v051, which fixes detail.routes key
# order in catalog/all-owners-recipe.json.
ROUTE_SITES = (
    (0x403a036c, frozenset(('framing', 'photo_tools'))),
    (0x4032dc64, frozenset(('quality', 'photo_tools'))),
    (0x4032dd34, frozenset(('quality', 'photo_tools'))))
ROUTE_CODE = 0x40980100
# The recipe composer imports this prefix and writes route window purposes
# as the prefix plus the site address; the audit matches windows by it.
ROUTE_PURPOSE_PREFIX = 'shared native route'
ANAMORPHIC_REFINEMENTS = (0x40960c98, 0x40962b58, 0x409616a4, 0x407138d0)
QUALITY_OWNER_ROUTING = {0x440c7b58: 'h265', 0x440c7b60: 'h265', 0x40a20000: 'h265',
                         0x440c7b68: 'prores'}


def route_sites_for(provider):
    """Sites whose declared providers include `provider`, in declaration order."""
    return tuple(site for site, allowed in ROUTE_SITES if provider in allowed)


def quality_owner(site):
    """Owner of a quality window; every unlisted site belongs to shared.quality."""
    return QUALITY_OWNER_ROUTING.get(site, SHARED_QUALITY)


def route_providers_allowed(site, providers):
    """Validate that `providers` is a subset of the site's declared providers."""
    allowed = dict(ROUTE_SITES).get(site)
    if allowed is None:
        raise ValueError(f'{site:#x} is not a declared shared route site')
    if not frozenset(providers) <= allowed:
        raise ValueError(f'unexpected providers {sorted(frozenset(providers))} '
                         f'for shared route {site:#x}, allowed {sorted(allowed)}')
    return None


def manifest():
    """Project the whole registry as plain data for build outputs.

    Addresses, slots and preimages render as hex strings; providers sort
    alphabetically.  shared.menu and shared.quality own recipe windows in
    the stock image instead of resident images, so their component rows
    carry no slot and no controls directory.  The shared_bundle row names
    the card-level bundle and the components it always contributes.

    Each routes[].code_base value is the shared route-trampoline base
    address (ROUTE_CODE), not that site's own code address: the three
    trampolines sit at this base and at +0x40 and +0x80 from it, per-site
    offsets chosen by the recipe composer, not this registry.
    """
    rows = [dict(id=owner, bit=BITS.get(owner, 0),
                 slot=hex(SLOTS[owner]) if owner in SLOTS else None,
                 rank=RANKS[owner],
                 controls_dir=CONTROLS_DIRS.get(owner, owner) if owner in SLOTS else None)
            for owner in (*COMPONENTS, SHARED_LOCALE, SHARED_VIDEO, SHARED_QUALITY, MOV_OWNER)]
    bridge = dict(owner=MOV_OWNER, order=list(BRIDGE_ORDER), upstream_index=BRIDGE_UPSTREAM_INDEX,
                  opens=[MOVIE_OPEN_PREFIX + name for name in BRIDGE_ORDER],
                  closes=[MOVIE_CLOSE_PREFIX + name for name in BRIDGE_ORDER])
    mov_sites = [dict(address=hex(hook['address']), owner=MOV_OWNER,
                      preimage=hex(hook['preimage']), symbol=hook['symbol'])
                 for hook in MOV_HOOKS]
    routes = [dict(address=hex(site), providers=sorted(providers), code_base=hex(ROUTE_CODE))
              for site, providers in ROUTE_SITES]
    refinements = dict(anamorphic=[hex(site) for site in ANAMORPHIC_REFINEMENTS],
                       quality_owner_routing={hex(site): owner
                                              for site, owner in QUALITY_OWNER_ROUTING.items()})
    packaging = {name: list(shared) for name, shared in PACKAGING.items()}
    shared_bundle = dict(id='shared', components=list(SHARED_BUNDLE))
    return dict(schema='fenestra.wlm-shared-sites/v1', components=rows, bridge=bridge,
                mov_sites=mov_sites, routes=routes, refinements=refinements,
                packaging=packaging, shared_bundle=shared_bundle)
