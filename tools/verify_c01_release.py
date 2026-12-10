"""Run release checks with captured exit codes; never rely on shell stderr handling."""
from pathlib import Path
import argparse,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
if out.exists():raise SystemExit('Use a new verification output directory.')
out.mkdir(parents=True)
steps=[]
commands=[('pip_check',[sys.executable,'-m','pip','check']),
          ('unit_tests',[sys.executable,'-m','unittest','discover','-s','tests','-v']),
          ('geometry',[sys.executable,'tools/verify_geometry_revision.py','--output',str(out/'geometry.json')]),
          ('http',[sys.executable,'tools/verify_delivery.py','--port','5038','--output',str(out/'http.json')])]
for name,cmd in commands:
    with (out/(name+'.log')).open('w',encoding='utf-8') as stream:
        result=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    steps.append(dict(name=name,exit_code=result.returncode,log=name+'.log'))
    (out/'result.json').write_text(json.dumps(dict(passed=all(x['exit_code']==0 for x in steps),steps=steps),indent=2)+'\n',encoding='utf-8')
    print(name,result.returncode,flush=True)
    if result.returncode:raise SystemExit(result.returncode)
