using UnityEngine;

// Cosmetic desktop player representation. No movement, damage, shooting or physics.
// The existing rig remains the sole owner of locomotion and interaction.
[DisallowMultipleComponent]
public sealed class CQBDesktopPlayerVisual : MonoBehaviour
{
    public const string Revision="desktop_green_player_aim_alignment_20261208";
    public const int BodyLayer=30, ViewLayer=31;
    public Camera WorldCamera {get;private set;}
    public Camera ViewCamera {get;private set;}
    public GameObject Body {get;private set;}
    public GameObject FirstPerson {get;private set;}
    public Vector3 ViewOffset=new Vector3(.18f,-1.60f,.10f);
    // Visual convergence distance only: no projectile or gameplay aiming model.
    public float VisualAimDistance=8f;
    [System.Serializable] public class AimAnchors
    {public Vector3 grip,muzzle,barrelForward,barrelUp;}
    public bool AimAnchorsReady=>anchors!=null;
    public Vector3 MuzzleWorld=>FirstPerson.transform.TransformPoint(anchors.muzzle);
    public Vector3 BarrelForwardWorld=>FirstPerson.transform.TransformDirection(anchors.barrelForward).normalized;
    public Vector3 VisualAimTargetWorld=>WorldCamera.transform.TransformPoint(Vector3.forward*VisualAimDistance);
    public float AimErrorDegrees=>Vector3.Angle(BarrelForwardWorld,VisualAimTargetWorld-MuzzleWorld);
    AimAnchors anchors;
    Vector3 currentOffset;
    float shotKickUntil;
    public void TriggerShotPresentation(){shotKickUntil=Time.unscaledTime+.16f;}
    public void ResetShotPresentation(){shotKickUntil=0;}
    int priorMask;
    bool initialized;

    public static CQBDesktopPlayerVisual Attach(Transform rig,Camera camera)
    {
        var component=rig.GetComponent<CQBDesktopPlayerVisual>();
        if(component==null)component=rig.gameObject.AddComponent<CQBDesktopPlayerVisual>();
        component.Initialize(camera);return component;
    }
    void Initialize(Camera camera)
    {
        if(initialized)return;
        var body=Resources.Load<GameObject>("CQBPlayerVisual/Body");
        var view=Resources.Load<GameObject>("CQBPlayerVisual/FirstPerson");
        if(body==null||view==null){Debug.LogWarning("[CQB_PLAYER_VISUAL] Faltan los recursos visuales; se conserva el controlador de escritorio.");return;}
        WorldCamera=camera;priorMask=camera.cullingMask;
        Body=Instantiate(body,transform,false);Body.name="PlayerGreenBody";Layer(Body,BodyLayer);
        FirstPerson=Instantiate(view,camera.transform,false);FirstPerson.name="PlayerGreenHandsAndPistol";
        FirstPerson.transform.localPosition=ViewOffset;FirstPerson.transform.localRotation=Quaternion.identity;Layer(FirstPerson,ViewLayer);
        var data=Resources.Load<TextAsset>("CQBPlayerVisual/AimAnchors");
        if(data!=null)anchors=JsonUtility.FromJson<AimAnchors>(data.text);
        currentOffset=ViewOffset;ApplyAimPose(currentOffset);
        camera.cullingMask &= ~((1<<BodyLayer)|(1<<ViewLayer));
        var go=new GameObject("PlayerViewModelCamera");go.transform.SetParent(camera.transform,false);
        ViewCamera=go.AddComponent<Camera>();ViewCamera.CopyFrom(camera);ViewCamera.targetTexture=null;
        ViewCamera.clearFlags=CameraClearFlags.Depth;ViewCamera.cullingMask=1<<ViewLayer;
        ViewCamera.fieldOfView=55;ViewCamera.nearClipPlane=.02f;ViewCamera.farClipPlane=4f;
        ViewCamera.depth=camera.depth+1;ViewCamera.useOcclusionCulling=false;ViewCamera.allowHDR=false;
        initialized=true;
        Debug.Log("[CQB_PLAYER_VISUAL] Soldado verde y M1911 visuales; locomoción, cápsula y cámara de evaluación conservadas.");
    }
    static void Layer(GameObject root,int layer)
    {foreach(var t in root.GetComponentsInChildren<Transform>(true))t.gameObject.layer=layer;}
    void ApplyAimPose(Vector3 offset)
    {
        if(anchors==null){FirstPerson.transform.localPosition=offset;return;}
        // Rotate the complete arms/weapon model about its hand grip, not its feet.
        // The original FirePoint supplies the actual barrel frame; the old model's
        // forward axis alone does not describe the direction of the pistol.
        Vector3 grip=offset+anchors.grip,target=Vector3.forward*Mathf.Max(1f,VisualAimDistance);
        Quaternion frame=Quaternion.LookRotation(anchors.barrelForward,anchors.barrelUp);
        Quaternion pose=Quaternion.identity;
        for(int i=0;i<8;i++)
        {
            Vector3 muzzle=grip+pose*(anchors.muzzle-anchors.grip);
            pose=Quaternion.LookRotation((target-muzzle).normalized,Vector3.up)*Quaternion.Inverse(frame);
        }
        FirstPerson.transform.localRotation=pose;
        FirstPerson.transform.localPosition=grip-pose*anchors.grip;
    }
    void LateUpdate()
    {
        if(!initialized||WorldCamera==null||FirstPerson==null)return;
        // Lower the cosmetic model near a wall/door instead of pushing its art through it.
        float distance=.75f;
        foreach(var hit in Physics.RaycastAll(WorldCamera.transform.position,WorldCamera.transform.forward,.75f,~0,QueryTriggerInteraction.Ignore))
            if(hit.collider.GetComponentInParent<CharacterController>()==null)distance=Mathf.Min(distance,hit.distance);
        float lower=1-Mathf.InverseLerp(.20f,.65f,distance);
        var target=ViewOffset+new Vector3(0,-.24f*lower,-.06f*lower);
        currentOffset=Vector3.Lerp(currentOffset,target,1-Mathf.Exp(-14f*Time.deltaTime));
        float kick=Mathf.Clamp01((shotKickUntil-Time.unscaledTime)/.16f);
        // Cosmetic displacement only. World camera, reticle, body and physics are unchanged.
        ApplyAimPose(currentOffset+new Vector3(0,.008f*kick,-.028f*kick));
    }
    void OnDestroy()
    {
        if(WorldCamera!=null&&initialized)WorldCamera.cullingMask=priorMask;
        if(FirstPerson!=null)Destroy(FirstPerson);
        if(ViewCamera!=null)Destroy(ViewCamera.gameObject);
    }
}
