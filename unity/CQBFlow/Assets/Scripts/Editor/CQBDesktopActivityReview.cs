#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEditor;

public static class CQBDesktopActivityReview
{
    [Serializable] public class Check {public string name,detail;public bool passed;}
    [Serializable] public class Report
    {
        public string id,utc,failure,scope="Automated technical integration: scripted poses and responses, not a human route or approval of CQB suitability.";
        public bool completed,passed;
        public List<Check> checks=new List<Check>();
        public List<string> sessions=new List<string>();
        public CQBDesktopActivity.Configuration configuration;
    }
    static bool running;
    [MenuItem("Tools/CQB/Comprobar actividad de escritorio %#o")]
    public static void Start()
    {
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(running||!EditorApplication.isPlaying||g==null||g.LayoutBrowser==null)return;
        running=true;g.StartCoroutine(Run(g));
    }
    static void Assert(Report r,string name,bool ok,string detail)
    {r.checks.Add(new Check{name=name,passed=ok,detail=detail});if(!ok)throw new InvalidOperationException(name+": "+detail);}
    static IEnumerator Wait(CQBLayoutBrowser b)
    {float end=Time.realtimeSinceStartup+45;while(b.Busy&&Time.realtimeSinceStartup<end)yield return null;}
    static IEnumerator Run(CQBLevelGenerator g)
    {
        var r=new Report{id=Guid.NewGuid().ToString("N"),utc=DateTime.UtcNow.ToString("o")};
        string folder=Path.GetFullPath(Path.Combine(Application.dataPath,"../DesktopEvidence/activity_"+r.id));Directory.CreateDirectory(folder);
        var b=g.LayoutBrowser;var activity=g.GetComponent<CQBDesktopActivity>();bool prior=b.EvaluationLocked;
        try
        {
            yield return Wait(b);b.SetEvaluationLock(false);
            var entry=b.Catalog.FirstOrDefault(e=>e.seed==10);
            Assert(r,"input_seed10_archived",entry!=null,"Existing archived input, not a new generation or automatic formal selection.");
            b.LoadSaved(entry.hash);yield return Wait(b);yield return null;
            Assert(r,"input_committed",b.Active.hash==entry.hash&&b.Active.sessionVerified,"Same exact JSON.");
            Assert(r,"runtime_controller_attached",activity!=null,"Runtime controller, not editor-only confirmation.");
            yield return activity.Prepare();
            Assert(r,"candidate_prepared",activity.Config!=null,activity.Status);
            r.configuration=activity.Config;File.WriteAllText(Path.Combine(folder,"configuration.json"),JsonUtility.ToJson(activity.Config,true));
            File.Copy(b.Active.path,Path.Combine(folder,"entrada.json"));
            var synthetic=new CQBDoor{axis="x",x=0,y=0,width=1,height=2};
            Assert(r,"analytic_crossing",CQBDesktopActivity.DoorOpeningIntersection(new Vector3(0,1,-1),new Vector3(0,1,1),synthetic),"Segment crosses the exported opening.");
            Assert(r,"analytic_outside_width",!CQBDesktopActivity.DoorOpeningIntersection(new Vector3(1,1,-1),new Vector3(1,1,1),synthetic),"Off-opening control rejected.");
            Assert(r,"analytic_parallel",!CQBDesktopActivity.DoorOpeningIntersection(new Vector3(0,1,1),new Vector3(.2f,1,1),synthetic),"Parallel control rejected.");
            Assert(r,"begin",activity.Begin("automated_editor_integration"),"Initial placement is not a walked route.");
            g.DesktopProbeActive=true;
            b.SetEvaluationLock(false);
            Assert(r,"cannot_unlock_during_case",b.EvaluationLocked,"Catalog input stays fixed.");
            int loads=b.SuccessfulLoads;b.ReloadActive();
            Assert(r,"cannot_reload_during_case",!b.Busy&&b.SuccessfulLoads==loads,"No silent actor or door reset.");
            yield return b.Load(File.ReadAllBytes(b.Active.path),"negative_direct_load",true);
            Assert(r,"direct_load_during_case_rejected",!b.Busy&&b.SuccessfulLoads==loads,"The public coroutine cannot bypass the session lock.");
            activity.TargetDoor.SetOpen(true,true);
            Assert(r,"wrong_door_state_rejected",!activity.Respond(false)&&activity.Step==0,"Missing condition is not counted as a success.");
            activity.TargetDoor.SetOpen(false,true);
            activity.Pose(activity.Config.conditions[0].playerPosition+Vector3.up*0+Vector3.right*2,activity.Config.occupantA+Vector3.up*1.55f);
            Assert(r,"outside_zone_rejected",!activity.Respond(false)&&activity.Step==0,"Observation from wrong viewpoint is not counted.");
            activity.Pose(activity.Config.conditions[0].playerPosition+Vector3.up,activity.Config.occupantA+Vector3.up*1.55f);
            Assert(r,"wrong_height_rejected",!activity.Respond(false)&&activity.Step==0,"A different camera elevation is not accepted as the same control point.");
            activity.Pose(activity.Config.conditions[0].playerPosition,activity.Config.occupantA+Vector3.up*1.55f);
            g.SetDesktopView(g.DesktopPlayer.eulerAngles.y+180,0);
            Assert(r,"out_of_field_rejected",!activity.Respond(false)&&activity.Step==0,"Outside FOV is not classified as occluded.");
            activity.ResetCase("automated_negative_controls_reset");
            Assert(r,"interruption_preserved",activity.Current.status=="interrupted"&&File.Exists(Path.Combine(activity.Folder,"session.json")),"Negative-controls session retained, not removed.");
            for(int repeat=0;repeat<3;repeat++)
            {
                Assert(r,"begin_repeat_"+repeat,activity.Begin("automated_editor_integration"),"Engineering repeat, not three human trials.");
                g.DesktopProbeActive=true;
                foreach(var c in activity.Config.conditions)
                {
                    activity.TargetDoor.SetOpen(c.doorOpen,true);
                    var a=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().First(x=>x.occupantId==c.occupant);
                    activity.Pose(c.playerPosition,a.ReferencePoint);Physics.SyncTransforms();
                    yield return new WaitForEndOfFrame();
                    string collider;bool observed=activity.Visible(a,out collider);
                    Assert(r,"reference_"+repeat+"_"+c.id,observed==c.expectedVisible,"Expected reference vs physics; image review separate. First collider: "+collider);
                    Assert(r,"response_"+repeat+"_"+c.id,activity.Respond(c.expectedVisible),"Runtime response path, not directly invoking occupant state.");
                }
                Assert(r,"sequence_complete_"+repeat,activity.Current.sequenceComplete&&activity.Current.technicalAnswersMatch,"All four observations retained.");
                Assert(r,"reviews_not_automatically_passed_"+repeat,activity.Current.renderedImageReview=="pending"&&activity.Current.pertinenceReview=="pending"&&activity.Current.routeReview=="pending","No automatic whole-case approval.");
                Assert(r,"occupant_states_"+repeat,UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().All(a=>a.State==CQBSoldierOccupant.OccupantState.ObservationConfirmed),"Visible responses confirm A/B through the runtime controller.");
                string target=Path.Combine(folder,"session_"+repeat);Directory.CreateDirectory(target);
                foreach(var file in Directory.GetFiles(activity.Folder))File.Copy(file,Path.Combine(target,Path.GetFileName(file)));
                r.sessions.Add(activity.Current.id);
                activity.ResetCase("automated_repeat_reset");
                Assert(r,"reset_"+repeat,!activity.TargetDoor.IsOpen&&UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().All(a=>a.State==CQBSoldierOccupant.OccupantState.Present),"Door and states return to initial values; session remains archived.");
            }
            // An incorrect answer must remain a discrepancy, never be rewritten as correct.
            activity.Begin("automated_incorrect_answer_control");g.DesktopProbeActive=true;
            Assert(r,"incorrect_answer_retained",activity.Respond(true)&&!activity.Current.observations[0].matched,"Recorded error is not mistaken for a geometry failure or a pass.");
            activity.ResetCase("incorrect_answer_control_end");
            r.completed=true;r.passed=r.checks.All(c=>c.passed);
        }
        finally
        {
            if(activity!=null&&activity.Running)activity.Abort("test_terminated");
            if(!b.Busy)b.SetEvaluationLock(prior);
            r.failure=r.completed?"":"Incomplete sequence. Inspect Unity log and preserve failed check.";
            File.WriteAllText(Path.Combine(folder,"resultado.json"),JsonUtility.ToJson(r,true));
            Debug.Log("[CQB_DESKTOP_ACTIVITY] passed="+r.passed+" checks="+r.checks.Count+" | "+folder);
            g.DesktopProbeActive=false;running=false;
        }
    }
}
#endif
