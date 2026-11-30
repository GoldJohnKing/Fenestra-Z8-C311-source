/* SPDX-License-Identifier: GPL-3.0-only */
/* Shared native library carrier: the bundle format requires a services
 * frontend; the resident components below it carry the actual sharing. */
#include "fenestra_sdk.h"

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    return 0;
}
