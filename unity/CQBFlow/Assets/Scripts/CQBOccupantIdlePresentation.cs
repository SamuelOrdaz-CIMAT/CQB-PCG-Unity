using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

// Visual joint animation only. No sensing, locomotion, root motion or physics changes.
// C01 always uses the original frozen mesh before preparing or measuring the case.
[DisallowMultipleComponent]
public sealed class CQBOccupantIdlePresentation : MonoBehaviour
{
    public const string Revision="articulated_idle_r5_20261208";
    sealed class Joint
    {public Transform transform;public Quaternion rotation;public float yaw,nod,speed,phase;}
    sealed class Idle
    {
        public CQBSoldierOccupant actor;public Transform visual,source,wrapper;
        public Quaternion rotation;public Vector3 scale;public float phase;
        public readonly List<Joint> joints=new List<Joint>();
    }
    readonly List<Idle> actors=new List<Idle>();
    CQBLevelGenerator generator;
    public bool IsFrozen
    {
        get
        {
            if(generator==null)generator=GetComponent<CQBLevelGenerator>();
            var a=GetComponent<CQBDesktopActivity>();
            return generator==null||generator.DesktopProbeActive
                ||a!=null&&(a.Preparing||a.Running)
                ||generator.LayoutBrowser!=null&&(generator.LayoutBrowser.Busy||generator.LayoutBrowser.EvaluationLocked);
        }
    }
    public int BoundCount=>actors.Count(a=>a.actor!=null&&a.visual!=null);
    public int LiveVisualCount=>actors.Count(a=>a.actor!=null&&a.source!=null&&a.source.gameObject.activeInHierarchy);
    public float MaxJointDeltaDegrees=>actors.SelectMany(a=>a.joints).Where(j=>j.transform!=null)
        .Select(j=>Quaternion.Angle(j.rotation,j.transform.localRotation)).DefaultIfEmpty(0).Max();
    void Awake(){generator=GetComponent<CQBLevelGenerator>();}
    static string Name(Transform t){int i=t.name.LastIndexOf(':');return i>=0?t.name.Substring(i+1):t.name;}
    void Bind()
    {
        actors.RemoveAll(a=>a.actor==null||a.visual==null);
        foreach(var actor in FindObjectsOfType<CQBSoldierOccupant>())
        {
            if(actors.Any(a=>a.actor==actor))continue;
            var visual=actor.transform.Find("FrozenVisual");
            var source=actor.GetComponentsInChildren<Transform>(true).FirstOrDefault(t=>t.name=="SoldierVisual");
            if(visual==null||source==null)continue;
            // FrozenVisual applies the exact floor/height fit to meshes baked in actor-local coordinates.
            // Apply that same fit around the original hierarchy so animated and frozen poses coincide.
            var wrapper=actor.transform.Find("IdlePresentationRig");
            if(wrapper==null){var go=new GameObject("IdlePresentationRig");wrapper=go.transform;wrapper.SetParent(actor.transform,false);}
            wrapper.localPosition=visual.localPosition;wrapper.localRotation=visual.localRotation;wrapper.localScale=visual.localScale;
            if(source.parent!=wrapper)source.SetParent(wrapper,false);
            foreach(var behaviour in source.GetComponentsInChildren<Behaviour>(true))behaviour.enabled=false;
            foreach(var animator in source.GetComponentsInChildren<Animator>(true)){animator.applyRootMotion=false;animator.enabled=false;}
            foreach(var collider in source.GetComponentsInChildren<Collider>(true))collider.enabled=false;
            foreach(var body in source.GetComponentsInChildren<Rigidbody>(true)){body.isKinematic=true;body.detectCollisions=false;}
            foreach(var particles in source.GetComponentsInChildren<ParticleSystem>(true))particles.Stop(true,ParticleSystemStopBehavior.StopEmittingAndClear);
            foreach(var skin in source.GetComponentsInChildren<SkinnedMeshRenderer>(true)){skin.enabled=true;skin.updateWhenOffscreen=true;}
            var idle=new Idle{actor=actor,visual=visual,source=source,wrapper=wrapper,rotation=visual.localRotation,scale=visual.localScale,phase=actor.occupantId=="A"?0:1.7f};
            foreach(var t in source.GetComponentsInChildren<Transform>(true))
            {
                string n=Name(t);float yaw=0,nod=0,speed=.65f,phase=0;
                switch(n)
                {
                    case "Spine":yaw=5.0f;nod=1.1f;speed=.38f;break;
                    case "Spine1":yaw=1.8f;nod=1.5f;speed=1.55f;break;
                    case "Neck":yaw=16f;nod=3.5f;break;
                    case "Head":yaw=7f;nod=1.7f;phase=.3f;break;
                    case "LeftArm":yaw=2f;nod=3.5f;speed=.85f;phase=.8f;break;
                    case "RightArm":yaw=1.8f;nod=3f;speed=.85f;phase=.8f;break;
                    case "LeftForeArm":nod=1.4f;speed=.85f;phase=.8f;break;
                    case "RightForeArm":nod=1.2f;speed=.85f;phase=.8f;break;
                    // Procedural portable figure: independently articulated head, torso and arms.
                    case "Torso":yaw=4f;nod=1f;speed=.38f;break;
                    case "Arm":yaw=1.5f;nod=2.5f;speed=.85f;phase=.8f;break;
                }
                if(yaw!=0||nod!=0)idle.joints.Add(new Joint{transform=t,rotation=t.localRotation,yaw=yaw,nod=nod,speed=speed,phase=phase});
            }
            source.gameObject.SetActive(false);actors.Add(idle);
        }
    }
    public void ResetVisuals()
    {
        foreach(var a in actors)
        {
            foreach(var j in a.joints)if(j.transform!=null)j.transform.localRotation=j.rotation;
            if(a.source!=null)a.source.gameObject.SetActive(false);
            if(a.visual!=null){a.visual.localRotation=a.rotation;a.visual.localScale=a.scale;a.visual.gameObject.SetActive(true);}
        }
    }
    public void Step(float seconds)
    {
        Bind();if(IsFrozen){ResetVisuals();return;}
        foreach(var a in actors)
        {
            if(a.source==null||a.actor==null)continue;
            a.source.gameObject.SetActive(true);a.visual.gameObject.SetActive(false);
            foreach(var j in a.joints)
            {
                if(j.transform==null||j.transform.parent==null)continue;
                float phase=seconds*j.speed+a.phase+j.phase;
                var up=j.transform.parent.InverseTransformDirection(a.actor.transform.up);
                var right=j.transform.parent.InverseTransformDirection(a.actor.transform.right);
                j.transform.localRotation=Quaternion.AngleAxis(j.yaw*Mathf.Sin(phase),up)
                    *Quaternion.AngleAxis(j.nod*Mathf.Sin(phase*1.23f+.4f),right)*j.rotation;
            }
        }
    }
    void LateUpdate(){Step(Time.unscaledTime);}
    void OnDisable(){ResetVisuals();}
    void OnDestroy(){ResetVisuals();}
}
