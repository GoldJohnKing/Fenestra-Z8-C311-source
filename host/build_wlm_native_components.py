"""Build independently owned fixed-address native components for WLM v4.

Only new outputs are created. Native bytes remain in their owning component;
shared exact variants never contain another feature's backend.
"""
import argparse
from bisect import bisect_right
import contextlib
import hashlib
import json
from pathlib import Path
import struct
from wlm_bundle import decode_bundle
from wlm_record_coalesce import coalesce_patches
from z8_wlm_native_recipes import (BITS,COMPONENTS,compose_recipe_v051,component_windows,sha,BASE,
 apply_v051_locale,compact_v051_locales)
from z8_wlm_registry import BRIDGE_EXPORT_NAMES,CONTROLS_DIRS,DEPENDENCIES,LOCALE_EXPORT_NAME,MOV_CLOSE,MOV_HOOKS,MOVIE_CLOSE_PREFIX,MOVIE_OPEN_PREFIX,MOV_OWNER,RANKS,SELECTORS,SHARED_LOCALE,SHARED_QUALITY,SHARED_VIDEO,SLOTS,manifest
from verify_shared_sites import verify_catalog
from z8_native_capsule import (Patch,encode,decode,IMAGE,HOOK,EXEC,WRITE,INSTRUCTION,POINTER,DATA,NONE,
 V051_ARENA_PERMISSIONS,_spans_disjoint,_elf_symbol_bytes,_word_branch,
 derive_native_text,native_resource_supplements)
from z8_native_arena import arena_profile,verify_arena,ARENA_BEGIN,ARENA_END
from z8_native_profile import check_main
from z8_wlm_v051_validation import (
 CORE_CELLS, CORE_ID, FOUNDATION, FOUNDATION_SHA, PEER_ARENA, TEXT_COUNT, coalesce, foundation_gate,
 peer_destinations, read_peers, validate_record, verify_peer_manifest, write_peer_manifest)
from z8_wlm_v051_locale import LocaleAudit, reachable_ids, resolve_texts, text_digest

COMPONENT_VERSION=2


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def verify_elf_metadata(result,m):
 component=result['component'];bit=BITS.get(component,0)
 if m.get('suite')!='v051':raise ValueError('component control recipe suite differs')
 if m.get('component_id')!=component or m.get('features5')!=bit or m.get('features')!=bit:raise ValueError('component metadata selection differs')
 if m.get('fixed_base')!=SLOTS[component] or m.get('limit')!=SLOTS[component]+65536:raise ValueError('component slot differs')
 if m.get('stage_rank')!=RANKS[component] or m.get('entry')!=result['entry']:raise ValueError('component entry/rank differs')
 if m.get('elf_sha256')!=result['sha256']:raise ValueError('component ELF full SHA differs')
 if m.get('symbols')!=result['symbols']:raise ValueError('component symbols differ from actual ELF')
 segments=m.get('segments',[])
 if len(segments)!=len(result['segments']):raise ValueError('component segment count differs')
 for expected,actual in zip(segments,result['segments']):
  for key in ('va','flags','file_offset','file_bytes','memory_bytes'):
   if expected.get(key)!=actual[key]:raise ValueError('component segment '+key+' differs')
  if expected.get('sha')!=sha(actual['data'][:actual['file_bytes']]) or expected.get('memory_sha256')!=sha(actual['data']):raise ValueError('component segment digest differs')
 expected_deps=[] if component not in DEPENDENCIES else [dict(name=DEPENDENCIES[component]['symbol'],version=1,address=DEPENDENCIES[component]['address'])]
 if m.get('dependencies')!=expected_deps:raise ValueError('component dependency aliases differ')
 if bit:
  expected=[dict(name=MOVIE_OPEN_PREFIX+component,version=1,flags=1,address=result['symbols']['fx_wlm_movie_open']),dict(name=MOVIE_CLOSE_PREFIX+component,version=1,flags=1,address=result['symbols']['fx_wlm_movie_close'])]
  expected += [dict(**d,flags=1)for d in expected_deps]
  dep_raw=_elf_symbol_bytes(result,'fx_wlm_dependency',80)
  count=struct.unpack('<I',_elf_symbol_bytes(result,'fx_wlm_dependency_count',4))[0]
  if count!=len(expected_deps):raise ValueError('component embedded dependency count differs')
  if expected_deps:
   d=expected_deps[0];raw=d['name'].encode().ljust(64,b'\0')+struct.pack('<IIQ',1,1,d['address'])
   if dep_raw!=raw:raise ValueError('component embedded dependency differs')
  elif any(dep_raw):raise ValueError('disabled dependency is nonzero')
 elif component==MOV_OWNER:
  expected=[dict(name=name,version=1,flags=1,address=result['symbols'][hook['symbol']])
            for name,hook in zip(BRIDGE_EXPORT_NAMES,MOV_HOOKS)]
 else:expected=[dict(name=LOCALE_EXPORT_NAME,version=1,flags=2,address=result['symbols']['fx_wlm_locale'])]
 if m.get('exports')!=expected:raise ValueError('component exact export metadata differs')
 result['exports']=expected


def read_component_elf(blob,component,metadata):
    base=SLOTS[component];mask=BITS.get(component,0)
    # Fixed ET_EXEC AArch64 only: ELF loading is copying, never runtime linking.
    if not 64<=len(blob)<=16*1024*1024 or blob[:16]!=b'\x7fELF\x02\x01\x01'+bytes(9):
        raise ValueError('fixed little-endian ELF64 controls image required')
    typ,machine,version,entry,phoff,shoff,flags,ehsize,phsize,phnum,shsize,shnum,shstr=struct.unpack_from('<HHIQQQIHHHHHH',blob,16)
    if (typ,machine,version,flags,ehsize,phsize,shsize)!=(2,183,1,0,64,56,64) or not 1<=phnum<=32 or not 1<=shnum<=4096:
        raise ValueError('controls ELF type, architecture or table layout invalid')
    if phoff+phnum*phsize>len(blob) or shoff+shnum*shsize>len(blob):raise ValueError('controls ELF tables out of bounds')
    segments=[]
    for i in range(phnum):
        kind,fl,at,va,physical,file_bytes,memory_bytes,alignment=struct.unpack_from('<II6Q',blob,phoff+i*phsize)
        if kind in (2,3,7):raise ValueError('dynamic or TLS controls images are unsupported')
        if kind!=1:continue
        if fl not in (4,5,6) or not memory_bytes or file_bytes>memory_bytes or at+file_bytes>len(blob):
            raise ValueError('controls segment bounds or W+X permissions invalid')
        if not base<=va<va+memory_bytes<=base+65536 or physical!=va or alignment not in (0,1,4096,65536):
            raise ValueError('controls segment outside the fixed reserved slot')
        if alignment>1 and (va-at)%alignment:raise ValueError('controls segment alignment invalid')
        data=blob[at:at+file_bytes]+bytes(memory_bytes-file_bytes)
        segments.append(dict(va=va,flags=fl,file_offset=at,file_bytes=file_bytes,memory_bytes=memory_bytes,data=data))
    if not segments or min(s['va'] for s in segments)!=base:
        raise ValueError('controls ELF does not begin at the pinned slot')
    _spans_disjoint([(s['va'],s['va']+s['memory_bytes']) for s in segments],'controls segment')
    # Equal-page incompatible permissions would make sealing ambiguous.
    pages={}
    for s in segments:
        for page in range(s['va']//4096,(s['va']+s['memory_bytes']-1)//4096+1):
            if page in pages and pages[page]!=s['flags']:raise ValueError('controls permissions share a page')
            pages[page]=s['flags']
    sections=[struct.unpack_from('<II4QII2Q',blob,shoff+i*shsize) for i in range(shnum)]
    symbols={};symbol_sizes={}
    for section in sections:
        _,kind,section_flags,va,at,n,link,info,align,entsize=section
        if kind in (4,9) and n:raise ValueError('controls ELF contains relocation records')
        if kind not in (8,) and at+n>len(blob):raise ValueError('controls section out of bounds')
        if kind!=2:continue
        if entsize!=24 or n%24 or link>=len(sections):raise ValueError('controls symbol table invalid')
        string_section=sections[link]
        if string_section[1]!=3:raise ValueError('controls symbols have no string table')
        strings=blob[string_section[4]:string_section[4]+string_section[5]]
        for cursor in range(at,at+n,24):
            name,info,other,index,value,symbol_bytes=struct.unpack_from('<IBBHQQ',blob,cursor)
            if name>=len(strings):raise ValueError('controls symbol name out of bounds')
            end=strings.find(b'\0',name)
            if end<0:raise ValueError('controls symbol name not terminated')
            try:text=strings[name:end].decode('ascii')
            except UnicodeError as error:raise ValueError('controls non-ASCII symbol') from error
            if index==0 and text and info>>4 in (1,2):raise ValueError('controls ELF has undefined imports')
            if text and index!=0 and info>>4 in (1,2):
                if text in symbols and symbols[text]!=value:raise ValueError('duplicate controls symbol')
                symbols[text]=value;symbol_sizes[text]=symbol_bytes
    for name in ('fx_native_pack_entry',):
        if name not in symbols or not any(s['flags']&1 and s['va']<=symbols[name]<s['va']+s['memory_bytes'] for s in segments):
            raise ValueError('required controls entry/hook symbol missing: '+name)
    if entry!=symbols['fx_native_pack_entry'] or entry%4:raise ValueError('controls entry differs from exported pack entry')
    # Optional absolute mask marker emitted by the builder must match selection.
    if symbols.get('fx_native_pack_feature_mask')!=mask:
        raise ValueError('controls feature selection differs')
    result=dict(entry=entry,symbols=symbols,symbol_sizes=symbol_sizes,segments=segments,sha256=sha(blob),component=component)
    verify_elf_metadata(result,metadata)
    return result




def window_patch(w):
 va=BASE+w.offset;address=w.address;n=len(w.new)
 if ARENA_BEGIN<=va and va+n<=ARENA_END:
  if any(w.old):raise ValueError('native IMAGE is not original zero arena')
  areas=[flags for (lo,hi),flags in V051_ARENA_PERMISSIONS.items() if lo<=va<va+n<=hi]
  if len(areas)!=1:raise ValueError(f'no unique RX/RO/RW allocation for {w.purpose} at {va:#x}+{n:#x}')
  return Patch(IMAGE,areas[0],address,w.old,w.new)
 if va<0x41300000:
  if va!=address or va%4 or n%4:raise ValueError('invalid native instruction window')
  flags=INSTRUCTION
 else:flags=POINTER if address%8==0 and n==8 and BASE<=int.from_bytes(w.new,'little')<BASE+81807709 else DATA
 if address<0xa0281cd60 and 0xa0281cd5c<address+n:raise ValueError('native accepted-count mutation is prohibited')
 return Patch(HOOK,flags,address,w.old,w.new)


def _split_branch_ingress(patch):
 if patch.kind!=HOOK or patch.flags!=INSTRUCTION or len(patch.new)==4:
  return [patch]
 result=[];start=0
 for at in range(0,len(patch.new),4):
  word=struct.unpack_from('<I',patch.new,at)[0]
  if word&0x7c000000!=0x14000000:continue
  immediate=word&0x3ffffff
  target=patch.address+at+(immediate if immediate<0x2000000 else immediate-0x4000000)*4
  if not ARENA_BEGIN<=target<ARENA_END:continue
  if start<at:
   result.append(Patch(HOOK,INSTRUCTION,patch.address+start,patch.old[start:at],patch.new[start:at]))
  result.append(Patch(HOOK,INSTRUCTION,patch.address+at,patch.old[at:at+4],patch.new[at:at+4]))
  start=at+4
 if start<len(patch.new):
  result.append(Patch(HOOK,INSTRUCTION,patch.address+start,patch.old[start:],patch.new[start:]))
 return result


def text_layout(stock,recipe):
 rows=[w.metadata()for w in recipe.windows]
 text=derive_native_text(stock,recipe.image,rows,shared_tables=True)
 return dict(languages=text['languages'],text_count=text['loaded_count'],offsets_directory=int(text['offsets_directory'],0),pools_directory=int(text['pools_directory'],0))


def component_capsule(stock,recipe,owner,controls=None,*,foundation,peer_spans=(),
                      coalesce_records=True, peer_wlms=None):
 windows=component_windows(recipe,owner) if owner!=MOV_OWNER else ()
 patches=[window_patch(w) for w in windows]
 patches=[part for patch in patches for part in _split_branch_ingress(patch)]
 if owner=='log_colour':
  resource_rows=[dict(w.metadata(),purpose=('log: '+w.purpose if w.owner=='log_colour' else w.purpose))for w in recipe.windows]
  items,_=native_resource_supplements(stock,recipe.image,resource_rows,4)
  patches.extend(x['patch']for x in items)
 if controls:
  if controls['component']!=owner:raise ValueError('component ELF owner differs')
  for segment in controls['segments']:
   at=segment['va']-BASE;n=segment['memory_bytes'];old=stock[at:at+n]
   if len(old)!=n or any(old):raise ValueError('independent ELF segment is not original blank arena')
   flags=EXEC if segment['flags']&1 else WRITE if segment['flags']&2 else 0
   patches.append(Patch(IMAGE,flags,segment['va'],old,segment['data']))
  if owner==SHARED_LOCALE:
   expected=text_layout(stock,recipe);raw=struct.pack('<4I2Q',1,32,expected['languages'],expected['text_count'],expected['offsets_directory'],expected['pools_directory'])
   if _elf_symbol_bytes(controls,'fx_wlm_locale',32)!=raw:raise ValueError('locale descriptor differs from actual recipe tables')
   va=controls['symbols']['fx_wlm_locale']
   if not any(not s['flags']&2 and s['va']<=va and va+32<=s['va']+s['memory_bytes']for s in controls['segments']):raise ValueError('locale descriptor is not sealed read-only')
  if owner==MOV_OWNER:
   for hook in MOV_HOOKS:
    site=hook['address']
    old=stock[site-BASE:site-BASE+4]
    if old!=struct.pack('<I',hook['preimage']):raise ValueError('MOV stock instruction preimage differs')
    patches.append(Patch(HOOK,INSTRUCTION,site,old,_word_branch(site,controls['symbols'][hook['symbol']])))
 if foundation is None:raise ValueError('v0.5.1 components require the exact cold-retry3 preimage')
 blocked=[*peer_spans,*((a,a+n) for a,n in CORE_CELLS),
          *((w.address,w.address+len(w.new)) for w in recipe.windows if w.owner!=owner)]
 patches=coalesce(patches,stock,foundation,blocked)
 for patch in patches:
  validate_record(patch,stock,foundation,candidate=True)
  if patch.kind==IMAGE and any(patch.address<hi and lo<patch.address+len(patch.new) for lo,hi,_ in PEER_ARENA):
   raise ValueError(f'{owner} IMAGE touches a reserved sibling page at {patch.address:#x}')
 if not patches:raise ValueError('empty native component')
 if coalesce_records:
  # Compact the projected records without extending their byte coverage.
  patches,_=coalesce_patches(patches)
 # Identity is local: no selection mask, unrelated recipe MAIN or other ELFs.
 identity=hashlib.sha256(owner.encode()+b'\0'+b''.join(struct.pack('<IIQI',p.kind,p.flags,p.address,len(p.new))+p.old+p.new for p in patches)).digest()
 dependency=arena_profile()['requires_id'];dependency=int(dependency,0)if isinstance(dependency,str)else dependency
 return encode(patches,int.from_bytes(identity[:8],'little')or 1,dependency,controls['entry']if controls else 0)


def verify_collection(stock,recipe,components,peer_spans=()):
 destinations=[];records=[]
 for owner,blob in components.items():
  decoded=decode(blob)
  for row in decoded['patches']:
   address=row.address;old=row.old;new=row.new
   destinations.append((address,address+len(new)));records.append((address,old,new,owner))
 _spans_disjoint(destinations,'selected component destination')
 for address,old,new,owner in records:
  end=address+len(new)
  for begin,stop in peer_spans:
   if address<stop and begin<end:
    raise ValueError(f'{owner} record at {address:#x}+{len(new):#x} overlaps peer destination {begin:#x}-{stop:#x}')
 records.sort()
 starts=[r[0] for r in records]
 for window in recipe.windows:
  if window.owner=='foundation.reserve-only' or window.address==MOV_CLOSE:continue
  index=bisect_right(starts,window.address)-1
  cursor=0
  while index>=0 and cursor<len(window.new):
   address,old,new,owner=records[index]
   offset=window.address+cursor-address
   size=min(len(new)-offset,len(window.new)-cursor)
   if size<=0 or offset<0 or owner!=window.owner or (
       old[offset:offset+size],new[offset:offset+size])!=(window.old[cursor:cursor+size],window.new[cursor:cursor+size]):
    break
   cursor+=size;index+=1
   if index==len(records):break
  if cursor!=len(window.new):
   raise ValueError(f'{window.owner} does not reconstruct {window.purpose} at {window.address:#x}')
 if 0xa0281cd5c in starts:raise ValueError('forbidden native global count HOOK')
 return dict(records=len(records),write_bytes=sum(len(new)for _,_,new,_ in records),
             owners=sorted(components),recipe_sha256=sha(recipe.image),exact_projection=True)


def _create_catalog(firmware,controls_root,output,*,foundation_path=FOUNDATION,photo=None,
                    coalesce_records=True, peer_wlms=None, update_peer_manifest=False):
 stock=Path(firmware).read_bytes();check_main(stock);verify_arena(stock)
 foundation=foundation_gate(stock,foundation_path)
 target=bytes.fromhex(sha(stock))
 bundles=(read_peers(target) if peer_wlms is None else
          {path:decode_bundle(path.read_bytes(),target=target) for path in peer_wlms})
 # The release build enforces the committed peer manifest: plugin set, whole-file
 # SHA-256 and record spans of every explicitly given peer WLM must match it, so
 # the manifest and the peer set cannot drift apart across a release.
 if peer_wlms is None:
  if update_peer_manifest:raise ValueError('--update-peer-manifest requires --peer-wlms')
 elif update_peer_manifest:write_peer_manifest(bundles)
 else:verify_peer_manifest(bundles)
 peers=peer_destinations(bundles)
 selectors=SELECTORS
 _spans_disjoint(V051_ARENA_PERMISSIONS,'v0.5.1 IMAGE page permissions')
 controls_root=Path(controls_root).resolve();output=Path(output).resolve()
 if output.exists():raise FileExistsError('new native catalog output required')
 workspace=Path(__file__).resolve().parents[1]
 if not output.is_relative_to(workspace/'build'):raise ValueError('catalog output must be a new workspace build directory')
 if output==controls_root or output in controls_root.parents or controls_root in output.parents:raise ValueError('catalog and controls input directories must be disjoint')
 controls={}
 for owner in SLOTS:
  dirname=CONTROLS_DIRS.get(owner,owner)
  directory=controls_root/dirname
  controls[owner]=read_component_elf((directory/'controls.elf').read_bytes(),owner,json.loads((directory/'controls.json').read_text()))
 variants={};verification=[];layouts={};full_recipe=None
 all_features=sum(BITS.values())
 without_prores=all_features^BITS['prores']
 references={mask:compose_recipe_v051(stock,mask,photo) for mask in (without_prores,all_features)}
 locales=compact_v051_locales(stock,references[without_prores],references[all_features])
 audit=LocaleAudit()
 for mask in range(1,32):
  locale_evidence={}
  recipe=references.pop(mask,None) or compose_recipe_v051(stock,mask,photo)
  reference=resolve_texts(recipe.image)
  audit.observe(mask,reference)
  selector=mask&selectors[SHARED_LOCALE]
  recipe=apply_v051_locale(recipe,locales[selector])
  actual=resolve_texts(recipe.image)
  ids=reachable_ids(mask)
  for language,(original,compact) in enumerate(zip(reference,actual)):
   for ident in ids:
    if original[ident]!=compact[ident]:
     raise ValueError(f'compact locale changes mask {mask:#x}, language {language}, ID {ident}')
  locale_evidence=dict(locale_text_sha256=text_digest(reference,mask),locale_selector=selector,
                       locale_reachable_ids=len(ids))
  layout=text_layout(stock,recipe);layouts[mask]=layout
  if layout['text_count']!=TEXT_COUNT:
   raise ValueError(f'v0.5.1 locale mask {mask:#x} has {layout["text_count"]} entries')
  selected_owners=[name for name in COMPONENTS if mask&BITS[name]]+[SHARED_LOCALE,MOV_OWNER]
  selected_owners.extend(name for name in (SHARED_VIDEO,SHARED_QUALITY) if mask&selectors[name])
  collection={}
  for owner in selected_owners:
   selector_mask=selectors.get(owner,0)
   value=mask&selector_mask
   blob=component_capsule(stock,recipe,owner,controls.get(owner),
                          foundation=foundation,peer_spans=peers,coalesce_records=coalesce_records);key=(owner,value)
   if key in variants and variants[key]['capsule']!=blob:raise ValueError('component changes with unrelated installed plugin: '+owner)
   variants[key]=dict(mask=selector_mask,value=value,capsule=blob)
   collection[owner]=blob
  verification.append(dict(mask=mask,**verify_collection(stock,recipe,collection,peer_spans=peers),**locale_evidence))
  if mask==31:full_recipe=recipe.metadata()
 locale_audit=audit.verify()
 if len({canonical(v)for v in layouts.values()})!=1:raise ValueError('locale descriptor unexpectedly needs conditional entry ELF')
 output.mkdir(parents=True)
 component_rows=[]
 for owner in (*COMPONENTS,SHARED_LOCALE,SHARED_VIDEO,SHARED_QUALITY,MOV_OWNER):
  directory=output/owner;directory.mkdir();rows=[]
  for (name,value),variant in sorted(variants.items()):
   if name!=owner:continue
   filename=str(value)+'.fnc';blob=variant['capsule'];(directory/filename).write_bytes(blob)
   rows.append(dict(mask=variant['mask'],value=value,capsule=owner+'/'+filename,bytes=len(blob),sha256=sha(blob)))
  component_rows.append(dict(id=owner,version=COMPONENT_VERSION,selector_bit=BITS.get(owner,0),rank=RANKS[owner],variants=rows))
 result=dict(schema='fenestra.wlm-native-component-catalog/v1',suite='v051',target_main_sha256=sha(stock),arena_profile=arena_profile(),feature_bits=BITS,
  components=component_rows,selection_verification=verification,locale_descriptor=next(iter(layouts.values())),
  controls={k:dict(elf_sha256=v['sha256'],entry=hex(v['entry']),exports=v['exports'])for k,v in controls.items()},
  qualification=dict(pinned_recipe_reconstruction=True,all_31_owner_combinations=True,native_transaction_executed=False,physical_camera=False))
 if full_recipe is not None:
  evidence='all-owners-recipe.json'
  evidence_bytes=(json.dumps(full_recipe,indent=2)+'\n').encode('utf-8')
  (output/evidence).write_bytes(evidence_bytes)
  result.update(foundation_sha256=FOUNDATION_SHA,core_build_identity=CORE_ID,locale_audit=locale_audit,
                full_recipe=dict(file=evidence,sha256=sha(evidence_bytes)))
 # Audit the catalog exactly as written, then embed the derived report:
 # verify_catalog reads the pending file back from disk before shared_sites
 # exists in it.  The final catalog.json is written once, only after the
 # audit passed, so no failure leaves a usable-looking catalog behind.
 pending=output/'catalog.json.pending'
 try:
  pending.write_text(json.dumps(result,indent=2)+'\n')
  audit_report=verify_catalog(output,catalog_file='catalog.json.pending')
  result['shared_sites']=dict(registry=manifest(),audit=audit_report)
  (output/'catalog.json').write_text(json.dumps(result,indent=2)+'\n')
 except BaseException:
  (output/'catalog.json').unlink(missing_ok=True)
  raise
 finally:
  with contextlib.suppress(OSError):
   pending.unlink(missing_ok=True)
 return result


def create_catalog(firmware,controls_root,output,*,foundation=FOUNDATION,photo=None,
                   coalesce_records=True, peer_wlms=None, update_peer_manifest=False):
 from z8_feature_suite_v051 import run_isolated
 return run_isolated('build_wlm_native_components:_create_catalog',firmware,controls_root,
                     output,foundation_path=foundation,photo=photo,
                     coalesce_records=coalesce_records,peer_wlms=peer_wlms,
                     update_peer_manifest=update_peer_manifest)


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--controls',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
 parser.add_argument('--foundation',type=Path,default=FOUNDATION)
 parser.add_argument('--photo',type=Path,help='alternate path to the pinned R10-C1 reference WLM')
 parser.add_argument('--coalesce-records',action=argparse.BooleanOptionalAction,default=True,
                     help='join adjacent capsule records with identical kind, flags and admission policy')
 parser.add_argument('--peer-wlms', type=Path, nargs='*',
                     help='explicit companion WLMs for overlap checks, before the pinned manifest default')
 parser.add_argument('--update-peer-manifest',action='store_true',
                     help='rewrite host/data/peer-destinations-v051.json from the given --peer-wlms instead of verifying it')
 args=parser.parse_args();result=create_catalog(args.stock,args.controls,args.out,
                                               foundation=args.foundation,photo=args.photo,
                                               coalesce_records=args.coalesce_records,peer_wlms=args.peer_wlms,
                                               update_peer_manifest=args.update_peer_manifest)
 print(json.dumps(dict(passed=True,components=len(result['components']),selections=len(result['selection_verification']),catalog=str(args.out/'catalog.json'))))

if __name__=='__main__':main()
