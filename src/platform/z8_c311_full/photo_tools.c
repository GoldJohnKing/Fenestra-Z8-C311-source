/* SPDX-License-Identifier: GPL-3.0-only
 * Capability-free Photo Tools provider for the Z8 platform. The experimental
 * feature-suite native backend was retired; only the generic provider
 * surface for the shared header remains.
 */
#include "fenestra_photo_tools.h"
#include "fenestra_memory.h"
void fx_z8_photo_tools_init(FxPhotoToolsControl *s){fx_photo_tools_init(s,0u,0);}
uint32_t fx_z8_photo_tools_pending(FxPhotoToolsControl *s){return s?atomic_load_explicit(&s->running,memory_order_acquire):0u;}
void fx_z8_photo_tools_poll(FxPhotoToolsControl *s){fx_photo_tools_poll(s);}
FxResult fx_z8_photo_tools_resume(FxPhotoToolsControl *s){
    if(!s)return FX_ARGUMENT;
    if(atomic_load_explicit(&s->running,memory_order_acquire)||atomic_load(&s->fault))return FX_BUSY;
    atomic_store(&s->cancel,0u);atomic_store(&s->revoked,0u);return FX_OK;
}
FxResult fx_z8_photo_tools_stop(FxPhotoToolsControl *s){
    if(!s)return FX_ARGUMENT;atomic_store(&s->revoked,1u);atomic_store(&s->cancel,1u);
    return atomic_load_explicit(&s->running,memory_order_acquire)||atomic_load(&s->fault)?FX_BUSY:FX_OK;
}
extern FxPhotoToolsControl *fx_z8_photo_tools_control(void);
FxResult fx_z8_photo_tools_resource(void *context,uint32_t operation,const FxNamedBinding *binding,FxPlatformOwner *o,uint64_t token,uint64_t *cookie,const FxServiceRequest *q,FxServiceReply *a){
    (void)context;(void)binding;return fx_photo_tools_resource(fx_z8_photo_tools_control(),operation,o,token,cookie,q,a);
}
