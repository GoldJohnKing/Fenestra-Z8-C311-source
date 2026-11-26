#include <assert.h>
#include <stdio.h>
/* The feature-suite native bridge retired; only the capability-free generic
 * provider surface of the platform translation unit remains under test. */
#include "../src/platform/z8_c311_full/photo_tools.c"
static FxPhotoToolsControl state;
static FxPlatformOwner owner;
static uint64_t cookie;
static FxServiceRequest q;
static FxServiceReply a;
FxPhotoToolsControl *fx_z8_photo_tools_control(void){return &state;}
static FxResult call(uint32_t op){return fx_photo_tools_resource(&state,op,&owner,71,&cookie,&q,&a);}
int main(void){
    fx_z8_photo_tools_init(&state);assert(!state.supported&&!state.ops&&!state.native);
    assert(!fx_z8_photo_tools_pending(&state));
    q=(FxServiceRequest){.arg={0,0,FX_PHOTO_TOOLS_QUERY,0}};assert(call(FX_RESOURCE_CALL)==FX_CAPABILITY&&!cookie);
    assert(fx_z8_photo_tools_resource(0,FX_RESOURCE_CALL,0,&owner,71,&cookie,&q,&a)==FX_CAPABILITY);
    assert(fx_z8_photo_tools_resume(0)==FX_ARGUMENT&&fx_z8_photo_tools_stop(0)==FX_ARGUMENT);
    assert(!fx_z8_photo_tools_pending(0));fx_z8_photo_tools_poll(0);
    fx_z8_photo_tools_poll(&state);assert(fx_z8_photo_tools_resume(&state)==FX_OK);
    assert(fx_z8_photo_tools_stop(&state)==FX_OK);
    puts("PASS: retired suite backend installs no capability, provider refuses, generic lifecycle guards remain");
}
