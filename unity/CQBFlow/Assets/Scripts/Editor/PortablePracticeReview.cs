#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
public static class PortablePracticeReview
{
    const string Flag="PortablePracticeReview";
    static bool started;static double deadline;
    static string Output=>Environment.GetEnvironmentVariable("CQB_PLAYER_OUTPUT");
    static string Inputs=>Environment.GetEnvironmentVariable("CQB_PLAYER_INPUTS");
    [Serializable] public class Check {public string name,detail;public bool passed;}
    [Serializable] public class Report {public string revision=CQBTargetPractice.Revision,failure;public bool completed,passed;public List<Check> checks=new List<Check>();}
    static Report report;
    [InitializeOnLoadMethod] static void Init(){EditorApplication.update+=Tick;}
    public static void Run(){SessionState.SetBool(Flag,true);EditorSceneManager.OpenScene("Assets/Scenes/CQBFlow.unity");EditorApplication.isPlaying=true;}
    static void Tick()
    {
        if(started){if(EditorApplication.timeSinceStartup>deadline){report.failure="Review timeout";Save();EditorApplication.Exit(3);}return;}
        if(!SessionState.GetBool(Flag,false)||!EditorApplication.isPlaying)return;
        if(deadline==0)deadline=EditorApplication.timeSinceStartup+240;
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(g!=null&&g.LayoutBrowser!=null&&!g.LayoutBrowser.Busy&&g.LayoutBrowser.Active!=null)
        {started=true;SessionState.SetBool(Flag,false);Directory.CreateDirectory(Output);report=new Report();g.StartCoroutine(Guard(Review(g)));}
    }
    static IEnumerator Guard(IEnumerator r)
    {while(true){bool next;try{next=r.MoveNext();}catch(Exception e){report.failure=e.ToString();Save();EditorApplication.Exit(2);yield break;}if(!next)yield break;yield return r.Current;}}
    static void Save(){File.WriteAllText(Path.Combine(Output,"review.json"),JsonUtility.ToJson(report,true));}
    static void CheckIt(string name,bool value,string detail)
    {report.checks.Add(new Check{name=name,passed=value,detail=detail});Save();if(!value){report.failure=name+": "+detail;Save();EditorApplication.Exit(2);throw new Exception(report.failure);}}
    static IEnumerator Review(CQBLevelGenerator g)
    {
        var activity=g.GetComponent<CQBDesktopActivity>();Time.captureFramerate=24;
        foreach(int seed in new[]{100,104})
        {
            g.LayoutBrowser.SetEvaluationLock(false);byte[] bytes=File.ReadAllBytes(Path.Combine(Inputs,"seed_"+seed+".json"));
            yield return g.LayoutBrowser.Load(bytes,"green_player_visual_regression_20261208",false);yield return null;
            CheckIt("input_admitted_"+seed,g.LayoutBrowser.Active!=null&&g.LayoutBrowser.Active.hash==CQBLayoutBrowser.Hash(bytes),"Exact archived input.");
            var view=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();
            CheckIt("visual_attached_"+seed,view!=null&&view.Body!=null&&view.FirstPerson!=null&&view.ViewCamera!=null,"Sanitized visual resources attached to the existing rig.");
            CheckIt("one_rig_visual_"+seed,UnityEngine.Object.FindObjectsOfType<CQBDesktopPlayerVisual>().Length==1&&UnityEngine.Object.FindObjectsOfType<Camera>().Count(c=>c.name=="PlayerViewModelCamera")==1,"No leaked view model after a layout change.");
            var cc=g.DesktopPlayer.GetComponent<CharacterController>();
            CheckIt("controller_unchanged_"+seed,cc!=null&&Mathf.Abs(cc.height-1.7f)<.001f&&Mathf.Abs(cc.radius-.24f)<.001f,"Original controller dimensions.");
            CheckIt("no_visual_physics_"+seed,view.Body.GetComponentsInChildren<Collider>().Length==0&&view.FirstPerson.GetComponentsInChildren<Collider>().Length==0&&view.Body.GetComponentsInChildren<Rigidbody>().Length==0,"Body/weapon do not add colliders or rigidbodies.");
            CheckIt("no_visual_behaviour_"+seed,view.Body.GetComponentsInChildren<MonoBehaviour>().Length==0&&view.FirstPerson.GetComponentsInChildren<MonoBehaviour>().Length==0,"No gun script, policy, sensors or duplicate movement controller on either visual.");
            CheckIt("camera_preserved_"+seed,Mathf.Abs(view.WorldCamera.fieldOfView-72)<.001f&&Mathf.Abs(view.WorldCamera.transform.localPosition.y-g.playerEyeHeight)<.001f,"Original evaluation camera FOV and eye height.");
            CheckIt("rendering_separated_"+seed,(view.WorldCamera.cullingMask&(1<<CQBDesktopPlayerVisual.ViewLayer))==0&&view.ViewCamera.cullingMask==(1<<CQBDesktopPlayerVisual.ViewLayer)&&view.ViewCamera.clearFlags==CameraClearFlags.Depth,"Cosmetic view model in a depth-only overlay camera, outside physics.");
            CheckIt("barrel_anchors_"+seed,view.AimAnchorsReady,"Explicit procedural barrel and grip anchors.");
            CheckIt("one_listener_"+seed,UnityEngine.Object.FindObjectsOfType<AudioListener>().Count(a=>a.enabled)==1,"No second AudioListener.");
            g.DesktopProbeActive=true;var scene=CQBLayoutChecks.Scene(g,g.LayoutBrowser.Active.hash);CheckIt("scene_passage_"+seed,scene.passed,scene.failure??"Sampled scene and local door passage remain valid.");
            yield return activity.Prepare();CheckIt("case_prepared_"+seed,activity.Config!=null,"C01 remains preparable.");
            if(!activity.Begin("automated_green_player_visual_regression_20261208"))throw new Exception(activity.Status);
            g.DesktopProbeActive=true;
            foreach(var condition in activity.Config.conditions)
            {
                var actor=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().First(a=>a.occupantId==condition.occupant);
                if(activity.TargetDoor.IsOpen!=condition.doorOpen)
                {
                    var park=new Vector3(1000,.18f,1000);activity.Pose(park,park+Vector3.forward);activity.TargetDoor.Toggle();
                    float until=Time.realtimeSinceStartup+3;while(activity.TargetDoor.IsAnimating&&Time.realtimeSinceStartup<until)yield return null;
                    CheckIt("door_"+seed+"_"+condition.id,activity.TargetDoor.IsOpen==condition.doorOpen&&!activity.TargetDoor.IsObstructed,"Original door component Toggle.");
                }
                activity.Pose(condition.playerPosition,actor.ReferencePoint);Physics.SyncTransforms();yield return null;
                string hit;bool before=activity.Visible(actor,out hit);view.FirstPerson.SetActive(false);view.Body.SetActive(false);Physics.SyncTransforms();bool without=activity.Visible(actor,out hit);view.FirstPerson.SetActive(true);view.Body.SetActive(true);
                CheckIt("visibility_unchanged_"+seed+"_"+condition.id,before==without&&before==condition.expectedVisible,"Enabling visual body/weapon does not change the physical reference result.");
                CheckIt("barrel_alignment_"+seed+"_"+condition.id,view.AimErrorDegrees<.05f,"Actual barrel ray converges on the visual camera-center target; error="+view.AimErrorDegrees);
                Vector3 ahead=view.MuzzleWorld+view.BarrelForwardWorld*Vector3.Distance(view.MuzzleWorld,view.VisualAimTargetWorld);
                var projected=view.ViewCamera.WorldToViewportPoint(ahead);
                CheckIt("screen_center_alignment_"+seed+"_"+condition.id,Mathf.Abs(projected.x-.5f)<.001f&&Mathf.Abs(projected.y-.5f)<.001f,"Barrel extension projects to center: "+projected);
                var world=Capture(view,false,Path.Combine(Output,"seed_"+seed+"_"+condition.id+"_world.png"));
                var full=Capture(view,true,Path.Combine(Output,"seed_"+seed+"_"+condition.id+"_firstperson.png"));
                int changed=0;for(int x=600;x<680;x++)for(int y=320;y<400;y++)if(ColorDistance(world.GetPixel(x,y),full.GetPixel(x,y))>.04f)changed++;
                CheckIt("center_clear_"+seed+"_"+condition.id,changed==0,"Central 80x80 reference region remains unobscured; changed="+changed);
                UnityEngine.Object.DestroyImmediate(world);UnityEngine.Object.DestroyImmediate(full);
                CheckIt("answer_recorded_"+seed+"_"+condition.id,activity.Respond(before),"Measured answer, not forced desired response.");
            }
            CheckIt("sequence_complete_"+seed,activity.Current.sequenceComplete&&activity.Current.technicalAnswersMatch,"Four controlled conditions remain completable; not a human route.");

            yield return PracticeChecks(g,activity,seed);
        }
        report.completed=true;report.passed=report.checks.All(c=>c.passed);Save();EditorApplication.Exit(report.passed?0:1);
    }
    static IEnumerator PracticeChecks(CQBLevelGenerator g,CQBDesktopActivity activity,int seed)
    {
        var practice=g.GetComponent<CQBTargetPractice>();var ui=g.GetComponent<CQBDesktopInterface>();
        CheckIt("practice_component_"+seed,practice!=null,"Explicit optional component, outside the evaluated C01 case.");
        activity.ResetCase("target_practice_review_start");ui.ClosePanels();
        CheckIt("inactive_control_visible_"+seed,!practice.PracticeEnabled&&practice.PracticePanelVisible,"An activation control is visible before F10.");
        var disabled=practice.HandlePrimaryClick(new Vector2(Screen.width*.5f,Screen.height*.5f));
        CheckIt("disabled_click_explained_"+seed,!disabled.fired&&disabled.result=="disabled"&&practice.Status.Contains("F10"),"Disabled click shows how to enable practice.");
        ui.ToggleHidden();CheckIt("hide_all_hides_practice_"+seed,!practice.PracticePanelVisible,"F2 hides this control too.");ui.ToggleHidden();
        g.LayoutBrowser.SetEvaluationLock(true);
        CheckIt("evaluation_enable_explained_"+seed,!practice.SetPractice(true,"automated_locked_start")&&practice.Status.Contains("F5"),"No silent failure: explicit exploration instruction.");
        g.LayoutBrowser.SetEvaluationLock(false);
        var cfg=activity.Config;
        var a=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().First(t=>t.occupantId=="A");
        var b=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>().First(t=>t.occupantId=="B");
        yield return CosmeticChecks(g,seed,a);
        yield return IdentificationChecks(g,activity,seed,a,b);
        CheckIt("practice_enable_"+seed,practice.SetPractice(true,"automated_optional_practice_review"),practice.Status);
        CheckIt("free_practice_explicit_"+seed,practice.SetIdentification(false,"automated_legacy_free_mode"),"Legacy regression is explicitly free practice, not identification.");
        int priorShots=practice.Shots;float scale=CQBDesktopInterface.InterfaceScale;
        var hud=practice.PracticePanelRect;var uiShot=practice.HandlePrimaryClick(new Vector2((hud.x+20)*scale,Screen.height-(hud.y+20)*scale));
        CheckIt("HUD_click_does_not_shoot_"+seed,!uiShot.fired&&uiShot.result=="interface_click"&&practice.Shots==priorShots,"Clicking activation/restore/exit controls must not shoot behind the UI.");
        uiShot=practice.HandlePrimaryClick(new Vector2(30*scale,22*scale));
        CheckIt("toolbar_click_does_not_shoot_"+seed,!uiShot.fired&&uiShot.result=="interface_click"&&practice.Shots==priorShots,"Bottom toolbar consumes its click.");
        activity.Pose(cfg.conditions[0].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return null;
        var shot=practice.TryFire("automated_closed_door_probe");
        CheckIt("closed_door_blocks_shot_"+seed,shot.fired&&shot.result!="target_hit"&&a.gameObject.activeSelf&&b.gameObject.activeSelf,"Closed door: "+shot.result+"; collider="+shot.collider);
        practice.RestoreTargets("clear_cooldown_for_open_probe");
        var park=new Vector3(1000,.18f,1000);activity.Pose(park,park+Vector3.forward);activity.TargetDoor.Toggle();
        float until=Time.realtimeSinceStartup+3;while(activity.TargetDoor.IsAnimating&&Time.realtimeSinceStartup<until)yield return null;
        CheckIt("practice_door_opens_"+seed,activity.TargetDoor.IsOpen&&!activity.TargetDoor.IsObstructed,"Door component completes normally.");
        activity.Pose(cfg.conditions[1].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return new WaitForSecondsRealtime(.12f);
        var view=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();
        var before=Capture(view,true,Path.Combine(Output,"practice_"+seed+"_before.png"));UnityEngine.Object.DestroyImmediate(before);
        shot=practice.HandlePrimaryClick(new Vector2(Screen.width*.5f,Screen.height*.5f));
        CheckIt("visible_target_hit_"+seed,shot.fired&&shot.result=="target_hit"&&shot.occupant=="A",shot.result+"; collider="+shot.collider);
        CheckIt("designed_sound_used_"+seed,practice.ShotSoundName.StartsWith("CQBShotPresentation"),practice.ShotSoundName);
        CheckIt("only_hit_target_removed_"+seed,!a.gameObject.activeSelf&&b.gameObject.activeSelf&&practice.RemovedCount==1,"Hit target is hidden, not destroyed; other occupant retained.");
        var after=Capture(view,true,Path.Combine(Output,"practice_"+seed+"_impact.png"));UnityEngine.Object.DestroyImmediate(after);
        int count=practice.Shots;yield return new WaitForSecondsRealtime(.35f);
        CheckIt("no_automatic_fire_"+seed,practice.Shots==count,"No subsequent shot without another explicit input.");
        var clear=Capture(view,true,Path.Combine(Output,"practice_"+seed+"_after.png"));UnityEngine.Object.DestroyImmediate(clear);
        shot=practice.TryFire("automated_repeat_removed_target");
        CheckIt("removed_target_not_hit_twice_"+seed,shot.result!="target_hit"&&practice.Hits==1,"Inactive target no longer receives the ray.");
        practice.RestoreTargets("automated_restore");
        CheckIt("restore_targets_"+seed,a.gameObject.activeSelf&&b.gameObject.activeSelf&&practice.RemovedCount==0,"F11-equivalent component action restores targets and colliders.");
        ui.Toggle(CQBDesktopInterface.Panel.Help);int shots=practice.Shots;
        shot=practice.HandlePrimaryClick(new Vector2(Screen.width*.5f,Screen.height*.5f));
        CheckIt("panel_does_not_fire_"+seed,!shot.fired&&shot.result=="panel_open"&&practice.Shots==shots,"Clicking a help/control panel does not fire.");CheckIt("panel_rejection_explained_"+seed,practice.Status.Contains("Cierra"),"An open panel explains why firing is blocked.");ui.ClosePanels();
        g.LayoutBrowser.SetEvaluationLock(true);shot=practice.TryFire("automated_evaluation_lock_negative");
        CheckIt("evaluation_does_not_fire_"+seed,!shot.fired&&shot.result=="evaluation_locked"&&a.gameObject.activeSelf,"Evaluation lock blocks the action.");g.LayoutBrowser.SetEvaluationLock(false);
        practice.EndPractice("before_transition_check");
        CheckIt("practice_can_restart_"+seed,practice.SetPractice(true,"automated_reenable"),practice.Status);
        practice.SetIdentification(false,"automated_legacy_free_mode");
        activity.Pose(cfg.conditions[1].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return null;
        shot=practice.TryFire("automated_retire_before_prepare");CheckIt("retire_before_prepare_"+seed,shot.result=="target_hit"&&!a.gameObject.activeSelf,shot.result);
        yield return activity.Prepare();
        CheckIt("prepare_restores_and_stops_practice_"+seed,!practice.PracticeEnabled&&a.gameObject.activeSelf&&b.gameObject.activeSelf&&activity.Config!=null,"Preparing C01 restores actors before searching for observation conditions.");
        CheckIt("case_begin_after_practice_"+seed,activity.Begin("automated_after_optional_practice"),activity.Status);
        CheckIt("cannot_enable_during_C01_"+seed,!practice.SetPractice(true,"automated_c01_negative"),"Running C01 does not allow the shooting mode.");CheckIt("C01_rejection_explained_"+seed,practice.Status.Contains("F8"),"Do not silently unlock or interrupt C01.");
        shot=practice.TryFire("automated_c01_fire_negative");
        CheckIt("C01_target_preserved_"+seed,!shot.fired&&a.gameObject.activeSelf&&b.gameObject.activeSelf,"Case targets remain present.");activity.Abort("practice_regression_complete");
        CheckIt("practice_record_saved_"+seed,!string.IsNullOrEmpty(practice.RecordPath)&&File.ReadAllText(practice.RecordPath).Contains("target_hit"),"Separate event log, not added to pilot observations.");
        if(seed==100)
        {
            CheckIt("enable_for_layout_transition",practice.SetPractice(true,"automated_layout_transition"),practice.Status);
        practice.SetIdentification(false,"automated_legacy_free_mode");
            activity.TargetDoor.SetOpen(true,true);activity.Pose(activity.Config.conditions[1].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return null;
            shot=practice.TryFire("automated_before_layout_change");CheckIt("retire_before_layout_change",shot.result=="target_hit",shot.result);
            var bytes=File.ReadAllBytes(Path.Combine(Inputs,"seed_104.json"));
            yield return g.LayoutBrowser.Load(bytes,"automated_practice_layout_transition",false);yield return null;
            var actors=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>();
            CheckIt("layout_change_stops_practice",!practice.PracticeEnabled&&actors.Length==2&&actors.All(t=>t.inputSha256==g.LayoutBrowser.Active.hash),"New input has fresh targets, no carried removal state.");
        }
    }

    static IEnumerator IdentificationChecks(CQBLevelGenerator g,CQBDesktopActivity activity,int seed,CQBSoldierOccupant a,CQBSoldierOccupant b)
    {
        var p=g.GetComponent<CQBTargetPractice>();var ui=g.GetComponent<CQBDesktopInterface>();var cfg=activity.Config;
        CheckIt("identification_starts_"+seed,p.SetPractice(true,"automated_identification"),p.Status);
        CheckIt("identification_default_"+seed,p.IdentificationEnabled&&p.MarkerCount==2&&p.MarkerPhysicsFree,"Two neutral depth-tested badges; no new colliders.");
        CheckIt("runtime_material_resource_"+seed,Resources.Load<Material>("CQBPracticeColor")!=null,"Explicit Resources dependency survives shader stripping in a standalone build.");
        CheckIt("neutral_category_assignment_"+seed,p.Category(a)=="azul"&&p.Category(b)=="naranja","Explicit task labels, not hostile/friendly classification.");
        activity.TargetDoor.SetOpen(false,true);activity.Pose(cfg.conditions[0].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return null;
        var item=p.TryIdentify("azul","automated_closed_door");
        CheckIt("occluded_actor_not_identified_"+seed,item.result=="no_visible_character"&&string.IsNullOrEmpty(item.occupant),"First collider blocks actor metadata behind the door.");
        var view=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();
        var im=Capture(view,true,Path.Combine(Output,"identify_"+seed+"_closed.png"));UnityEngine.Object.DestroyImmediate(im);
        var badge=a.transform.Find("Category_BlueCircle").gameObject;
        var closedWith=Capture(view,true,Path.Combine(Output,"badge_"+seed+"_closed_on.png"));badge.SetActive(false);
        var closedWithout=Capture(view,true,Path.Combine(Output,"badge_"+seed+"_closed_off.png"));badge.SetActive(true);
        var pixelsWith=closedWith.GetPixels32();var pixelsWithout=closedWithout.GetPixels32();int leaked=0;
        for(int i=0;i<pixelsWith.Length;i++)if(!pixelsWith[i].Equals(pixelsWithout[i]))leaked++;
        CheckIt("closed_door_hides_badge_"+seed,leaked==0,"Closed-view pixels changed by badge: "+leaked);
        UnityEngine.Object.DestroyImmediate(closedWith);UnityEngine.Object.DestroyImmediate(closedWithout);
        activity.TargetDoor.SetOpen(true,true);activity.Pose(cfg.conditions[1].playerPosition,a.ReferencePoint);Physics.SyncTransforms();yield return null;
        var rejected=p.TryFire("automated_without_identification");
        CheckIt("identification_required_"+seed,!rejected.fired&&rejected.result=="identification_required"&&a.gameObject.activeSelf,"No simulated shot before a matching declaration.");
        item=p.TryIdentify("verde","automated_invalid_category");
        CheckIt("invalid_category_rejected_"+seed,item.result=="invalid_category","Only the declared protocol categories accepted.");
        item=p.TryIdentify("naranja","automated_wrong_category");
        rejected=p.TryFire("automated_after_wrong_category");
        CheckIt("wrong_category_no_interaction_"+seed,!item.correct&&item.result=="mismatched"&&!rejected.fired&&a.gameObject.activeSelf,"A wrong declaration cannot remove the character.");
        item=p.TryIdentify("azul","automated_matching_category");
        CheckIt("matching_category_recorded_"+seed,item.correct&&item.occupant=="A"&&item.inputSha256==g.LayoutBrowser.Active.hash&&p.CorrectIdentifications==1,"Explicit response linked to the exact map input.");
        im=Capture(view,true,Path.Combine(Output,"identify_"+seed+"_blue.png"));
        int blue=0;foreach(var c in im.GetPixels32())if(c.b>c.r+65&&c.b>c.g+30)blue++;
        CheckIt("blue_badge_renders_"+seed,blue>20,"Blue badge visible in render: "+blue+" pixels.");UnityEngine.Object.DestroyImmediate(im);
        var camera=view.WorldCamera;var pos=camera.transform.position;camera.transform.position=pos+camera.transform.forward*.3f;
        rejected=p.TryFire("automated_changed_pose");camera.transform.position=pos;
        CheckIt("changed_pose_invalidates_"+seed,!rejected.fired&&a.gameObject.activeSelf,"The declaration is scoped to a bounded observation pose.");
        ui.Toggle(CQBDesktopInterface.Panel.Help);item=p.TryIdentify("azul","automated_panel");
        CheckIt("panel_blocks_identification_"+seed,item.result=="panel_open","UI actions are not scene identification responses.");ui.ClosePanels();
        item=p.TryIdentify("azul","automated_matching_again");var shot=p.TryFire("automated_identified_interaction");
        CheckIt("matched_actor_interaction_"+seed,shot.fired&&shot.result=="target_hit"&&shot.identification!=null&&shot.identification.correct&&!a.gameObject.activeSelf&&b.gameObject.activeSelf,"Interaction carries its matching identification record.");
        p.RestoreTargets("automated_identification_reset");
        CheckIt("restore_clears_identification_"+seed,p.LastIdentification==null&&a.gameObject.activeSelf,"A restored actor requires a fresh declaration.");
        activity.Pose(cfg.conditions[2].playerPosition,b.ReferencePoint);Physics.SyncTransforms();yield return null;
        item=p.TryIdentify("naranja","automated_control_identification");
        CheckIt("control_identified_"+seed,item.correct&&item.occupant=="B",item.result+" "+item.occupant);
        im=Capture(view,true,Path.Combine(Output,"identify_"+seed+"_orange.png"));UnityEngine.Object.DestroyImmediate(im);
        shot=p.TryFire("automated_control_preservation");
        CheckIt("control_preserved_"+seed,!shot.fired&&shot.result=="control_preserved"&&b.gameObject.activeSelf,"Control does not disappear even after a matching declaration.");
        g.LayoutBrowser.SetEvaluationLock(true);item=p.TryIdentify("naranja","automated_evaluation_lock");
        CheckIt("evaluation_blocks_identification_"+seed,item.result=="evaluation_or_input_blocked","C01 lock not bypassed.");g.LayoutBrowser.SetEvaluationLock(false);
        p.EndPractice("identification_review_complete");
        CheckIt("markers_removed_on_exit_"+seed,p.MarkerCount==0&&a.gameObject.activeSelf&&b.gameObject.activeSelf,"No badges or retired characters carried into C01.");
        var lines=File.ReadAllLines(p.RecordPath);var record=string.Join("\n",lines);
        CheckIt("separate_identification_log_"+seed,record.Contains("identification")&&record.Contains("mismatched")&&record.Contains("control_preserved"),"Positive and negative probes preserved outside pilot/study records.");
        activity.TargetDoor.SetOpen(false,true);
    }

    static IEnumerator CosmeticChecks(CQBLevelGenerator g,int seed,CQBSoldierOccupant actor)
    {
        var p=g.GetComponent<CQBOccupantIdlePresentation>();
        CheckIt("presentation_component_"+seed,p!=null,"Cosmetic controller attached to the generator, not to the collision rig.");
        var clip=Resources.Load<AudioClip>("CQBShotPresentation");
        CheckIt("presentation_audio_"+seed,clip!=null&&clip.length>.3f&&clip.length<.5f&&clip.frequency==44100,"Original designed audio resource.");
        var root=actor.transform.position;var reference=actor.ReferencePoint;var col=actor.GetComponent<CapsuleCollider>();var bounds=col.bounds;
        var visual=actor.transform.Find("FrozenVisual");var rotation=visual.localRotation;var scale=visual.localScale;
        g.DesktopProbeActive=false;p.Step(0);p.Step(.7f);
        CheckIt("idle_visible_transform_"+seed,p.MaxJointDeltaDegrees>2&&p.LiveVisualCount==2&&!visual.gameObject.activeSelf,"Articulated head/torso/arm motion above two degrees, not whole-body micro-scaling.");
        Physics.SyncTransforms();
        var activity=g.GetComponent<CQBDesktopActivity>();var viewForAnimation=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();
        activity.TargetDoor.SetOpen(true,true);activity.Pose(activity.Config.conditions[1].playerPosition,actor.ReferencePoint);Physics.SyncTransforms();
        p.Step(0);var frameA=Capture(viewForAnimation,true,Path.Combine(Output,"idle_"+seed+"_pose_a.png"));
        g.DesktopProbeActive=true;yield return null;g.DesktopProbeActive=false;
        p.Step(2.4f);var frameB=Capture(viewForAnimation,true,Path.Combine(Output,"idle_"+seed+"_pose_b.png"));
        var first=frameA.GetPixels32();var second=frameB.GetPixels32();int changed=0;
        for(int pixel=0;pixel<first.Length;pixel++)if(!first[pixel].Equals(second[pixel]))changed++;
        CheckIt("articulated_motion_renders_"+seed,changed>100,"Different rendered pixels between two poses: "+changed);
        UnityEngine.Object.DestroyImmediate(frameA);UnityEngine.Object.DestroyImmediate(frameB);
        var live=actor.GetComponentsInChildren<Transform>(true).First(t=>t.name=="SoldierVisual");
        CheckIt("no_live_physics_or_behaviour_"+seed,live.GetComponentsInChildren<Collider>(true).All(c=>!c.enabled)&&live.GetComponentsInChildren<Behaviour>(true).All(b=>!b.enabled),"Only visual renderers and explicit joint rotations are active.");
        CheckIt("idle_root_reference_physics_"+seed,actor.transform.position==root&&actor.ReferencePoint==reference&&col.bounds.center==bounds.center&&col.bounds.size==bounds.size,"Root, body reference and capsule unchanged.");
        if(seed==100)
        {
            var preview=Path.Combine(Output,"idle_preview");Directory.CreateDirectory(preview);
            for(int i=0;i<24;i++)
            {
                g.DesktopProbeActive=true;yield return null;g.DesktopProbeActive=false;
                p.Step(i*.25f);var still=Capture(viewForAnimation,true,Path.Combine(preview,"f"+i.ToString("D2")+".png"));UnityEngine.Object.DestroyImmediate(still);
            }
        }
        g.DesktopProbeActive=true;p.Step(.7f);
        CheckIt("instrument_freezes_visuals_"+seed,Quaternion.Angle(visual.localRotation,rotation)<.0001f&&Vector3.Distance(visual.localScale,scale)<.000001f,"Exact baseline restored while instrument runs.");
        g.LayoutBrowser.SetEvaluationLock(true);g.DesktopProbeActive=false;p.Step(1.3f);
        CheckIt("evaluation_lock_freezes_idle_"+seed,p.IsFrozen&&Quaternion.Angle(visual.localRotation,rotation)<.0001f&&Vector3.Distance(visual.localScale,scale)<.000001f,"Evaluation lock fixes the cosmetic posture too.");
        g.LayoutBrowser.SetEvaluationLock(false);g.DesktopProbeActive=true;
        var view=g.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>();var camPos=view.WorldCamera.transform.position;var camRot=view.WorldCamera.transform.rotation;
        view.ResetShotPresentation();view.SendMessage("LateUpdate");var muzzle=view.MuzzleWorld;
        view.TriggerShotPresentation();view.SendMessage("LateUpdate");
        CheckIt("weapon_cosmetic_kick_"+seed,Vector3.Distance(view.MuzzleWorld,muzzle)>.001f,"Weapon model moves without changing the observation camera.");
        CheckIt("kick_preserves_world_camera_"+seed,view.WorldCamera.transform.position==camPos&&Quaternion.Angle(view.WorldCamera.transform.rotation,camRot)<.0001f&&view.AimErrorDegrees<.05f,"Reticle camera and cosmetic convergence preserved.");
        view.ResetShotPresentation();view.SendMessage("LateUpdate");p.ResetVisuals();
        activity.TargetDoor.SetOpen(false,true);
    }
    static float ColorDistance(Color a,Color b)=>Mathf.Abs(a.r-b.r)+Mathf.Abs(a.g-b.g)+Mathf.Abs(a.b-b.b);
    static Texture2D Capture(CQBDesktopPlayerVisual view,bool overlay,string path)
    {
        var rt=new RenderTexture(1280,720,24);var prior=RenderTexture.active;var cam=view.WorldCamera;var prev=cam.targetTexture;var vp=view.ViewCamera.targetTexture;
        float aspect=cam.aspect;cam.aspect=1280f/720;view.ViewCamera.aspect=1280f/720;cam.targetTexture=rt;cam.Render();
        if(overlay){view.ViewCamera.targetTexture=rt;view.ViewCamera.Render();}
        RenderTexture.active=rt;var im=new Texture2D(1280,720,TextureFormat.RGB24,false);im.ReadPixels(new Rect(0,0,1280,720),0,0);im.Apply();File.WriteAllBytes(path,im.EncodeToPNG());
        cam.targetTexture=prev;cam.aspect=aspect;view.ViewCamera.targetTexture=vp;RenderTexture.active=prior;rt.Release();UnityEngine.Object.DestroyImmediate(rt);return im;
    }
    static void PreviewBody(CQBDesktopPlayerVisual view)
    {
        var body=UnityEngine.Object.Instantiate(view.Body);body.transform.SetPositionAndRotation(new Vector3(500,0,500),Quaternion.identity);body.SetActive(true);
        var go=new GameObject("PlayerBodyPreviewCamera");var c=go.AddComponent<Camera>();c.enabled=false;c.cullingMask=1<<CQBDesktopPlayerVisual.BodyLayer;c.clearFlags=CameraClearFlags.SolidColor;c.backgroundColor=new Color(.08f,.11f,.15f);c.fieldOfView=42;
        c.transform.position=new Vector3(502.3f,1.3f,502.4f);c.transform.LookAt(body.transform.position+Vector3.up*.9f);var rt=new RenderTexture(1000,1000,24);c.targetTexture=rt;c.Render();RenderTexture.active=rt;
        var im=new Texture2D(1000,1000,TextureFormat.RGB24,false);im.ReadPixels(new Rect(0,0,1000,1000),0,0);im.Apply();File.WriteAllBytes(Path.Combine(Output,"player_fullbody.png"),im.EncodeToPNG());c.targetTexture=null;RenderTexture.active=null;rt.Release();UnityEngine.Object.DestroyImmediate(rt);UnityEngine.Object.DestroyImmediate(im);UnityEngine.Object.Destroy(body);UnityEngine.Object.Destroy(go);
    }
}
#endif
