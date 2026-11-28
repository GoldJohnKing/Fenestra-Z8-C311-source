#ifndef FENESTRA_TEXT_H
#define FENESTRA_TEXT_H
#include "fenestra.h"
#include "fenestra_file_observer.h"

enum { FX_TEXT_CREATE=1,FX_TEXT_READ=2 };
typedef struct {
    void *context;
    int32_t (*open)(void *,const char *,uint32_t);
    uint32_t (*write)(void *,int32_t,const void *,uint32_t,uint32_t *);
    uint32_t (*read)(void *,int32_t,void *,uint32_t,uint32_t *);
    uint32_t (*close)(void *,int32_t);
} FxTextFiles;
#endif
