"""Build six v4 WLMs: the shared bundle plus five feature modules.
The three shared components ride shared.wlm; each feature carries its own
implementation and its declared embeds. Copying shared.wlm plus any nonempty
subset of the feature WLMs suffices, so installs stay independently selectable.
"""
import argparse,json,sys
from pathlib import Path
from wlm_bundle import encode_bundle,decode_bundle
from wlm_native import compose_components
from z8_wlm_registry import COMPONENTS,SHARED_BUNDLE
from z8_native_capsule import sha
ROOT=Path(__file__).resolve().parents[1]
def build(components,frontends,output):
 c=Path(components).resolve(strict=True);f=Path(frontends).resolve(strict=True);out=Path(output).resolve()
 if out.exists()or not out.is_relative_to(ROOT/'build'):raise ValueError('new owned build directory required')
 doc=json.loads((c/'manifest.json').read_text());front=json.loads((f/'artifact-catalog.json').read_text());target=bytes.fromhex(doc['target_main_sha256']);required=int(doc['requires_id'],0)
 # The summary must describe the packaged components, never the live registry:
 # a components manifest without the embedded shared_sites section is stale.
 sites=doc.get('shared_sites')
 if not isinstance(sites,dict):raise ValueError('manifest.json lacks the shared_sites record')
 for key in('mov_sites','routes','refinements'):
  if key not in sites:raise ValueError('manifest.json lacks shared_sites.'+key)
 data={}
 for row in doc['components']:
  raw=(c/row['file']).read_bytes()
  if len(raw)!=row['bytes']or sha(raw)!=row['sha256']:raise ValueError('component hash differs: '+row['id'])
  data[row['id']]=raw
 names=list(COMPONENTS);frontrows={r['id']:r for r in front['frontends']};out.mkdir(parents=True);card=out/'FENESTRA';card.mkdir();rows=[]
 for name in('shared',*names):
  row=frontrows[name];frontend=(f/'frontends'/name/row['file']).read_bytes()
  if sha(frontend)!=row['sha256']or len(frontend)!=row['bytes']:raise ValueError('frontend changed: '+name)
  # The shared bundle carries the registry's three shared components; every
  # feature carries itself plus the embeds its manifest row declares.
  ids=list(SHARED_BUNDLE)if name=='shared'else[name,*doc['plugin_dependencies'][name]];blob=encode_bundle(frontend,name,[data[n]for n in ids],target);decoded=decode_bundle(blob,module_id=name,target=target)
  if decoded['frontend']!=frontend:raise ValueError('frontend changed during packaging')
  (card/(name+'.wlm')).write_bytes(blob);rows.append(dict(id=name,file=name+'.wlm',bytes=len(blob),sha256=sha(blob),frontend_sha256=sha(frontend),frontend_bytes=len(frontend),components=[dict(id=n,sha256=sha(data[n]),bytes=len(data[n]))for n in ids]))
 # Recompose from decoded installed WLM bytes, not the producer directory:
 # every install set reads shared.wlm plus the chosen feature files.
 selections=[]
 for mask in range(1,32):
  chosen=[n for i,n in enumerate(names)if mask&(1<<i)];native=[row['data']for name in('shared',*chosen)for row in decode_bundle((card/(name+'.wlm')).read_bytes(),module_id=name,target=target)['components']];private,meta=compose_components(native,target=target,requires_id=required)
  expected=next(r for r in doc['selections']if r['mask']==mask)
  if sha(private)!=expected['sha256']:raise ValueError('installed WLM composition differs: '+str(mask))
  selections.append(dict(mask=mask,plugin_ids=['shared',*chosen],private_plan_sha256=sha(private),private_plan_bytes=len(private),entry_addresses=meta['entries']))
 # independent_installation means the shared bundle plus any nonempty feature
 # subset: shared.wlm rides every install set, feature files stay optional.
 report=dict(schema='fenestra.z8-wlm-plugins/v1',passed=True,target_main_sha256=target.hex(),requires_id=hex(required),components_manifest_sha256=sha((c/'manifest.json').read_bytes()),frontend_catalog_sha256=sha((f/'artifact-catalog.json').read_bytes()),plugins=rows,selections=selections,external_boot_files=False,independent_installation=True,cold_restart_required=True,physical_qualified=False,shared_sites={key:sites[key]for key in('mov_sites','routes','refinements')})
 (out/'plugins.json').write_text(json.dumps(report,indent=2)+'\n');return report
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--components',required=True);p.add_argument('--frontends',required=True);p.add_argument('--output',required=True);a=p.parse_args();r=build(a.components,a.frontends,a.output);print(json.dumps(dict(passed=r['passed'],plugins=[dict(id=x['id'],bytes=x['bytes'])for x in r['plugins']]),indent=2))
if __name__=='__main__':main()
