"""Compare the production native C composer with the host reference for 31 WLM sets.
The inputs are the packed card files, shared.wlm plus the five feature WLMs:
components come from decoding those bundles, so the driver reads exactly the
bytes the cold loader would read from the card.
No target memory writes, firmware entry calls or physical transports are used.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
from wlm_bundle import decode_bundle
from wlm_native import compose_components
from z8_native_profile import STOCK_SHA256
from z8_wlm_registry import COMPONENTS
ROOT=Path(__file__).resolve().parents[1]

def verify(plugins,driver,output):
 card=Path(plugins);target=bytes.fromhex(STOCK_SHA256);names=('shared',*COMPONENTS);out=Path(output)
 bundles={}
 for name in names:
  path=card/(name+'.wlm')
  if not path.is_file():raise ValueError('missing plugin WLM: '+name)
  bundles[name]=decode_bundle(path.read_bytes(),module_id=name,target=target)
 out.mkdir(parents=True,exist_ok=False)
 # Component bytes leave the bundles once, deduplicated by id and cached as
 # .wnc files: the driver then reads exactly the card bytes, whatever bundle
 # repeats them.  requires_id is uniform across the set or refused.
 cache={};required=None
 for name in names:
  for row in bundles[name]['components']:
   cid=row['id'];data=row['data']
   if cid in cache:
    if cache[cid]!=data:raise ValueError('conflicting component bytes: '+cid)
    continue
   cache[cid]=data
   if required is None:required=row['requires_id']
   elif row['requires_id']!=required:raise ValueError('component requires_id differs: '+cid)
 if required is None:raise ValueError('plugin set carries no native components')
 files={cid:out/(cid+'.wnc')for cid in cache}
 for cid,path in files.items():path.write_bytes(cache[cid])
 results=[]
 for mask in range(1,32):
  # Every install set reads shared.wlm plus the chosen feature files.
  chosen=[n for i,n in enumerate(COMPONENTS)if mask&(1<<i)];ids=[row['id']for name in('shared',*chosen)for row in bundles[name]['components']];ordered=list(dict.fromkeys(ids));payloads=[cache[cid]for cid in ordered]
  expected,meta=compose_components(payloads,target=target,requires_id=required);dest=out/(str(mask)+'.fnc')
  command=[str(Path(driver).resolve()),'0',str(dest.resolve()),target.hex(),format(required,'x'),*[str(files[cid].resolve())for cid in ordered]]
  actual=subprocess.run(command,capture_output=True,text=True,timeout=30,check=True);receipt=json.loads(actual.stdout)
  if receipt['result']or receipt['live']or dest.read_bytes()!=expected or receipt['entries']!=meta['entries']or receipt['selection']!=mask:raise ValueError('C/reference composition differs: '+str(mask))
  results.append(dict(mask=mask,passed=True,sha256=meta['sha256'],bytes=len(expected),entries=meta['entries'],peak_composer_scratch_bytes=receipt['peak']))
 provenance=hashlib.sha256(b''.join(bytes.fromhex(bundles[name]['package_sha256'])for name in names)).hexdigest()
 report=dict(schema='fenestra.wlm-native-c-composition/v1',passed=True,plugins_sha256=provenance,cases=results,physical_camera_used=False,scope='production C executed on host; no MMU/native stock function execution')
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plugins',required=True);p.add_argument('--driver',required=True);p.add_argument('--output',required=True);a=p.parse_args();r=verify(a.plugins,a.driver,a.output);print(json.dumps(dict(passed=r['passed'],cases=len(r['cases']),peak=max(x['peak_composer_scratch_bytes']for x in r['cases']))))
if __name__=='__main__':main()
