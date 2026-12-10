"""Replay the 15 fixed N01 inputs in a new isolated Unity project."""
from pathlib import Path
import argparse,datetime,hashlib,json,os,shutil,subprocess,time
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--unity',type=Path,required=True,help='Unity 2022.3.62f3 Editor executable')
p.add_argument('--output',type=Path,required=True,help='New directory outside the source delivery')
a=p.parse_args();out=a.output.resolve();assert not out.exists(),'Use a new output directory.'
assert not out.is_relative_to(ROOT),'Keep experiment outputs outside the frozen source delivery.'
assert a.unity.is_file();inputs=ROOT/'examples/N01';manifest=json.loads((inputs/'inputs.json').read_text())
for item in manifest['cases']:
 assert hashlib.sha256((inputs/item['path']).read_bytes()).hexdigest()==item['input_sha256'],item['caseId']
out.mkdir(parents=True);project=out/'unity_project'
shutil.copytree(ROOT/'unity/CQBFlow',project,ignore=shutil.ignore_patterns('Library','Temp','Logs','obj','Builds'))
evidence=out/'evidence';evidence.mkdir()
args=[str(a.unity.resolve()),'-batchmode','-force-d3d11','-projectPath',str(project),'-executeMethod','CQBRobotNavigationReview.Run','-logFile',str(evidence/'Unity.log')]
env=dict(os.environ,CQB_N01_ROOT=str(inputs),CQB_N01_OUTPUT=str(evidence));start=time.monotonic()
proc=subprocess.Popen(args,cwd=project,env=env,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
record=dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),args=args,pid=proc.pid,scope='Replay of preserved N01 inputs, no generation and no new independent geometries.')
(out/'process.json').write_text(json.dumps(record,indent=2)+'\n')
try:code=proc.wait(timeout=900)
except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=20);record['timeout']=True;code=3
record.update(exit_code=code,elapsed_seconds=round(time.monotonic()-start,2));(out/'process.json').write_text(json.dumps(record,indent=2)+'\n')
if code==0:
 report=json.loads((evidence/'review.json').read_text());assert report['completed'] and not report['failure'] and all(c['passed'] for c in report['checks'])
 print('N01 complete: inspect evidence/review.json and each closed/open episode.json; retain failures.')
raise SystemExit(code)
