/* SPDX-License-Identifier: GPL-3.0-only
 * camera.video.prores/v1: copied control messages, no module code in Nikon tasks.
 */
#ifndef FENESTRA_PRORES_H
#define FENESTRA_PRORES_H
#include "fenestra_platform.h"
#define FX_PRORES_ABI 1u
#define FX_PRORES_MOVIES 32u
enum {FX_PRORES_QUERY,FX_PRORES_SELECT};
enum {FX_PRORES_HQ,FX_PRORES_STANDARD,FX_PRORES_LT,FX_PRORES_PROXY};
enum {FX_PRORES_ENABLED=1u,FX_PRORES_RECORDING=2u,FX_PRORES_REVOKED=4u,FX_PRORES_FAULT=8u};
typedef struct {uint32_t abi,bytes,grade,reserved;} FxProResSelection;
typedef struct {uint32_t abi,bytes,grades,selected,flags,movies,fault,revision;} FxProResStatus;
#endif
