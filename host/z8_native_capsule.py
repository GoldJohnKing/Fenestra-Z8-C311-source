"""胶囊记录格式与策略库"""
from dataclasses import dataclass
import hashlib
import struct

from z8_native_profile import BASE, STOCK_SHA256

MAGIC=b'FXCAPS1\0'
HEADER=128
RECORD=112
IMAGE=1
HOOK=2
EXEC=1
WRITE=2
INSTRUCTION=4
POINTER=8
DATA=16
NONE=0xffffffff
from z8_native_arena import (ARENA_BEGIN, ARENA_END, COPY_END_SITE, COPY_END_OLD, COPY_END_NEW,
    INIT_FILE_BEGIN, INIT_FILE_END, INIT_RAM_BEGIN, ALIAS_DELTA, arena_profile, sha, verify_arena)
# v0.5.1 recipe IMAGE pages, independent of the fixed-slot ELF segments.
# Literal pools embedded in prebuilt native routines stay with those routines.
V051_CODE_AREAS = (
    (0x40951000, 0x40952000), (0x40960000, 0x40969000),
    (0x40970000, 0x40971000), (0x40980000, 0x40981000),
    (0x40990000, 0x409B0000), (0x409D8000, 0x409D9000),
    (0x409F0000, 0x409FB000), (0x409FC000, 0x409FD000),
    (0x40A00000, 0x40A01000), (0x40A10000, 0x40A11000),
    (0x40A41000, 0x40A42000), (0x40B00000, 0x40B01000),
    (0x40B82000, 0x40B83000), (0x40B84000, 0x40B85000),
    (0x40BA0000, 0x40BA2000), (0x40BA4000, 0x40BA7000),
    (0x40BA8000, 0x40BA9000), (0x40BAA000, 0x40BAB000),
)
V051_READONLY_AREAS = (
    (0x408C0000, 0x408C6000), (0x40953000, 0x40955000),
    (0x40957000, 0x40958000), (0x40974000, 0x40976000),
    (0x40981000, 0x40982000), (0x409DA000, 0x409DB000),
    (0x409EC000, 0x409ED000), (0x40A01000, 0x40A02000),
    (0x40A12000, 0x40A14000), (0x40A20000, 0x40A24000),
    (0x40A30000, 0x40A32000), (0x40A40000, 0x40A41000),
    (0x40A50000, 0x40AF0000), (0x40B08000, 0x40B0B000),
    (0x40B10000, 0x40B11000), (0x40B20000, 0x40B45000),
    (0x40B48000, 0x40B49000), (0x40B80000, 0x40B81000),
    (0x40B90000, 0x40B93000), (0x40B95000, 0x40B97000),
    (0x40BA2000, 0x40BA3000), (0x40BA7000, 0x40BA8000),
    (0x40BA9000, 0x40BAA000),
)
V051_WRITABLE_AREAS = (
    (0x409FD000, 0x409FE000), (0x40B50000, 0x40B52000), (0x40BD0000, 0x40BD1000),
)
V051_ARENA_PERMISSIONS = {
    **{span: EXEC for span in V051_CODE_AREAS},
    **{span: 0 for span in V051_READONLY_AREAS},
    **{span: WRITE for span in V051_WRITABLE_AREAS},
}



@dataclass(frozen=True)
class Patch:
    kind:int
    flags:int
    address:int
    old:bytes
    new:bytes
    depends:int=NONE


def _spans_disjoint(spans,label):
    previous=None
    for start,end in sorted(spans):
        if start>=end or (previous is not None and start<previous):
            raise ValueError(label+' windows overlap or are empty')
        previous=end


def encode(patches,package_id,requires_id,entry=0):
    if not 1<=len(patches)<=1024 or not 0<package_id<1<<64 or not 0<=requires_id<1<<64:
        raise ValueError('capsule count or opaque identity outside supported bounds')
    payload=bytearray()
    records=bytearray()
    data_base=HEADER+RECORD*len(patches)
    for patch in patches:
        new_offset=data_base+len(payload);payload.extend(patch.new)
        old_offset=data_base+len(payload);payload.extend(patch.old)
        records.extend(struct.pack('<IIQIIII32s32s16s',patch.kind,patch.flags,patch.address,len(patch.new),
            new_offset,old_offset,patch.depends,bytes.fromhex(sha(patch.old)),bytes.fromhex(sha(patch.new)),bytes(16)))
    body=bytes(records+payload)
    header=struct.pack('<8s6I32s32s4Q',MAGIC,1,HEADER,HEADER+len(body),len(patches),HEADER,0,
        bytes.fromhex(STOCK_SHA256),bytes.fromhex(sha(body)),package_id,requires_id,
        sum(len(p.new) for p in patches),entry)
    result=header+body
    decode(result)
    return result


def decode(blob):
    if len(blob)<HEADER or len(blob)>16*1024*1024:
        raise ValueError('capsule size outside bounds')
    magic,abi,header,size,count,offset,flags,target,body,package,requires,total,entry=struct.unpack_from('<8s6I32s32s4Q',blob)
    if (magic,abi,header,size,offset,flags)!=(MAGIC,1,HEADER,len(blob),HEADER,0) or not package:
        raise ValueError('capsule header differs')
    if not 1<=count<=1024 or HEADER+count*RECORD>len(blob) or target.hex()!=STOCK_SHA256:
        raise ValueError('capsule target or record table differs')
    if body.hex()!=sha(blob[HEADER:]):
        raise ValueError('capsule body SHA-256 differs')
    patches=[];payloads=[];seen_hook=False
    for i in range(count):
        kind,fl,address,n,new,old,depends,old_sha,new_sha,reserved=struct.unpack_from('<IIQIIII32s32s16s',blob,HEADER+i*RECORD)
        if reserved!=bytes(16) or not 0<n<=1024*1024 or address+n>1<<64:
            raise ValueError('record reserved, length or address invalid')
        if kind==IMAGE:
            if seen_hook or fl not in (0,EXEC,WRITE) or depends!=NONE:
                raise ValueError('IMAGE prefix, permissions or dependency invalid')
        elif kind==HOOK:
            seen_hook=True
            if fl not in (INSTRUCTION,POINTER,DATA):raise ValueError('HOOK type invalid')
            if depends!=NONE and (depends>=i or patches[depends].kind!=IMAGE):
                raise ValueError('HOOK dependency is not an earlier IMAGE')
            if fl==INSTRUCTION and (address%4 or n%4):raise ValueError('instruction hook alignment differs')
            if fl==POINTER and (address%8 or n%8):raise ValueError('pointer hook alignment differs')
        else:raise ValueError('unsupported record kind (BOOT_ONLY is never a runtime record)')
        for start in (new,old):
            if start<HEADER+count*RECORD or start+n>len(blob):raise ValueError('record payload outside package')
            payloads.append((start,start+n))
        old_bytes=blob[old:old+n];new_bytes=blob[new:new+n]
        if old_sha.hex()!=sha(old_bytes) or new_sha.hex()!=sha(new_bytes):raise ValueError('record payload SHA-256 differs')
        patches.append(Patch(kind,fl,address,old_bytes,new_bytes,depends))
    _spans_disjoint(payloads,'payload')
    _spans_disjoint([(p.address,p.address+len(p.new)) for p in patches],'destination')
    if sum(len(p.new) for p in patches)!=total or total>8*1024*1024:
        raise ValueError('capsule total-write bytes differ')
    if entry and (entry%4 or not any(p.kind==IMAGE and p.flags==EXEC and p.address<=entry and entry+4<=p.address+len(p.new) for p in patches)):
        raise ValueError('capsule entry is not in a package EXEC IMAGE')
    return dict(patches=patches,package_id=package,requires_id=requires,entry=entry,total_write_bytes=total,
                sha256=sha(blob),stock_main_sha256=target.hex())



def branch_word(source,target,*,linked=False):
    """Encode an AArch64 B (or BL with linked=True) immediate from source to target."""
    delta=target-source
    if delta%4 or not -(1<<27)<=delta<1<<27:raise ValueError('native branch is out of range')
    return struct.pack('<I',(0x94000000 if linked else 0x14000000)|((delta//4)&0x3ffffff))


def branch_target(source,word):
    """Return the target of a B/BL immediate word at source, or None if it is not one."""
    if word&0x7c000000!=0x14000000:return None
    immediate=word&0x3ffffff
    if immediate&0x2000000:immediate-=0x4000000
    return source+immediate*4


def elf_load_segments(elf,*,entry,count):
    """Validate the fixed ET_EXEC AArch64 ELF header and yield its program-header rows.

    Checks the shared mechanics only: the ELF64 little-endian identity, ET_EXEC,
    the AArch64 machine, the expected entry, the 56-byte program-header stride
    and the exact segment count.  Every slot, permission and bounds policy
    stays with the calling builder.
    """
    kind,machine,_,elf_entry,table,_,_,_,stride,phnum,*_=struct.unpack_from('<HHIQQQIHHHHHH',elf,16)
    if (elf[:7],kind,machine,elf_entry,stride,phnum)!=(b'\x7fELF\x02\x01\x01',2,183,entry,56,count):
        raise ValueError('unexpected fixed AArch64 ELF layout')
    for index in range(count):
        typ,flags,offset,virtual,physical,file_bytes,memory_bytes,alignment=struct.unpack_from('<II6Q',elf,table+index*56)
        yield index,typ,flags,offset,virtual,physical,file_bytes,memory_bytes,alignment



def _elf_symbol_bytes(controls,name,n):
    address=controls['symbols'].get(name)
    if address is None or controls['symbol_sizes'].get(name,0)<n:
        raise ValueError('controls metadata symbol missing or short: '+name)
    for segment in controls['segments']:
        if segment['va']<=address and address+n<=segment['va']+segment['memory_bytes']:
            at=address-segment['va']
            return segment['data'][at:at+n]
    raise ValueError('controls metadata is outside sealed PT_LOAD: '+name)



def _runtime_address(offset,n):
    if INIT_FILE_BEGIN<=offset and offset+n<=INIT_FILE_END:
        return INIT_RAM_BEGIN+offset-INIT_FILE_BEGIN,'init-ram'
    if offset<INIT_FILE_END and offset+n>INIT_FILE_BEGIN:
        raise ValueError('window crosses the initialized-RAM mapping boundary')
    return BASE+offset,'image-va'



def derive_native_text(stock,upstream,rows,*,shared_tables=False):
    # This is the offset-table bound, not the native accepted-ID limit. The
    # latter is shared with font/attribute lookups and the core namespace.
    count_address=0xa0281cd5c
    count_offset=INIT_FILE_BEGIN+count_address-INIT_RAM_BEGIN
    original=stock[count_offset:count_offset+4]
    original_count=int.from_bytes(original,'little')
    if original_count!=65535:raise ValueError('original native text-count sentinel preimage differs')
    original_directories=struct.unpack_from('<36Q',stock,0x311c5a0)
    original_stride=original_directories[1]-original_directories[0]
    if not original_stride or original_stride%4 or any(p!=original_directories[0]+i*original_stride for i,p in enumerate(original_directories)):
        raise ValueError('original 36-language text table stride differs')
    stock_count=original_stride//4-1
    directories=struct.unpack_from('<36Q',upstream,0x311c5a0)
    original_pools=struct.unpack_from('<36Q',stock,0x387af58)
    pool_directories=struct.unpack_from('<36Q',upstream,0x387af58) if shared_tables else original_pools
    table_count=len(set(directories)) if shared_tables else 36
    tables=[r for r in rows if r['purpose']=='shared 36 language offset tables']
    pools=[r for r in rows if r['purpose']=='shared selected-feature strings']
    if len(tables)!=1 or len(pools)!=1 or tables[0]['bytes']%(table_count*4):
        raise ValueError('shared native text tables/pool are not one exact 36-language bank')
    table_offset=int(tables[0]['offset'],0);pool_offset=int(pools[0]['offset'],0)
    entries=tables[0]['bytes']//(table_count*4);count=entries-1;stride=entries*4
    if not stock_count<count<65536:raise ValueError('derived native text count outside supported width')
    expected=tuple(BASE+table_offset+i*stride for i in range(table_count))
    if shared_tables:
        if set(directories)!=set(expected) or any(p not in original_pools for p in pool_directories):
            raise ValueError('v0.5.1 language bank alias escapes its stock pool or shared table')
    elif directories!=expected:
        raise ValueError('native text directory stride differs')
    for language in range(36):
        original_table=original_directories[language]-BASE
        pool=pool_directories[language]-BASE
        at=directories[language]-BASE
        prefix=(stock_count+1)*4
        if upstream[at:at+prefix]!=stock[original_table:original_table+prefix]:
            raise ValueError('native original text offset prefix differs')
        if shared_tables and pool_directories[language]!=original_pools[language]:
            first=struct.unpack_from('<i',stock,original_table)[0]
            last=struct.unpack_from('<i',stock,original_table+4*stock_count)[0]
            original_pool=original_pools[language]-BASE
            if stock[pool+first:pool+last]!=stock[original_pool+first:original_pool+last]:
                raise ValueError('v0.5.1 language bank alias changes stock pool bytes')
        # Slot stock_count is the original endpoint/spacer. New translated
        # strings begin at stock_count+1; every new endpoint is inside the
        # actual shared selected-feature UTF-16 pool, not an inferred address.
        for ident in range(stock_count+1,count):
            start,stop=struct.unpack_from('<ii',upstream,at+ident*4)
            start+=pool;stop+=pool
            if not pool_offset<=start<=stop<=pool_offset+pools[0]['bytes'] or (stop-start)%2:
                raise ValueError('native selected text endpoint escapes actual string pool')
    info=dict(original_count=original_count,stock_text_count=stock_count,loaded_count=count,languages=36,entries_per_language=entries,
        table_address=hex(BASE+table_offset),table_bytes=tables[0]['bytes'],count_address=hex(count_address),
        offsets_directory=hex(BASE+0x311c5a0),pools_directory=hex(BASE+0x387af58),
        native_acceptance_managed_by_core=True,runtime_count_source='published-font-bank-capacity',
        derivation=('actual selected table byte count, reviewed 36 directory entries, unchanged stock prefixes and in-pool UTF-16 endpoints'
                    if shared_tables else 'actual selected table byte count, all 36 directory strides, unchanged stock prefixes and in-pool UTF-16 endpoints'))
    return info


def _mov64_sequence(code,register):
    if len(code)!=16:raise ValueError('native bootstrap MOV sequence width differs')
    result=0
    for i,word in enumerate(struct.unpack('<4I',code)):
        expected=(0xd2800000 if i==0 else 0xf2800000)|(i<<21)|register
        if word&0xffe0001f!=expected:raise ValueError('native bootstrap MOV sequence differs')
        result|=((word>>5)&0xffff)<<(i*16)
    return result


def native_resource_supplements(stock,upstream,rows,mask):
    # This initializer ran before AppFirstStartComplete. Its argument hook alone
    # cannot replace the cached BSS root. Derive the exact old/new pointer and
    # destination from the original instructions, not a fictitious file mapping.
    if not mask&4:return [],[]
    site=0x403ee56c;setter=0x4032dc34
    before=stock[site-BASE:site-BASE+20];after=upstream[site-BASE:site-BASE+20]
    original=_mov64_sequence(before[:16],0);replacement=_mov64_sequence(after[:16],0)
    word=struct.unpack_from('<I',before,16)[0]
    target=branch_target(site+16,word)
    if word>>26!=0x25 or target!=setter or after[8:]!=before[8:]:
        raise ValueError('native icon-root initializer call differs')
    body=stock[setter-BASE:setter-BASE+24]
    address=_mov64_sequence(body[:16],8)
    if body[16:]!=bytes.fromhex('000100f9c0035fd6'):
        raise ValueError('native resource-root setter store/return differs')
    capability=dict(name='camera.locale.icon-root',address=hex(address),bytes=8,
                    record_kind='pointer',cold_start_only=True)
    if capability not in arena_profile()['resource_roots']:
        raise ValueError('native resource root lacks exact foundation capability')
    initializer=[r for r in rows if int(r['offset'],0)==site-BASE and r['bytes']==8]
    tables=[r for r in rows if int(r['offset'],0)==replacement-BASE]
    if len(initializer)!=1 or len(tables)!=1 or tables[0]['bytes']%24:
        raise ValueError('native icon initializer/table recipe differs')
    entries=tables[0]['bytes']//24-1;stock_entries=entries-4
    if stock_entries<=0 or not BASE<=original<original+stock_entries*24<=BASE+len(stock):
        raise ValueError('native original icon table bounds differ')
    prefix=stock_entries*24;at=replacement-BASE
    if (upstream[at:at+prefix]!=stock[original-BASE:original-BASE+prefix] or
        any(upstream[at+entries*24:at+(entries+1)*24]) or
        any(stock[original-BASE+prefix:original-BASE+prefix+8])):
        raise ValueError('native icon table prefix/end record differs')
    pngs=[r for r in rows if r['purpose'].startswith('log: L2 icon PNGs:')]
    if len(pngs)!=1:raise ValueError('native icon PNG recipe differs')
    png=BASE+int(pngs[0]['offset'],0);png_end=png+pngs[0]['bytes']
    for i in range(stock_entries,entries):
        kind,n,r0,r1,pointer=struct.unpack_from('<4IQ',upstream,at+i*24)
        if kind!=0x100 or r0 or r1 or not n or not png<=pointer<pointer+n<=png_end:
            raise ValueError('native icon entry escapes actual PNG payload')
        if upstream[pointer-BASE:pointer-BASE+8]!=b'\x89PNG\r\n\x1a\n':
            raise ValueError('native icon entry is not PNG data')
    info=dict(**capability,original_root=hex(original),loaded_root=hex(replacement),
        initializer_address=hex(site),original_initializer=before.hex(),loaded_initializer=after.hex(),
        setter_address=hex(setter),original_setter=body.hex(),stock_entries=stock_entries,loaded_entries=entries,
        derivation='stock MOV argument and setter store destination; selected relocated table keeps stock prefix and bounds four PNG entries',
        preimage_scope='runtime cold-bootstrap root, independently observed on the visible workbench; not an original MAIN file window')
    item=dict(patch=Patch(HOOK,POINTER,address,struct.pack('<Q',original),struct.pack('<Q',replacement)),
        source='runtime-resource-root-supplement',file_offset=None,mapping='runtime-resource-root',
        purpose='cold-bootstrap cached native icon table root after late capsule installation')
    return [item],[info]
