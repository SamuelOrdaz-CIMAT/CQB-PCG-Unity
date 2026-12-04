#if UNITY_EDITOR
using System;
using System.IO;
using System.Reflection;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class CQBActivityClosureReview
{
    [Serializable] public class Check {public string name;public bool passed;}
    [Serializable] public class Report
    {
        public string utc=DateTime.UtcNow.ToString("o"),failure;
        public bool passed;
        public string scope="Isolated session teardown regression, not a human activity or CQB validation.";
        public List<Check> checks=new List<Check>();
    }
    static void Field(object target,string name,object value)
    {target.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(target,value);}
    static void Property(object target,string name,object value)
    {target.GetType().GetProperty(name).GetSetMethod(true).Invoke(target,new[]{value});}
    static void Assert(Report report,string name,bool passed)
    {report.checks.Add(new Check{name=name,passed=passed});if(!passed)throw new InvalidOperationException(name);}

    [MenuItem("Tools/CQB/Comprobar cierre de sesion %#F10")]
    public static void Run()
    {
        if(EditorApplication.isPlaying){Debug.LogWarning("Stop Play before running the isolated closure review.");return;}
        var report=new Report();
        string folder=Path.GetFullPath(Path.Combine(Application.dataPath,"../DesktopEvidence/closure_"+Guid.NewGuid().ToString("N")));
        Directory.CreateDirectory(folder);
        try
        {
            foreach(string mode in new[]{"present","player_destroyed","generator_destroyed","generator_unassigned"})
            {
                var host=new GameObject("ClosureReview"){hideFlags=HideFlags.HideAndDontSave};host.SetActive(false);
                var rig=new GameObject("ClosureReviewRig"){hideFlags=HideFlags.HideAndDontSave};rig.SetActive(false);
                try
                {
                    var generator=host.AddComponent<CQBLevelGenerator>();
                    var activity=host.AddComponent<CQBDesktopActivity>();
                    rig.transform.position=new Vector3(2,3,4);
                    var camera=rig.AddComponent<Camera>();
                    Field(generator,"playerRig",rig);Field(activity,"generator",generator);Field(activity,"camera",camera);
                    string sessionFolder=Path.Combine(folder,mode);Directory.CreateDirectory(sessionFolder);
                    var session=new CQBDesktopActivity.Session{id=mode,status="running",executionSource="automated_closure_regression"};
                    session.events.Add(new CQBDesktopActivity.Event{action="prior_sample",position=new Vector3(7,8,9),positionAvailable=true});
                    Property(activity,"Current",session);Property(activity,"Folder",sessionFolder);Property(activity,"Running",true);
                    if(mode=="player_destroyed")UnityEngine.Object.DestroyImmediate(rig);
                    if(mode=="generator_destroyed")UnityEngine.Object.DestroyImmediate(generator);
                    if(mode=="generator_unassigned")Field(activity,"generator",null);
                    typeof(CQBDesktopActivity).GetMethod("OnDisable",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(activity,null);
                    var saved=JsonUtility.FromJson<CQBDesktopActivity.Session>(File.ReadAllText(Path.Combine(sessionFolder,"session.json")));
                    Assert(report,mode+"_interrupted_saved",!activity.Running&&saved.status=="interrupted"&&!string.IsNullOrEmpty(saved.endedUtc));
                    Assert(report,mode+"_prior_sample_preserved",saved.events.Count==2&&saved.events[0].position==new Vector3(7,8,9));
                    var last=saved.events[1];
                    Assert(report,mode+"_availability",saved.eventSchemaVersion==2&&last.positionAvailable==(mode=="present")&&last.cameraAvailable==(mode!="player_destroyed")&&!last.doorAvailable);
                    Assert(report,mode+"_final_event",last.action=="interruption"&&(last.positionAvailable?last.position==new Vector3(2,3,4):last.position==Vector3.zero));
                    // Closing again must not append another interruption or overwrite prior events.
                    typeof(CQBDesktopActivity).GetMethod("OnDisable",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(activity,null);
                    Assert(report,mode+"_idempotent",activity.Current.events.Count==2);
                }
                finally
                {if(host!=null)UnityEngine.Object.DestroyImmediate(host);if(rig!=null)UnityEngine.Object.DestroyImmediate(rig);}
            }
            report.passed=true;
        }
        catch(Exception error){report.failure=error.ToString();Debug.LogException(error);}
        finally
        {
            File.WriteAllText(Path.Combine(folder,"report.json"),JsonUtility.ToJson(report,true));
            Debug.Log("[CQB_CLOSURE_REVIEW] "+report.passed+" | "+report.checks.Count+" checks | "+folder);
        }
    }
}
#endif
