#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

// Test instrument only. Never copied into the working Unity project.
[InitializeOnLoad]
public static class C01Comparison
{
    const string Flag="C01ComparisonRun";
    [Serializable] public class Check { public string id,detail; public bool passed; }
    [Serializable] public class Mask { public bool inField,frontVisible,backVisible,stable; public int width,height,x,y; public float frontRed,backRed; public string frontImage,backImage; }
    [Serializable] public class Observation
    {
        public string id,occupant,point,firstCollider,rgbImage,analyticFirstBox,classification;
        public bool expectedVisible,physicsVisible,analyticBlocked,inField,doorOpen,panelBlocks,ready,responded;
        public bool analyticAgrees,renderAgrees;
        public int structuralBoxes;
        public Vector3 cameraPosition,cameraEuler,reference;
        public Mask mask;
    }
    [Serializable] public class Transition
    {
        public string condition,callPath="CQBDoorInteractable.Toggle -> SetOpen(open, instant=false) -> AnimateDoor";
        public bool fromOpen,requestedOpen,finalOpen,obstructed,completed,panelBlocks;
        public Vector3 parkedActorPosition;
    }
    [Serializable] public class Case
    {
        public int seed; public string caseId,algorithm; public float elapsedSeconds;
        public string inputSha256,mapId,status,failure,sessionFolder;
        public bool admitted,prepared,automaticConditionsPassed,positionsStable,identityMatches,sequenceComplete;
        public CQBLayoutChecks.Result sceneChecks;
        public CQBDesktopActivity.Configuration configuration;
        public List<Transition> transitions=new List<Transition>();
        public List<Observation> observations=new List<Observation>();
        public string imageReview="pending",scope="Scripted static probes and local capsule passage; not a walked route, usability or training efficacy.";
    }
    [Serializable] public class Report
    {
        public string utc,revision="c01_comparison_instrument_r1_20261208",failure,graphics=SystemInfo.graphicsDeviceName,graphicsType=SystemInfo.graphicsDeviceType.ToString();
        public bool completed,calibrationPassed;
        public List<Check> controls=new List<Check>();
        public List<Case> cases=new List<Case>();
    }
    static string Output=>Environment.GetEnvironmentVariable("CQB_PILOT_OUTPUT");
    static Report report;
    static bool started;
    static double deadline;
    static C01Comparison(){EditorApplication.update+=Tick;}
    public static void Calibrate()
    {
        Directory.CreateDirectory(Output);
        report=new Report{utc=DateTime.UtcNow.ToString("o")};
        try {CalibrationControls();report.completed=true;report.calibrationPassed=report.controls.All(c=>c.passed);Save("calibration.json");EditorApplication.Exit(report.calibrationPassed?0:1);}
        catch(Exception e){report.failure=e.ToString();Save("calibration.json");EditorApplication.Exit(2);}
    }
    public static void Run()
    {SessionState.SetBool(Flag,true);EditorSceneManager.OpenScene(Environment.GetEnvironmentVariable("CQB_SCENE")??"Assets/Scenes/CQBFlow.unity");EditorApplication.isPlaying=true;}
    static void Tick()
    {
        if(started){if(EditorApplication.timeSinceStartup>deadline){report.failure="Pilot watchdog timeout";Save("unity_report.json");EditorApplication.Exit(3);}return;}
        if(!SessionState.GetBool(Flag,false)||!EditorApplication.isPlaying)return;
        if(deadline==0)deadline=EditorApplication.timeSinceStartup+1700;
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(g!=null&&g.LayoutBrowser!=null&&!g.LayoutBrowser.Busy&&g.LayoutBrowser.Active!=null)
        {started=true;SessionState.SetBool(Flag,false);g.StartCoroutine(Pilot(g));}
        else if(EditorApplication.timeSinceStartup>deadline)EditorApplication.Exit(4);
    }
    static void Save(string name)
    {Directory.CreateDirectory(Output);File.WriteAllText(Path.Combine(Output,name),JsonUtility.ToJson(report,true));}
    static void Control(string id,bool pass,string detail)
    {report.controls.Add(new Check{id=id,passed=pass,detail=detail});}

    // Segment/OBB slab intersection, independently written; does not call Physics.
    static bool SegmentBox(Vector3 origin,Vector3 target,BoxCollider box,out float entry)
    {
        Vector3 a=box.transform.InverseTransformPoint(origin)-box.center;
        Vector3 b=box.transform.InverseTransformPoint(target)-box.center,dir=b-a,half=box.size*.5f;
        float near=0f,far=1f;
        for(int axis=0;axis<3;axis++)
        {
            if(Mathf.Abs(dir[axis])<1e-8f){if(a[axis]<-half[axis]||a[axis]>half[axis]){entry=0;return false;}continue;}
            float x=(-half[axis]-a[axis])/dir[axis],y=(half[axis]-a[axis])/dir[axis];
            if(x>y){float tmp=x;x=y;y=tmp;}
            near=Mathf.Max(near,x);far=Mathf.Min(far,y);
            if(near>far){entry=0;return false;}
        }
        entry=near;return far>1e-5f&&near<1f-1e-5f;
    }
    static bool StructuralBlocked(CQBLevelGenerator g,Vector3 origin,Vector3 target,out string name,out int count)
    {
        var root=GameObject.Find("CQB_Procedural_Level");
        var boxes=root.GetComponentsInChildren<BoxCollider>().Where(b=>b.enabled&&!b.isTrigger&&b.GetComponentInParent<CQBSoldierOccupant>()==null).ToArray();
        count=boxes.Length;float best=2;name="none";
        foreach(var b in boxes){float t;if(SegmentBox(origin,target,b,out t)&&t<best){best=t;name=b.name;}}
        return best<=1f;
    }
    static Texture2D Capture(Camera camera,string path)
    {
        int w=1280,h=720;
        var rt=new RenderTexture(w,h,24){antiAliasing=1};
        var priorTarget=camera.targetTexture;var priorActive=RenderTexture.active;float aspect=camera.aspect;
        var image=new Texture2D(w,h,TextureFormat.RGB24,false);
        try{camera.aspect=(float)w/h;camera.targetTexture=rt;camera.Render();RenderTexture.active=rt;image.ReadPixels(new Rect(0,0,w,h),0,0);image.Apply();File.WriteAllBytes(path,image.EncodeToPNG());}
        finally{camera.targetTexture=priorTarget;camera.aspect=aspect;RenderTexture.active=priorActive;rt.Release();UnityEngine.Object.DestroyImmediate(rt);}
        return image;
    }
    static Mask ReferenceMask(Camera camera,Vector3 reference,Renderer[] hide,string folder,string prefix)
    {
        var result=new Mask{width=1280,height=720};
        float priorAspect=camera.aspect;camera.aspect=1280f/720;
        var viewport=camera.WorldToViewportPoint(reference);
        camera.aspect=priorAspect;
        result.inField=viewport.z>camera.nearClipPlane&&viewport.x>0&&viewport.x<1&&viewport.y>0&&viewport.y<1;
        if(!result.inField)return result;
        result.x=Mathf.Clamp(Mathf.FloorToInt(viewport.x*1280),0,1279);result.y=Mathf.Clamp(Mathf.FloorToInt(viewport.y*720),0,719);
        var renderers=UnityEngine.Object.FindObjectsOfType<Renderer>();
        var mats=renderers.Select(r=>r.sharedMaterials).ToArray();var enabled=renderers.Select(r=>r.enabled).ToArray();
        var black=new Material(Shader.Find("Unlit/Color")){color=Color.black};
        var white=new Material(Shader.Find("Unlit/Color")){color=Color.white};
        var quad=GameObject.CreatePrimitive(PrimitiveType.Quad);UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
        quad.name="Instrument_reference_plane_only";quad.transform.rotation=camera.transform.rotation;quad.transform.localScale=Vector3.one*.08f;quad.GetComponent<Renderer>().sharedMaterial=white;
        var clear=camera.clearFlags;var background=camera.backgroundColor;int culling=camera.cullingMask;
        try
        {
            for(int i=0;i<renderers.Length;i++)renderers[i].sharedMaterials=Enumerable.Repeat(black,Math.Max(1,mats[i].Length)).ToArray();
            foreach(var r in hide)r.enabled=false;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;camera.cullingMask=~0;
            Vector3 direction=(reference-camera.transform.position).normalized;
            quad.transform.position=reference-direction*.01f;
            result.frontImage=prefix+"_mask_front.png";
            var a=Capture(camera,Path.Combine(folder,result.frontImage));result.frontRed=a.GetPixel(result.x,result.y).r;UnityEngine.Object.DestroyImmediate(a);
            quad.transform.position=reference+direction*.01f;
            result.backImage=prefix+"_mask_back.png";
            var b=Capture(camera,Path.Combine(folder,result.backImage));result.backRed=b.GetPixel(result.x,result.y).r;UnityEngine.Object.DestroyImmediate(b);
            result.frontVisible=result.frontRed>.8f;result.backVisible=result.backRed>.8f;result.stable=result.frontVisible==result.backVisible;
        }
        finally
        {
            for(int i=0;i<renderers.Length;i++)if(renderers[i]!=null){renderers[i].sharedMaterials=mats[i];renderers[i].enabled=enabled[i];}
            camera.clearFlags=clear;camera.backgroundColor=background;camera.cullingMask=culling;
            UnityEngine.Object.DestroyImmediate(quad);UnityEngine.Object.DestroyImmediate(black);UnityEngine.Object.DestroyImmediate(white);
        }
        return result;
    }
    static void CalibrationControls()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        var boxGo=GameObject.CreatePrimitive(PrimitiveType.Cube);var box=boxGo.GetComponent<BoxCollider>();
        boxGo.transform.position=new Vector3(0,0,3);boxGo.transform.localScale=new Vector3(2,2,1);
        float hit;
        Control("obb_center",SegmentBox(Vector3.zero,new Vector3(0,0,5),box,out hit),"Known intersection.");
        Control("obb_outside",!SegmentBox(new Vector3(2,0,0),new Vector3(2,0,5),box,out hit),"Known clear segment.");
        Control("obb_above",!SegmentBox(new Vector3(0,2,0),new Vector3(0,2,5),box,out hit),"Known vertical miss.");
        Control("obb_parallel",!SegmentBox(new Vector3(2,0,0),new Vector3(2,.5f,0),box,out hit),"Parallel external segment.");
        Control("obb_beyond_segment",!SegmentBox(Vector3.zero,new Vector3(0,0,2),box,out hit),"Obstacle is past the target.");
        boxGo.transform.rotation=Quaternion.Euler(0,45,0);
        Control("obb_rotated",SegmentBox(Vector3.zero,new Vector3(0,0,5),box,out hit),"Rotated box crossing center.");
        boxGo.transform.rotation=Quaternion.identity;
        var camGo=new GameObject("InstrumentCalibrationCamera");var cam=camGo.AddComponent<Camera>();cam.enabled=false;cam.nearClipPlane=.05f;cam.farClipPlane=20;
        cam.transform.position=Vector3.zero;cam.transform.rotation=Quaternion.identity;
        var blocked=ReferenceMask(cam,new Vector3(0,0,5),new Renderer[0],Output,"control_occluded");
        Control("render_occluded",blocked.stable&&!blocked.frontVisible,"Known opaque box blocks reference plane.");
        boxGo.SetActive(false);
        var clear=ReferenceMask(cam,new Vector3(0,0,5),new Renderer[0],Output,"control_visible");
        Control("render_visible",clear.stable&&clear.frontVisible,"Removing blocker reveals reference plane.");
        var outside=ReferenceMask(cam,new Vector3(100,0,5),new Renderer[0],Output,"control_outside");
        Control("render_out_of_field",!outside.inField,"Out of field is not classified as occlusion.");
        UnityEngine.Object.DestroyImmediate(boxGo);UnityEngine.Object.DestroyImmediate(camGo);
    }
    static IEnumerator Pilot(CQBLevelGenerator g)
    {
        report=new Report{utc=DateTime.UtcNow.ToString("o")};
        var browser=g.LayoutBrowser;var activity=g.GetComponent<CQBDesktopActivity>();
        Camera camera=null;
        var inputs=JsonUtility.FromJson<InputList>(File.ReadAllText(Environment.GetEnvironmentVariable("CQB_INPUTS_MANIFEST")));
        foreach(var input in inputs.cases)
        {
            yield return Guard(RunCase(g,input),error=>{
                var row=report.cases.LastOrDefault();if(row!=null){row.status="instrument_exception";row.failure=error.ToString();}
                if(activity.Running)activity.Abort("instrument_exception");Save("unity_report.json");
            });
        }
        report.completed=true;Save("unity_report.json");
        // A case failure is data, not a reason to suppress or replace its input.
        Debug.Log("[C01_PILOT] completed cases="+report.cases.Count);EditorApplication.Exit(0);
    }
    [Serializable] public class Input {public int seed;public string caseId,algorithm,path;public bool technical;}
    [Serializable] public class InputList {public Input[] cases;}
    static IEnumerator Guard(IEnumerator task,Action<Exception> failed)
    {
        var stack=new Stack<IEnumerator>();stack.Push(task);
        while(stack.Count>0)
        {
            bool next=false;object value=null;Exception error=null;
            try{next=stack.Peek().MoveNext();if(next)value=stack.Peek().Current;}catch(Exception e){error=e;}
            if(error!=null){failed(error);yield break;}
            if(!next){stack.Pop();continue;}
            var nested=value as IEnumerator;if(nested!=null){stack.Push(nested);continue;}
            yield return value;
        }
    }
    static IEnumerator RunCase(CQBLevelGenerator g,Input input)
    {
        var browser=g.LayoutBrowser;var activity=g.GetComponent<CQBDesktopActivity>();Camera camera=null;
            var row=new Case{seed=input.seed,caseId=input.caseId,algorithm=input.algorithm,status="started"};float began=Time.realtimeSinceStartup;report.cases.Add(row);Save("unity_report.json");
            string folder=Path.Combine(Output,input.caseId);Directory.CreateDirectory(folder);
            if(!input.technical){row.status="not_technical_or_generation_failed";yield break;}
            string file=Path.Combine(Path.GetDirectoryName(Environment.GetEnvironmentVariable("CQB_INPUTS_MANIFEST")),input.path);
            byte[] bytes=File.ReadAllBytes(file);row.inputSha256=CQBLayoutBrowser.Hash(bytes);
            browser.SetEvaluationLock(false);
            yield return browser.Load(bytes,"c01_prospective_pilot_20261207",false);yield return null;
            row.admitted=browser.Active!=null&&browser.Active.hash==row.inputSha256&&browser.Active.sessionVerified;
            if(!row.admitted){row.status="rejected_admission";row.failure=browser.Status;Save("unity_report.json");yield break;}
            camera=g.DesktopPlayer.GetComponentInChildren<Camera>();
            g.DesktopProbeActive=true;row.mapId=browser.Active.mapId;
            row.sceneChecks=CQBLayoutChecks.Scene(g,row.inputSha256);
            if(!row.sceneChecks.passed){row.status="rejected_scene_recheck";row.failure=row.sceneChecks.failure;Save("unity_report.json");yield break;}
            yield return activity.Prepare();row.prepared=activity.PreparedForActiveInput;
            if(!row.prepared){row.status="not_preparable";row.failure=activity.Status;Save("unity_report.json");yield break;}
            row.configuration=JsonUtility.FromJson<CQBDesktopActivity.Configuration>(JsonUtility.ToJson(activity.Config));
            var cfg=row.configuration;var actors=CQBNavigationMap.OccupantsForMap(g.CurrentLevelData,row.inputSha256,false);
            row.identityMatches=actors.Length==2&&actors.All(a=>a.mapId==cfg.mapId&&a.inputSha256==cfg.inputSha256);
            if(!activity.Begin("automated_environment_pilot_20261207")){row.status="begin_failed";row.failure=activity.Status;Save("unity_report.json");yield break;}
            g.DesktopProbeActive=true;
            foreach(var c in cfg.conditions)
            {
                if(activity.TargetDoor.IsOpen!=c.doorOpen)
                {
                    var transition=new Transition{condition=c.id,fromOpen=activity.TargetDoor.IsOpen,requestedOpen=c.doorOpen};row.transitions.Add(transition);
                    // Remove the observation capsule from the sweep for a component-level test.
                    // This teleport is recorded and is never represented as a walked route or keyboard input.
                    var park=new Vector3(1000,.18f,1000);transition.parkedActorPosition=park;activity.Pose(park,park+Vector3.forward);
                    activity.TargetDoor.Toggle();float until=Time.realtimeSinceStartup+3;
                    while(activity.TargetDoor.IsAnimating&&Time.realtimeSinceStartup<until)yield return null;
                    transition.finalOpen=activity.TargetDoor.IsOpen;transition.obstructed=activity.TargetDoor.IsObstructed;
                    transition.completed=!activity.TargetDoor.IsAnimating&&transition.finalOpen==c.doorOpen&&!transition.obstructed;
                    transition.panelBlocks=activity.TargetDoor.PanelColliderBlocks;
                }
                var actor=actors.First(a=>a.occupantId==c.occupant);
                activity.Pose(c.playerPosition,actor.ReferencePoint);Physics.SyncTransforms();yield return null;
                string first;bool visible=activity.Visible(actor,out first);var view=camera.WorldToViewportPoint(actor.ReferencePoint);
                string analyticFirst;int boxes;bool blocked=StructuralBlocked(g,camera.transform.position,actor.ReferencePoint,out analyticFirst,out boxes);
                var o=new Observation{id=c.id,occupant=c.occupant,point=c.point,expectedVisible=c.expectedVisible,physicsVisible=visible,analyticBlocked=blocked,
                    firstCollider=first,analyticFirstBox=analyticFirst,structuralBoxes=boxes,inField=view.z>0&&view.x>=0&&view.x<=1&&view.y>=0&&view.y<=1,
                    cameraPosition=camera.transform.position,cameraEuler=camera.transform.eulerAngles,reference=actor.ReferencePoint,
                    doorOpen=activity.TargetDoor.IsOpen,panelBlocks=activity.TargetDoor.PanelColliderBlocks,ready=activity.GetStepGuide().Ready,rgbImage=c.id+"_rgb.png"};
                var rgb=Capture(camera,Path.Combine(folder,o.rgbImage));UnityEngine.Object.DestroyImmediate(rgb);
                o.mask=ReferenceMask(camera,actor.ReferencePoint,actor.GetComponentsInChildren<Renderer>(),folder,c.id);
                o.analyticAgrees=visible==!blocked&&visible==c.expectedVisible;
                o.renderAgrees=o.mask.inField&&o.mask.stable&&o.mask.frontVisible==visible&&o.mask.frontVisible==c.expectedVisible;
                o.classification=!o.inField?"not_evaluable_out_of_field":o.physicsVisible?"reference_visible":"reference_occluded";
                // Record the measured ray result, never substitute the desired answer.
                o.responded=activity.Respond(visible);row.observations.Add(o);Save("unity_report.json");
            }
            row.positionsStable=actors.All(a=>Vector3.Distance(a.transform.position,a.occupantId=="A"?cfg.occupantA:cfg.occupantB)<.01f);
            row.sequenceComplete=activity.Current.sequenceComplete;
            row.automaticConditionsPassed=row.identityMatches&&row.positionsStable&&row.sceneChecks.passed&&row.observations.Count==4&&row.sequenceComplete
                &&row.observations.All(o=>o.inField&&o.ready&&o.responded&&o.analyticAgrees&&o.renderAgrees&&o.panelBlocks)
                &&row.transitions.All(t=>t.completed&&t.panelBlocks);
            row.status=row.automaticConditionsPassed?"automatic_checks_passed_image_review_pending":"automatic_discrepancy";
            if(activity.Running)activity.Abort("pilot_checks_finished_with_incomplete_sequence");
            row.sessionFolder=activity.Folder;
            string sessionCopy=Path.Combine(folder,"session");Directory.CreateDirectory(sessionCopy);
            foreach(var f in Directory.GetFiles(activity.Folder))File.Copy(f,Path.Combine(sessionCopy,Path.GetFileName(f)),true);
            activity.ResetCase("pilot_case_end");row.elapsedSeconds=Time.realtimeSinceStartup-began;Save("unity_report.json");
    }

}
#endif
