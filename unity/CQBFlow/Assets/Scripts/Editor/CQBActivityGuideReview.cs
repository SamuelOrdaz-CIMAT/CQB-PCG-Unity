#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEditor;

public static class CQBActivityGuideReview
{
    [Serializable] public class Check {public string name;public bool passed;}
    [Serializable] public class Report
    {
        public string utc=DateTime.UtcNow.ToString("o"),inputSha256,failure,session;
        public bool passed,completed;
        public string scope="Automated guidance regression with scripted positions and responses; not a human route or suitability assessment.";
        public List<Check> checks=new List<Check>();
    }
    static bool running;
    static void CheckResult(Report r,string name,bool ok)
    {r.checks.Add(new Check{name=name,passed=ok});if(!ok)throw new InvalidOperationException(name);}
    [MenuItem("Tools/CQB/Comprobar guia de actividad %#F9")]
    public static void Start()
    {
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(running||!EditorApplication.isPlaying||g==null||g.LayoutBrowser==null)return;
        var activity=g.GetComponent<CQBDesktopActivity>();
        if(activity==null||activity.Running||g.LayoutBrowser.Busy){Debug.LogWarning("Finish or reset the current activity before checking guidance.");return;}
        running=true;g.StartCoroutine(Run(g,activity));
    }
    static IEnumerator Run(CQBLevelGenerator g,CQBDesktopActivity activity)
    {
        var report=new Report();var browser=g.LayoutBrowser;bool locked=browser.EvaluationLocked,probe=g.DesktopProbeActive;
        var originalPosition=g.DesktopPlayer.position;var originalCamera=g.DesktopPlayer.GetComponentInChildren<Camera>();
        float yaw=g.DesktopPlayer.eulerAngles.y,pitch=Mathf.DeltaAngle(0,originalCamera.transform.localEulerAngles.x);
        string folder=Path.GetFullPath(Path.Combine(Application.dataPath,"../DesktopEvidence/guide_"+Guid.NewGuid().ToString("N")));
        Directory.CreateDirectory(folder);
        try
        {
            report.inputSha256=browser.Active.hash;
            yield return activity.Prepare();
            CheckResult(report,"prepared_current_input",activity.PreparedForActiveInput);
            CheckResult(report,"map_identity_match",activity.NavigationConfiguration(browser.Active.mapId,browser.Active.hash)==activity.Config);
            CheckResult(report,"map_rejects_other_hash",activity.NavigationConfiguration(browser.Active.mapId,"other")==null);
            CheckResult(report,"map_rejects_other_map",activity.NavigationConfiguration("other",browser.Active.hash)==null);
            CheckResult(report,"condition_order_unchanged",string.Join(",",activity.Config.conditions.Select(c=>c.id))=="V1,V2,V4,V3");
            CheckResult(report,"begin",activity.Begin("automated_guidance_regression"));g.DesktopProbeActive=true;
            report.session=activity.Current.id;
            foreach(var condition in activity.Config.conditions)
            {
                var actor=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().Single(a=>a.occupantId==condition.occupant);
                activity.TargetDoor.SetOpen(condition.doorOpen,true);
                activity.Pose(condition.playerPosition,actor.ReferencePoint);Physics.SyncTransforms();
                CheckResult(report,condition.id+"_ready_at_condition",activity.GetStepGuide().Ready&&activity.ActiveCondition==condition);
                string instruction=activity.GetStepGuide().instruction;bool expected=condition.expectedVisible;
                condition.expectedVisible=!expected;
                CheckResult(report,condition.id+"_does_not_disclose_expected_answer",activity.GetStepGuide().instruction==instruction);
                condition.expectedVisible=expected;
                activity.Pose(condition.playerPosition+Vector3.right*2,actor.ReferencePoint);Physics.SyncTransforms();
                int before=activity.Step;
                CheckResult(report,condition.id+"_point_guidance",!activity.GetStepGuide().pointReady&&activity.GetStepGuide().instruction.Contains(condition.point));
                CheckResult(report,condition.id+"_wrong_point_rejected",!activity.Respond(expected)&&activity.Step==before);
                activity.Pose(condition.playerPosition,actor.ReferencePoint);
                activity.TargetDoor.SetOpen(!condition.doorOpen,true);Physics.SyncTransforms();
                CheckResult(report,condition.id+"_door_guidance",!activity.GetStepGuide().doorReady&&activity.GetStepGuide().instruction.Contains("puerta D"));
                CheckResult(report,condition.id+"_wrong_door_rejected",!activity.Respond(expected)&&activity.Step==before);
                activity.TargetDoor.SetOpen(condition.doorOpen,true);
                g.SetDesktopView(g.DesktopPlayer.eulerAngles.y+180,0);
                CheckResult(report,condition.id+"_orientation_guidance",!activity.GetStepGuide().aimReady&&activity.GetStepGuide().instruction.Contains("Gira"));
                CheckResult(report,condition.id+"_wrong_orientation_rejected",!activity.Respond(expected)&&activity.Step==before);
                activity.Pose(condition.playerPosition,actor.ReferencePoint);Physics.SyncTransforms();
                yield return new WaitForEndOfFrame();
                CheckResult(report,condition.id+"_response_advances_once",activity.Respond(expected)&&activity.Step==before+1);
            }
            CheckResult(report,"complete_and_reviews_pending",activity.Current.sequenceComplete&&activity.Current.technicalAnswersMatch&&activity.Current.routeReview=="pending"&&activity.Current.pertinenceReview=="pending");
            CheckResult(report,"input_unchanged",browser.Active.hash==report.inputSha256);
            File.Copy(Path.Combine(activity.Folder,"session.json"),Path.Combine(folder,"session.json"));
            report.completed=true;report.passed=report.checks.All(c=>c.passed);
        }
        finally
        {
            if(activity.Running)activity.Abort("guidance_test_end");
            if(activity.PreparedForActiveInput)activity.ResetCase("guidance_test_reset");
            activity.Pose(originalPosition,originalPosition+Vector3.forward*3);g.SetDesktopView(yaw,pitch);
            if(!browser.Busy)browser.SetEvaluationLock(locked);
            g.DesktopProbeActive=probe;
            report.failure=report.completed?"":"Incomplete; inspect Unity log and preserve failed checks.";
            File.WriteAllText(Path.Combine(folder,"report.json"),JsonUtility.ToJson(report,true));
            Debug.Log("[CQB_GUIDE_REVIEW] "+report.passed+" | "+report.checks.Count+" checks | "+folder);running=false;
        }
    }
}
#endif
