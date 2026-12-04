"""Portable HTTP and generation smoke check. It creates new diagnostic outputs."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
import uuid
from urllib.error import URLError

ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=5017)
    parser.add_argument('--output',type=Path,default=ROOT/'output/delivery_smoke.json')
    args=parser.parse_args();out=args.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    report={'scope':'Small new software checks; not historical reproduction, independent full validation or a human activity.', 'checks':[]}
    def check(name,value):
        report['checks'].append({'name':name,'passed':bool(value)})
        if not value:raise AssertionError(name)
    log=out.with_suffix('.api.log')
    with log.open('w',encoding='utf8') as stream:
        process=subprocess.Popen([sys.executable,str(ROOT/'tools/run_api.py'),'--port',str(args.port)],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        try:
            def get(path):
                with urllib.request.urlopen(f'http://127.0.0.1:{args.port}'+path,timeout=60) as response:return response.status,json.load(response)
            last=None
            for _ in range(120):
                try:status,health=get('/health');break
                except URLError as ex:last=ex;time.sleep(.25)
            else:raise RuntimeError('API did not start') from last
            check('health_contract',status==200 and health['evaluation_contract_version']=='3.0')
            status,data=get('/generate?seed=10&algo=shape_grammar&map_size=20&max_retries=1&min_score=0&strict=false')
            check('http_acceptance',status==200 and data['ok'] and data['accepted'])
            check('schema',data['schema_version']=='1.3' and data['evaluation_contract_version']=='3.0')
            check('engine',data['meta']['algorithm']=='shape_grammar')
            generated=out.with_suffix('.layout.json');generated.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            report['generated_sha256']=hashlib.sha256(generated.read_bytes()).hexdigest();report['map_id']=data['meta']['map_id']
            status,catalog=get('/maps');check('catalog',status==200 and bool(catalog))
            batch=out.parent/(out.stem+'_comparison_'+uuid.uuid4().hex[:8])
            subprocess.run([sys.executable,'tools/benchmark_algorithms.py','--algorithms','bsp_baseline','partition_pack','shape_grammar','--num-seeds','1','--seed-start','0','--map-size','20','--output-dir',str(batch)],cwd=ROOT,check=True,stdout=stream,stderr=subprocess.STDOUT)
            files=list(batch.glob('run_*/per_seed_metrics.csv'))
            check('comparison_saved',len(files)==1)
            with files[0].open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
            check('three_actual_algorithms',{r['algorithm'] for r in rows}=={'bsp_baseline','partition_pack','shape_grammar'})
            report['passed']=True
        except Exception as ex:
            report['passed']=False;report['failure']=repr(ex)
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,ensure_ascii=False));return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
