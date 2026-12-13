using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;

// Scripted technical check. It is never counted as a person's route.
public static class CQBPortableSmoke
{
    [Serializable] public class Check {public string name,detail;public bool passed;}
    [Serializable] public class Report
    {
        public string utc,unityVersion,mapId,inputSha256,failure,sessionFile,liveMapId;
        public string scope="Portable procedural visuals; automated poses and responses. No human route, visual approval, VR test or CQB suitability determination.";
        public bool completed,passed;public List<Check> checks=new List<Check>();
    }
    static void CheckThat(Report r,string name,bool ok,string detail="")
    {r.checks.Add(new Check{name=name,passed=ok,detail=detail});if(!ok)throw new InvalidOperationException(name+": "+detail);}
    static IEnumerator Checks(Report r,string api)
    {
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();CheckThat(r,"generator",g!=null);
        float end=Time.realtimeSinceStartup+75;
        while((g.LayoutBrowser==null||g.LayoutBrowser.Busy||g.LayoutBrowser.Active==null)&&Time.realtimeSinceStartup<end)yield return null;
        var b=g.LayoutBrowser;CheckThat(r,"initial_load",b!=null&&b.Active!=null&&!b.Busy,b!=null?b.Status:"");
        b.SetEvaluationLock(false);
        var fixture=Resources.Load<TextAsset>("CQBDesktopFixtureActual");
        CheckThat(r,"bundled_example",fixture!=null);
        yield return b.Load(fixture.bytes,"portable_bundled_example",false);
        CheckThat(r,"identified_input",b.Active.sessionVerified&&b.Active.hash==g.OfflineFixtureSha256);
        r.mapId=b.Active.mapId;r.inputSha256=b.Active.hash;
        CheckThat(r,"two_occupants",UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().Length==2);
        var activity=g.GetComponent<CQBDesktopActivity>();CheckThat(r,"runtime_activity",activity!=null);
        yield return activity.Prepare();CheckThat(r,"case_prepared",activity.PreparedForActiveInput,activity.Status);
        CheckThat(r,"case_begins",activity.Begin("portable_automated_smoke"),activity.Status);g.DesktopProbeActive=true;
        foreach(var c in activity.Config.conditions)
        {
            activity.TargetDoor.SetOpen(c.doorOpen,true);
            var actor=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().Single(a=>a.occupantId==c.occupant);
            activity.Pose(c.playerPosition,actor.ReferencePoint);Physics.SyncTransforms();yield return null;
            if(Environment.GetCommandLineArgs().Contains("-cqb-capture")&&(c.id=="V1"||c.id=="V2"))Capture(g,c.id);
            string hit;bool visible=activity.Visible(actor,out hit);
            CheckThat(r,"visibility_"+c.id,visible==c.expectedVisible,hit);
            CheckThat(r,"response_"+c.id,activity.Respond(c.expectedVisible),activity.Status);
        }
        CheckThat(r,"four_observations",activity.Current.sequenceComplete&&activity.Current.observations.Count==4);
        CheckThat(r,"review_remains_pending",activity.Current.routeReview=="pending"&&activity.Current.pertinenceReview=="pending");
        r.sessionFile=Path.Combine(activity.Folder,"session.json");CheckThat(r,"session_saved",File.Exists(r.sessionFile));
        activity.ResetCase("portable_smoke_complete");CheckThat(r,"door_resets",!activity.TargetDoor.IsOpen);
        CheckThat(r,"original_session_retained",File.Exists(r.sessionFile));
        if(Environment.GetCommandLineArgs().Contains("-cqb-identification-smoke"))
        {
            b.SetEvaluationLock(false);var practice=g.GetComponent<CQBTargetPractice>();
            CheckThat(r,"D02_component",practice!=null);
            CheckThat(r,"D02_starts",practice.SetPractice(true,"compiled_automated_D02"),practice.Status);
            var actors=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>();var blue=actors.Single(a=>a.occupantId=="A");var orange=actors.Single(a=>a.occupantId=="B");
            CheckThat(r,"D02_badges",practice.IdentificationEnabled&&practice.MarkerCount==2&&practice.MarkerPhysicsFree);
            CheckThat(r,"presentation_audio_resource",Resources.Load<AudioClip>("CQBShotPresentation")!=null);
            var idle=g.GetComponent<CQBOccupantIdlePresentation>();
            CheckThat(r,"presentation_component",idle!=null&&idle.IsFrozen);
            g.DesktopProbeActive=false;idle.Step(.7f);
            CheckThat(r,"articulated_idle_live",idle.LiveVisualCount==2&&idle.MaxJointDeltaDegrees>2);
            g.DesktopProbeActive=true;idle.Step(.7f);
            CheckThat(r,"articulated_idle_freezes",idle.LiveVisualCount==0&&idle.MaxJointDeltaDegrees<.0001f);
            activity.Pose(activity.Config.conditions[0].playerPosition,blue.ReferencePoint);Physics.SyncTransforms();yield return null;
            var id=practice.TryIdentify("azul","compiled_closed_door");
            CheckThat(r,"D02_closed_door",id.result=="no_visible_character",id.result);
            activity.TargetDoor.SetOpen(true,true);activity.Pose(activity.Config.conditions[1].playerPosition,blue.ReferencePoint);Physics.SyncTransforms();yield return null;
            var shot=practice.TryFire("compiled_no_declaration");CheckThat(r,"D02_requires_declaration",!shot.fired&&shot.result=="identification_required",shot.result);
            id=practice.TryIdentify("naranja","compiled_wrong_declaration");shot=practice.TryFire("compiled_wrong_declaration");
            CheckThat(r,"D02_wrong_declaration",!id.correct&&!shot.fired&&blue.gameObject.activeSelf);
            id=practice.TryIdentify("azul","compiled_correct_declaration");CheckThat(r,"D02_blue_identified",id.correct&&id.occupant=="A");
            if(Environment.GetCommandLineArgs().Contains("-cqb-capture"))
            {
                ScreenCapture.CaptureScreenshot(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(ArgReport())),"D02_interface.png"));
                yield return null;yield return null;yield return new WaitForSecondsRealtime(.2f);
            }
            var view=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();var cameraPosition=view.WorldCamera.transform.position;var cameraRotation=view.WorldCamera.transform.rotation;
            shot=practice.TryFire("compiled_matched_interaction");
            CheckThat(r,"D02_blue_interaction",shot.fired&&shot.result=="target_hit"&&!blue.gameObject.activeSelf&&shot.identification!=null,shot.result);
            CheckThat(r,"presentation_audio_used",practice.ShotSoundName.StartsWith("CQBShotPresentation"),practice.ShotSoundName);
            CheckThat(r,"presentation_camera_unchanged",view.WorldCamera.transform.position==cameraPosition&&Quaternion.Angle(view.WorldCamera.transform.rotation,cameraRotation)<.0001f);
            practice.RestoreTargets("compiled_reset");activity.Pose(activity.Config.conditions[2].playerPosition,orange.ReferencePoint);Physics.SyncTransforms();yield return null;
            id=practice.TryIdentify("naranja","compiled_control");shot=practice.TryFire("compiled_control");
            CheckThat(r,"D02_control_preserved",id.correct&&!shot.fired&&shot.result=="control_preserved"&&orange.gameObject.activeSelf,shot.result);
            practice.EndPractice("compiled_D02_complete");
            CheckThat(r,"D02_restores",blue.gameObject.activeSelf&&orange.gameObject.activeSelf&&practice.MarkerCount==0);
            CheckThat(r,"D02_log",File.Exists(practice.RecordPath)&&File.ReadAllText(practice.RecordPath).Contains("identification"));
        }
        if(!string.IsNullOrEmpty(api))
        {
            using(var health=UnityWebRequest.Get(api.TrimEnd('/')+"/health"))
            {yield return health.SendWebRequest();CheckThat(r,"http_health",health.result==UnityWebRequest.Result.Success,health.error);}
            using(var req=UnityWebRequest.Get(api.TrimEnd('/')+"/generate?seed=10&algo=shape_grammar&map_size=20&max_retries=1&min_score=0&strict=false"))
            {
                yield return req.SendWebRequest();CheckThat(r,"http_generate",req.result==UnityWebRequest.Result.Success,req.error);
                var data=JsonUtility.FromJson<CQBLevelData>(req.downloadHandler.text);CheckThat(r,"api_accepts",data.ok&&data.accepted);
                b.SetEvaluationLock(false);yield return b.Load(req.downloadHandler.data,"portable_API_smoke",false);
                CheckThat(r,"api_JSON_loaded",!b.Busy&&b.Active!=null&&b.Active.mapId==data.meta.map_id&&b.Active.sessionVerified,b.Status);
                CheckThat(r,"live_occupants",UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().Length==2);
                r.liveMapId=data.meta.map_id;
            }
            if(g.apiUrl.StartsWith(api.TrimEnd('/')))
            {
                foreach(var method in CQBLayoutBrowser.Methods)
                {
                    b.SelectMethod(method);CheckThat(r,"selector_"+method,b.RequestedAlgorithm==method,b.Status);
                    b.GenerateNext();float limit=Time.realtimeSinceStartup+120;
                    while(b.Busy&&Time.realtimeSinceStartup<limit)yield return null;
                    CheckThat(r,"selector_generates_"+method,!b.Busy&&b.Active!=null&&b.Active.algorithm==method&&b.Active.sessionVerified,b.Status);
                    var ui=g.GetComponent<CQBDesktopInterface>();
                    if(Environment.GetCommandLineArgs().Contains("-cqb-capture")&&ui!=null)
                    {
                        if(ui.OpenPanel!=CQBDesktopInterface.Panel.Plans)ui.Toggle(CQBDesktopInterface.Panel.Plans);
                        yield return null;yield return new WaitForEndOfFrame();
                        ScreenCapture.CaptureScreenshot(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(ArgReport())),"selector_"+method+".png"));
                        yield return null;yield return null;yield return new WaitForSecondsRealtime(.2f);
                        ui.ClosePanels();
                    }
                }
                b.SelectMethod(CQBLayoutBrowser.Methods[0]);
            }
        }
    }
    static string ArgReport()
    {var args=Environment.GetCommandLineArgs();int index=Array.IndexOf(args,"-cqb-report");return index>=0&&index+1<args.Length?args[index+1]:Path.Combine(Application.persistentDataPath,"smoke.json");}
    static void Capture(CQBLevelGenerator g,string name)
    {
        string[] args=Environment.GetCommandLineArgs();int index=Array.IndexOf(args,"-cqb-report");
        if(index<0||index+1>=args.Length)return;
        var camera=g.DesktopPlayer.GetComponentInChildren<Camera>();var rt=new RenderTexture(960,720,24);
        var prior=RenderTexture.active;var previous=camera.targetTexture;Texture2D image=null;
        try
        {
            camera.targetTexture=rt;camera.Render();RenderTexture.active=rt;
            image=new Texture2D(960,720,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,960,720),0,0);image.Apply();
            File.WriteAllBytes(Path.Combine(Path.GetDirectoryName(args[index+1]),name+"_portable.png"),image.EncodeToPNG());
        }
        finally{camera.targetTexture=previous;RenderTexture.active=prior;rt.Release();UnityEngine.Object.Destroy(rt);if(image!=null)UnityEngine.Object.Destroy(image);}
    }
    public static IEnumerator Run(string path,string api,Action<bool> done)
    {
        var r=new Report{utc=DateTime.UtcNow.ToString("o"),unityVersion=Application.unityVersion};
        var stack=new Stack<IEnumerator>();stack.Push(Checks(r,api));
        while(stack.Count>0)
        {
            object current=null;bool more=false;
            try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception ex){r.failure=ex.ToString();break;}
            if(!more){stack.Pop();continue;}
            if(current is IEnumerator){stack.Push((IEnumerator)current);continue;}
            yield return current;
        }
        r.completed=string.IsNullOrEmpty(r.failure);r.passed=r.completed&&r.checks.All(c=>c.passed);
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));File.WriteAllText(path,JsonUtility.ToJson(r,true));
        Debug.Log("[CQB_PORTABLE_SMOKE] passed="+r.passed+" checks="+r.checks.Count+" report="+path);
        done(r.passed);
    }
}
public sealed class CQBPortableSmokeRunner:MonoBehaviour
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Bootstrap()
    {
        if(!Environment.GetCommandLineArgs().Contains("-cqb-smoke"))return;
        new GameObject("PortableSmokeRunner").AddComponent<CQBPortableSmokeRunner>();
    }
    string Arg(string key,string fallback)
    {var args=Environment.GetCommandLineArgs();for(int i=0;i+1<args.Length;i++)if(args[i]==key)return args[i+1];return fallback;}
    IEnumerator Start()
    {yield return null;yield return CQBPortableSmoke.Run(Arg("-cqb-report",Path.Combine(Application.persistentDataPath,"smoke.json")),Arg("-cqb-api",""),ok=>Application.Quit(ok?0:1));}
}
