"""Shared WLM registry: the component topology every builder agrees on.

Pure data, no imports, so `python3 -I` workers can read it without
site-packages.  These are the values the builders used inline: slots and
ranks from build_wlm_native_components, selector masks from its V051
table, packaging owners from package_wlm_native_components, provider
names and the movie bridge dispatch order from nativepacks/wlm_controls.
DEPENDENCIES maps each owner to its exact upstream dependency; log_colour
has none.  Shared sites and manifest() arrive with later tasks.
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
PACKAGING = {
    'framing': ['shared.locale', 'shared.menu', 'shared.movie'],
    'log_colour': ['shared.locale', 'shared.menu', 'shared.movie'],
    'photo_tools': ['shared.locale', 'shared.menu', 'shared.movie'],
    'prores': ['shared.locale', 'shared.menu', 'shared.quality', 'shared.movie'],
    'h265': ['shared.locale', 'shared.menu', 'shared.quality', 'shared.movie']}
MOVIE_OPEN_PREFIX = 'controls.movie_open.'
MOVIE_CLOSE_PREFIX = 'controls.movie_close.'
