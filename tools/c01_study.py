"""Repeatable, bounded C01 comparison. Historical runs are never overwritten."""
from pathlib import Path
import argparse, csv, datetime, hashlib, importlib.metadata, json, math, platform
import shutil, statistics, subprocess, sys, time, traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ALGORITHMS = ['bsp_baseline', 'partition_pack', 'shape_grammar']

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')

def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def geometry_fingerprint(plan):
    # Ignore export IDs, list order, timings and incidental door-reference order.
    obj = {k:sorted([[r.get(x) for x in keys] for r in plan.get(k, [])], key=repr)
           for k,keys in [('rooms',['x','y','w','h']),('corridors',['x','y','w','h']),
                          ('doors',['x','y','axis','width','height'])]}
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def freeze(args):
    out=args.output.resolve()
    if out.exists(): raise SystemExit('Use a new output directory; previous attempts are immutable.')
    if args.seeds<=0:raise SystemExit('--seeds must be positive.')
    from utils.layout_spec import LayoutSpec
    spec=LayoutSpec.from_config();spec.geometric.map_size=20
    files=[ROOT/'config.py',Path(__file__),ROOT/'tools/benchmark_algorithms.py',ROOT/'requirements-lock.txt']
    files += [p for d in ['generators','utils','api'] for p in sorted((ROOT/d).glob('*.py'))]
    if (ROOT/'unity/CQBFlow/Assets').exists():
        files += [p for d in ['Assets','Packages','ProjectSettings'] for p in sorted((ROOT/'unity/CQBFlow'/d).rglob('*')) if p.is_file()]
    frozen=dict(date=utc(),revision='C01_comparison_20m_r1',status='frozen_before_generation',algorithms=ALGORITHMS,
        seeds=list(range(args.seed_start,args.seed_start+args.seeds)),map_size_m=20,attempts_per_request=1,
        sample_rationale='Thirty seeds per method by default: a bounded exploratory engineering comparison, not a powered inferential study or population estimate.',
        transport='Direct benchmark generator dispatch, shared postprocess/export/evaluator; not the Shape-Grammar-only runtime API.',
        spec=spec.to_dict(),files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in files],
        python=sys.version,platform=platform.platform(),packages={n:importlib.metadata.version(n) for n in ['numpy','pandas','matplotlib','networkx','shapely','flask','scipy']},
        primary='All automated mandatory C01 checks passed / all planned requests. Visual review is reported separately; no tactical efficacy claim.',
        policy=['Keep all errors and rejections; no seed replacement.','Same scene constructor and finite C01 search procedure for all methods.',
                'Exhausted placement search is not a proof that no configuration exists.','Duplicate geometries counted and disclosed.',
                'No requirement that Shape Grammar win. No change to the historical selection or hypothesis.',
                'Static reference visibility; no complete route, human performance or VR claim.'],
        rendering=dict(width=1280,height=720,reference_plane_width_m=.08,depth_bracket_m=.01),
        search='Existing CQBDesktopActivity.Prepare: doors sorted by id, distances 0.85/1.15/1.45 m and four 1.6 m control offsets; no extra method-specific retries.',
        evaluation='Door Toggle animations, equal paired poses, Physics ray + independently written segment/OBB test + reference-depth rendering mask; known-result calibration first.')
    save(out/'protocol.json',frozen);print(out/'protocol.json',flush=True)

def generate(args):
    out=args.output.resolve();protocol=load(out/'protocol.json')
    if (out/'inputs.json').exists() or (out/'inputs').exists():raise SystemExit('Generation already attempted here. Use a new frozen run.')
    for f in protocol['files']:
        if sha(ROOT/f['path'])!=f['sha256']:raise SystemExit('Frozen source changed: '+f['path'])
    from tools.benchmark_algorithms import _run_generation
    from utils.evaluation_contract import evaluate_contract, sanitize_json_nonfinite
    from utils.exporter import compute_bounds
    (out/'inputs').mkdir();rows=[]
    # Interleave methods to reduce a fixed method order in time measurements.
    for seed in protocol['seeds']:
        for algorithm in protocol['algorithms']:
            case_id=algorithm+'_'+str(seed);folder=out/'inputs'/case_id;folder.mkdir()
            row=dict(caseId=case_id,algorithm=algorithm,seed=seed,path='inputs/'+case_id+'/response.json',technical=False,
                     generated=False,generation_ms=None,failure=None)
            save(folder/'request.json',dict(algorithm=algorithm,seed=seed,map_size=20,attempt=1,transport=protocol['transport']))
            try:
                import numpy as np
                np.random.seed(seed)
                rooms,corridors,doors,elapsed,stats,spec=_run_generation(seed,{'MAP_SIZE':20.0},algorithm)
                ev=evaluate_contract(rooms,corridors,doors,spec,generator_stats=stats,generated=True)
                plan=dict(ok=bool(ev['accepted']),accepted=bool(ev['accepted']),generated=True,request_completed=True,
                    schema_version='1.3',evaluation_contract_version='3.0',timestamp_utc=utc(),
                    meta=dict(map_id='c01comparison_'+case_id,algorithm=algorithm,requested_algorithm=algorithm,
                              title='C01 bounded comparison',bounds=compute_bounds(rooms+corridors)),
                    params=dict(MAP_SIZE=20,MIN_ROOM_SIZE=spec.geometric.min_room_size,MAX_ROOM_SIZE=spec.geometric.max_room_size,
                                CORRIDOR_WIDTH_TRUNK=spec.functional.corridor_width_trunk,CORRIDOR_WIDTH_BRANCH=spec.functional.corridor_width_branch,
                                DOOR_WIDTH=spec.geometric.door_width,strict=False,min_score=0,max_retries=1),
                    stats=dict(seed=seed,base_seed=seed,attempts=1,generated=True,accepted=bool(ev['accepted']),
                               valid_technical=bool(ev['valid_technical']),room_count=len(rooms),corridor_count=len(corridors),door_count=len(doors),generator_stats=stats),
                    evaluation=ev,metrics=ev['metrics'],radar_axes=ev['radar_axes'],rooms=rooms,corridors=corridors,doors=doors,
                    funnel_events=[],funnel_summary={},push_points=[])
                plan=sanitize_json_nonfinite(plan)
                save(folder/'response.json',plan)
                row.update(generated=True,technical=bool(ev['valid_technical']),generation_ms=elapsed,
                           geometry_sha256=geometry_fingerprint(plan),input_sha256=sha(folder/'response.json'),
                           repair=ev['metrics'].get('m_repair_burden'),spatial_profile=ev.get('meets_layout_profile'),
                           exploratory_profile=ev.get('meets_exploratory_quality_profile'))
            except Exception:
                row['failure']=traceback.format_exc();save(folder/'failure.json',row)
            rows.append(row);save(out/'inputs_progress.json',dict(cases=rows,completed=False))
            print(json.dumps({k:row[k] for k in ['caseId','technical','failure']},ensure_ascii=True),flush=True)
    save(out/'inputs.json',dict(cases=rows,completed=True,protocol_sha256=sha(out/'protocol.json')))

def unity(args):
    out=args.output.resolve();project=args.project.resolve();exe=args.unity.resolve()
    if not exe.is_file():raise SystemExit('Supply --unity with the Unity 2022.3.62f3 executable.')
    if not (project/'ProjectSettings/ProjectVersion.txt').is_file():raise SystemExit('Supply a complete isolated Unity project.')
    folder=out/({'calibrate':'calibration','evaluate':'unity'}.get(args.mode,args.mode))
    if folder.exists():raise SystemExit('This phase already has outputs. Preserve it and use a new run for another attempt.')
    if args.mode=='evaluate':
        cal=load(out/'calibration/calibration.json')
        if not cal['completed'] or not cal['calibrationPassed']:raise SystemExit('Calibration must pass first.')
    folder.mkdir(parents=True)
    env=dict(__import__('os').environ,CQB_PILOT_OUTPUT=str(folder),CQB_INPUTS_MANIFEST=str(out/'inputs.json'),CQB_SCENE=args.scene)
    env['CQB_PLAYER_INPUTS']=str(ROOT/'examples/C01_pilot_20261207')
    method={'calibrate':'C01Comparison.Calibrate','evaluate':'C01Comparison.Run',
            'prepare':'CQBReleaseTools.Prepare','build':'CQBReleaseTools.BuildDesktop',
            'practice':'PortablePracticeReview.Run'}[args.mode]
    cmd=[str(exe),'-batchmode','-force-d3d11','-projectPath',str(project),'-executeMethod',method,'-logFile',str(folder/'Unity.log')]
    if args.mode in ['prepare','build']:cmd.append('-quit')
    # This process is owned by this launcher; never attach to or stop an existing Editor.
    process=subprocess.Popen(cmd,env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    record=dict(utc=utc(),pid=process.pid,args=cmd,project=str(project));save(folder/'process.json',record)
    start=time.monotonic();last=0
    while process.poll() is None:
        elapsed=int(time.monotonic()-start)
        if elapsed-last>=25:print('Unity running: '+str(elapsed)+' s',flush=True);last=elapsed
        if elapsed>args.timeout:
            process.terminate();process.wait(timeout=30);record['timeout']=True;break
        time.sleep(1)
    record.update(exit_code=process.returncode,elapsed_seconds=round(time.monotonic()-start,2));save(folder/'process.json',record)
    print(json.dumps(record),flush=True)
    if process.returncode or record.get('timeout'):raise SystemExit(1)

def summarize(args):
    out=args.output.resolve();inputs=load(out/'inputs.json')['cases'];report=load(out/'unity/unity_report.json')
    if not report['completed']:raise SystemExit('Incomplete instrument report; preserve and investigate.')
    measured={x['caseId']:x for x in report['cases']};summaries=[];combined=[]
    if set(measured)!={x['caseId'] for x in inputs}:raise SystemExit('Missing/extra cases in instrument output.')
    for row in inputs:
        case=measured[row['caseId']]
        combined.append(dict(row,admitted=case['admitted'],prepared=case['prepared'],
                             automatic_pass=case['automaticConditionsPassed'],status=case['status'],Unity_failure=case.get('failure'),
                             scene_seconds=case.get('elapsedSeconds'),observations=len(case['observations'])))
    for algorithm in load(out/'protocol.json').get('algorithms',ALGORITHMS):
        rows=[x for x in combined if x['algorithm']==algorithm];finite=lambda key:[x[key] for x in rows if isinstance(x.get(key),(int,float)) and math.isfinite(x[key])]
        summaries.append(dict(algorithm=algorithm,requests=len(rows),generated=sum(x['generated'] for x in rows),technical=sum(x['technical'] for x in rows),
            admitted=sum(x['admitted'] for x in rows),prepared=sum(x['prepared'] for x in rows),automated_C01_pass=sum(x['automatic_pass'] for x in rows),
            unique_geometries=len({x['geometry_sha256'] for x in rows if x.get('geometry_sha256')}),
            mean_generation_ms=statistics.mean(finite('generation_ms')) if finite('generation_ms') else None,
            mean_repair=statistics.mean(finite('repair')) if finite('repair') else None,
            statuses={s:sum(x['status']==s for x in rows) for s in sorted({x['status'] for x in rows})}))
    save(out/'summary.json',dict(completed=True,protocol_sha256=sha(out/'protocol.json'),summary=summaries,cases=combined,
                               scope='Automated bounded C01 checks with shared finite placement procedure. Visual review and tactical efficacy are separate.'))
    with (out/'summary.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=[k for k in summaries[0] if k!='statuses']);writer.writeheader()
        writer.writerows({k:v for k,v in x.items() if k!='statuses'} for x in summaries)
    print(json.dumps(summaries,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for name in ['freeze','generate','summarize']:
        a=sub.add_parser(name);a.add_argument('--output',type=Path,required=True)
        if name=='freeze':a.add_argument('--seeds',type=int,default=30);a.add_argument('--seed-start',type=int,default=2000)
    a=sub.add_parser('unity');a.add_argument('mode',choices=['prepare','calibrate','evaluate','build','practice']);a.add_argument('--output',type=Path,required=True)
    a.add_argument('--project',type=Path,default=ROOT/'unity/CQBFlow');a.add_argument('--unity',type=Path,required=True)
    a.add_argument('--scene',default='Assets/Scenes/CQBFlow.unity');a.add_argument('--timeout',type=int,default=1800)
    a=sub.add_parser('run',help='New comparison or replay into a new output, never overwrite.')
    a.add_argument('--output',type=Path,required=True);a.add_argument('--seeds',type=int,default=30);a.add_argument('--seed-start',type=int,default=2000)
    a.add_argument('--unity',type=Path,required=True);a.add_argument('--project',type=Path,default=ROOT/'unity/CQBFlow')
    a.add_argument('--scene',default='Assets/Scenes/CQBFlow.unity');a.add_argument('--timeout',type=int,default=1800)
    a.add_argument('--replay',type=Path,help='Input manifest to copy exactly; skip generation.')
    args=p.parse_args()
    if args.command=='run':
        freeze(args)
        if args.replay:
            manifest=args.replay.resolve();rows=[]
            for original in load(manifest)['cases']:
                row=dict(original);src=manifest.parent/row['path'];folder=args.output.resolve()/'inputs'/row['caseId'];folder.mkdir(parents=True)
                shutil.copy2(src,folder/'response.json');plan=load(src)
                row.update(path='inputs/'+row['caseId']+'/response.json',generated=plan.get('generated',False),
                           input_sha256=sha(src),geometry_sha256=geometry_fingerprint(plan),generation_ms=None,
                           repair=plan.get('metrics',{}).get('m_repair_burden'))
                rows.append(row)
            save(args.output.resolve()/'inputs.json',dict(completed=True,cases=rows,mode='exact_input_replay',source_sha256=sha(manifest)))
            protocol=load(args.output.resolve()/'protocol.json');protocol.update(mode='exact_input_replay',generation_skipped=True,
                seeds=[r['seed'] for r in rows],algorithms=sorted({r['algorithm'] for r in rows}),
                scope='New evaluation of exact recorded inputs with this delivery; not original instrument reproduction or fresh generation.',
                sample_rationale='Existing recorded input set; no fresh sample or generation, no population inference.')
            save(args.output.resolve()/'protocol.json',protocol)
        args.mode='calibrate';unity(args)
        if not args.replay:generate(args)
        args.mode='evaluate';unity(args);summarize(args)
    else:{'freeze':freeze,'generate':generate,'summarize':summarize,'unity':unity}[args.command](args)

if __name__=='__main__':main()
