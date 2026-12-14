using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

// A bounded functional demonstration. Preparation is not approval of CQB suitability.
public sealed class CQBDesktopActivity : MonoBehaviour
{
    [Serializable] public class Condition
    { public string id,point,occupant; public Vector3 playerPosition; public bool doorOpen,expectedVisible; }
    [Serializable] public class Configuration
    {
        public string caseId="C01",revision="desktop_r5_wider_placement_20261212",inputSha256,mapId,doorId;
        public string navigationAid="Observer P1/P2 and live occupant A/B map positions. No expected-visibility answer is shown.";
        public long seed;
        public float zoneRadius=.30f,aimToleranceDegrees=8f,referenceHeight=1.55f;
        public string selection="Technical candidate, not an advisor-approved case. First usable door in ID order; r4 candidates, then the fixed r5 grid.";
        public Vector3 occupantA,occupantB;
        public Condition[] conditions;
    }
    [Serializable] public class Observation
    {
        public string condition,occupant,utc,classification,firstCollider,image;
        public Vector3 playerPosition,cameraPosition,cameraEuler,reference;
        public bool expectedVisible,reportedVisible,rayVisible,inField,doorOpen,matched;
        public float zoneDistance,aimDegrees;
    }
    [Serializable] public class Event
    {public string utc,action,detail;public Vector3 position,cameraEuler;public bool doorOpen,positionAvailable,cameraAvailable,doorAvailable;}
    [Serializable] class PreparationRecord
    {public string utc,inputSha256,mapId,status;public bool prepared;public Configuration configuration;}
    [Serializable] public class Session
    {
        // Availability flags apply to schema 2; absent transforms are not measured zeros.
        public int eventSchemaVersion=2;
        public string id,startedUtc,endedUtc,executionSource,status,scope;
        public Configuration configuration;
        public bool sequenceComplete,technicalAnswersMatch;
        public string renderedImageReview="pending",routeReview="pending",pertinenceReview="pending";
        public List<Observation> observations=new List<Observation>();
        public List<Event> events=new List<Event>();
    }
    public Configuration Config {get;private set;}
    public Session Current {get;private set;}
    public string Folder {get;private set;}
    public string Status {get;private set;}="Caso de escritorio por preparar (F6).";
    public bool Preparing {get;private set;}
    public bool Running {get;private set;}
    public bool PanelVisible=true;
    public int Step => Current!=null?Current.observations.Count:0;
    public Condition ActiveCondition => Running&&Config!=null&&Step<Config.conditions.Length?Config.conditions[Step]:null;
    public bool PreparedForActiveInput => IdentityMatches()&&OccupantPositionsMatch();
    public sealed class StepGuide
    {
        public string instruction,orientation;
        public float distance;
        public bool pointReady,doorReady,aimReady;
        public bool Ready => pointReady&&doorReady&&aimReady;
    }
    public CQBDoorInteractable TargetDoor {get;private set;}
    CQBLevelGenerator generator;
    CQBLayoutBrowser browser;
    new Camera camera;
    float nextSample;
    bool lastDoor,priorLock;
    [NonSerialized] GUIStyle label,button,activityHeading,activitySection,activityValue,activityHint;
    Vector2 activityScroll;
    void Awake(){generator=GetComponent<CQBLevelGenerator>();}
    CQBSoldierOccupant Actor(string id) => CQBNavigationMap.OccupantsForMap(generator.CurrentLevelData,generator.OfflineFixtureSha256,false).FirstOrDefault(a=>a.occupantId==id);
    bool IdentityMatches()=>Config!=null&&generator!=null&&browser!=null&&browser.Active!=null&&browser.Active.hash==Config.inputSha256&&generator.OfflineFixtureSha256==Config.inputSha256;
    bool OccupantPositionsMatch()
    {
        if(Config==null||generator==null||generator.CurrentLevelData==null)return false;
        var a=Actor("A");var b=Actor("B");
        return a!=null&&b!=null&&Vector3.Distance(a.transform.position,Config.occupantA)<=.01f&&Vector3.Distance(b.transform.position,Config.occupantB)<=.01f;
    }
    public Configuration NavigationConfiguration(string mapId,string hash)
    {return PreparedForActiveInput&&!browser.Busy&&Config.mapId==mapId&&Config.inputSha256==hash?Config:null;}
    public StepGuide GetStepGuide()
    {
        var guide=new StepGuide{instruction="Prepara e inicia la actividad en F9.",orientation="Sin referencia disponible"};
        var c=ActiveCondition;
        if(c==null||!IdentityMatches()||generator.DesktopPlayer==null||camera==null||TargetDoor==null)return guide;
        var actor=Actor(c.occupant);if(actor==null)return guide;
        var p=generator.DesktopPlayer.position;
        guide.distance=Vector2.Distance(new Vector2(p.x,p.z),new Vector2(c.playerPosition.x,c.playerPosition.z));
        guide.pointReady=guide.distance<=Config.zoneRadius&&Mathf.Abs(p.y-c.playerPosition.y)<=.12f;
        guide.doorReady=!TargetDoor.IsAnimating&&TargetDoor.IsOpen==c.doorOpen;
        Vector3 delta=actor.ReferencePoint-camera.transform.position;
        var projected=camera.WorldToViewportPoint(actor.ReferencePoint);
        guide.aimReady=Vector3.Angle(camera.transform.forward,delta)<=Config.aimToleranceDegrees&&projected.z>0&&projected.x>=0&&projected.x<=1&&projected.y>=0&&projected.y<=1;
        float yaw=Vector3.SignedAngle(Vector3.ProjectOnPlane(camera.transform.forward,Vector3.up),Vector3.ProjectOnPlane(delta,Vector3.up),Vector3.up);
        guide.orientation=guide.aimReady?"Orientación lista":Mathf.Abs(yaw)>Config.aimToleranceDegrees?(yaw>0?"Gira a la derecha":"Gira a la izquierda"):projected.y>.5f?"Sube la mira":"Baja la mira";
        if(!guide.doorReady)guide.instruction=TargetDoor.IsAnimating?"Espera a que la puerta D deje de moverse.":(c.doorOpen?"Abre":"Cierra")+" la puerta D con E; después vuelve a "+c.point+". Ubícala en el mapa F4.";
        else if(!guide.pointReady)guide.instruction="Colócate tú en "+c.point+" (F4). Es tu punto de observación, no la posición del ocupante. Faltan "+guide.distance.ToString("0.0")+" m en línea recta.";
        else if(!guide.aimReady)guide.instruction=guide.orientation+" hacia la referencia de "+c.occupant+" (altura del pecho). Usa botón derecho + ratón.";
        else guide.instruction="Observa la referencia de "+c.occupant+" y responde Y si la ves o U si no la ves.";
        return guide;
    }
    void Update()
    {
        browser=generator.LayoutBrowser;
        bool readingHelp=GetComponent<CQBDesktopInterface>()?.BlocksNavigation==true;
        if(!readingHelp&&Input.GetKeyDown(KeyCode.F6)&&!Running&&!Preparing)StartCoroutine(Prepare());
        if(!readingHelp&&Input.GetKeyDown(KeyCode.F7)&&Config!=null&&!Running&&!Preparing)Begin("desktop_keyboard");
        if(Input.GetKeyDown(KeyCode.F8)&&Config!=null&&!Preparing)ResetCase("keyboard_reset");
        if(!Running)return;
        if(!IdentityMatches()||browser.Busy||TargetDoor==null||Actor("A")==null||Actor("B")==null
            ||Vector3.Distance(Actor("A").transform.position,Config.occupantA)>.01f||Vector3.Distance(Actor("B").transform.position,Config.occupantB)>.01f)
        {Abort("Active scene or input changed during the case.");return;}
        if(TargetDoor.IsOpen!=lastDoor&&!TargetDoor.IsAnimating)
        {lastDoor=TargetDoor.IsOpen;Record("door_state",lastDoor?"open":"closed");}
        if(Time.realtimeSinceStartup>=nextSample){Record("pose","sample_4Hz");nextSample=Time.realtimeSinceStartup+.25f;}
        if(!readingHelp&&Input.GetKeyDown(KeyCode.Y))Respond(true);
        if(!readingHelp&&Input.GetKeyDown(KeyCode.U))Respond(false);
    }
    public IEnumerator Prepare()
    {
        GetComponent<CQBTargetPractice>()?.EndPractice("case_prepare");
        browser=generator.LayoutBrowser;
        if(Preparing||Running||browser==null||browser.Busy||browser.Active==null){Status="Espera a que termine la carga.";yield break;}
        Preparing=true;generator.DesktopProbeActive=true;browser.CollapseControls();
        Config=null;TargetDoor=null;camera=generator.DesktopPlayer.GetComponentInChildren<Camera>();
        Vector3 previous=generator.DesktopPlayer.position;Quaternion rotation=camera.transform.rotation;
        var doors=FindObjectsOfType<CQBDoorInteractable>().OrderBy(d=>d.doorId).ToArray();
        bool[] open=doors.Select(d=>d.IsOpen).ToArray();
        string preparation=Path.Combine(browser.StorageDirectory,"ActivityPreparations",Guid.NewGuid().ToString("N"));Directory.CreateDirectory(preparation);
        File.Copy(browser.Active.path,Path.Combine(preparation,"entrada.json"));
        try
        {
            var a=Actor("A");var b=Actor("B");
            if(a==null||b==null){Status="El caso requiere ocupantes A y B del mismo JSON.";yield break;}
            foreach(var d in doors)d.SetOpen(false,true);
            Physics.SyncTransforms();
            var data=generator.CurrentLevelData;
            foreach(var door in doors)
            {
                var raw=data.doors.FirstOrDefault(d=>d.id==door.doorId);
                if(raw==null)continue;
                Vector3 center=new Vector3(raw.x,previous.y,raw.y);
                var away=center-a.transform.position;away.y=0;if(away.sqrMagnitude<.1f)continue;away.Normalize();
                foreach(var candidate in ObserverCandidates())
                {
                    float distance=candidate.y;
                    var p=center+(Quaternion.Euler(0,candidate.x,0)*away)*distance;p.y=previous.y;
                    if(!Free(p))continue;
                    Pose(p,a.ReferencePoint);Physics.SyncTransforms();
                    string blocked;bool closed=Visible(a,out blocked);
                    bool crosses=DoorOpeningIntersection(camera.transform.position,a.ReferencePoint,raw);
                    if(closed||!crosses||!blocked.Contains(door.gameObject.name))continue;
                    door.SetOpen(true,true);Physics.SyncTransforms();
                    string hit;bool opened=Visible(a,out hit);
                    door.SetOpen(false,true);Physics.SyncTransforms();
                    if(!opened)continue;
                    Vector3 p2=Vector3.zero;bool found=false;
                    foreach(var offset in ControlOffsets())
                    {
                        var q=b.transform.position+offset;q.y=previous.y;if(!Free(q))continue;
                        Pose(q,b.ReferencePoint);Physics.SyncTransforms();string collider;
                        bool controlClosed=Visible(b,out collider);
                        door.SetOpen(true,true);Physics.SyncTransforms();bool controlOpen=Visible(b,out collider);
                        door.SetOpen(false,true);Physics.SyncTransforms();
                        if(controlClosed&&controlOpen){p2=q;found=true;break;}
                    }
                    if(!found)continue;
                    TargetDoor=door;
                    Config=new Configuration{inputSha256=browser.Active.hash,mapId=browser.Active.mapId,seed=browser.Active.seed,doorId=door.doorId,
                        occupantA=a.transform.position,occupantB=b.transform.position,conditions=new[]{
                        new Condition{id="V1",point="P1",occupant="A",playerPosition=p,doorOpen=false,expectedVisible=false},
                        new Condition{id="V2",point="P1",occupant="A",playerPosition=p,doorOpen=true,expectedVisible=true},
                        new Condition{id="V4",point="P2",occupant="B",playerPosition=p2,doorOpen=true,expectedVisible=true},
                        new Condition{id="V3",point="P2",occupant="B",playerPosition=p2,doorOpen=false,expectedVisible=true}}};
                    break;
                }
                if(Config!=null)break;
            }
            if(Config==null){Status="La búsqueda configurada no encontró las condiciones. Conserva el resultado; no demuestra que sean imposibles en este plano.";yield break;}
            File.WriteAllText(Path.Combine(preparation,"configuration.json"),JsonUtility.ToJson(Config,true));
            Status="Candidato preparado. F7 inicia las comprobaciones del caso C01; no es una certificación táctica.";
        }
        finally
        {
            File.WriteAllText(Path.Combine(preparation,"preparation.json"),JsonUtility.ToJson(new PreparationRecord{utc=DateTime.UtcNow.ToString("o"),inputSha256=browser.Active.hash,mapId=browser.Active.mapId,status=Status,prepared=Config!=null,configuration=Config},true));
            for(int i=0;i<doors.Length;i++)if(doors[i]!=null)doors[i].SetOpen(open[i],true);
            Pose(previous,previous+rotation*Vector3.forward*3+Vector3.up*1.65f);
            camera.transform.rotation=rotation;
            Preparing=false;generator.DesktopProbeActive=false;
        }
    }
    // Revision r5 (C01-R2): the r4 candidates are tried first, so every case r4 prepared keeps its positions.
    // Then a wider grid: 0.60-3.00 m beyond the door, up to 40 degrees off the A-door line, and control
    // positions for B at 1.0-3.0 m in eight directions. The grid is fixed and shared by all methods.
    static readonly float[] R4Distances={.85f,1.15f,1.45f};
    static readonly float[] R5Angles={0f,-10f,10f,-20f,20f,-30f,30f,-40f,40f};
    static readonly float[] R5ControlRadii={1.0f,1.3f,1.6f,2.0f,2.5f,3.0f};
    public static IEnumerable<Vector2> ObserverCandidates()
    {
        foreach(float d in R4Distances)yield return new Vector2(0f,d);
        foreach(float angle in R5Angles)for(int i=0;i<17;i++)yield return new Vector2(angle,.6f+.15f*i);
    }
    public static IEnumerable<Vector3> ControlOffsets()
    {
        yield return new Vector3(1.6f,0,0);yield return new Vector3(-1.6f,0,0);yield return new Vector3(0,0,1.6f);yield return new Vector3(0,0,-1.6f);
        foreach(float r in R5ControlRadii)for(int k=0;k<8;k++)yield return new Vector3(Mathf.Cos(k*Mathf.PI/4)*r,0,Mathf.Sin(k*Mathf.PI/4)*r);
    }
    // Analytic segment-plane/door-width check from exported geometry, separate from Physics raycast.
    public static bool DoorOpeningIntersection(Vector3 origin,Vector3 target,CQBDoor door)
    {
        bool horizontal=door.axis=="x"||door.wall=="top"||door.wall=="bottom"||door.wall=="N"||door.wall=="S";
        float from=horizontal?origin.z:origin.x,to=horizontal?target.z:target.x,plane=horizontal?door.y:door.x;
        if(Mathf.Abs(to-from)<.00001f)return false;
        float t=(plane-from)/(to-from);if(t<=0||t>=1)return false;
        Vector3 crossing=Vector3.Lerp(origin,target,t);
        float lateral=horizontal?crossing.x-door.x:crossing.z-door.y;
        return Mathf.Abs(lateral)<door.width*.5f-.03f&&crossing.y>.15f&&crossing.y<door.height-.03f;
    }
    bool Free(Vector3 p)
    {
        var data=generator.CurrentLevelData;
        bool floor=data.rooms.Any(r=>p.x>r.x+.32f&&p.x<r.x+r.w-.32f&&p.z>r.y+.32f&&p.z<r.y+r.h-.32f)
            ||data.corridors.Any(c=>p.x>c.x+.32f&&p.x<c.x+c.w-.32f&&p.z>c.y+.32f&&p.z<c.y+c.h-.32f);
        if(!floor)return false;
        return !Physics.OverlapCapsule(p+Vector3.up*.35f,p+Vector3.up*1.45f,.28f,~0,QueryTriggerInteraction.Ignore)
            .Any(c=>c.GetComponentInParent<CharacterController>()==null);
    }
    public void Pose(Vector3 position,Vector3 reference)
    {
        if(camera==null)camera=generator.DesktopPlayer.GetComponentInChildren<Camera>();
        var controller=generator.DesktopPlayer.GetComponent<CharacterController>();controller.enabled=false;
        generator.DesktopPlayer.position=position;controller.enabled=true;
        Vector3 direction=reference-camera.transform.position;
        float yaw=Quaternion.LookRotation(direction).eulerAngles.y;
        generator.SetDesktopView(yaw,-Mathf.Asin(direction.normalized.y)*Mathf.Rad2Deg);
    }
    public bool Visible(CQBSoldierOccupant actor,out string firstCollider)
    {
        firstCollider="none";Vector3 delta=actor.ReferencePoint-camera.transform.position;
        foreach(var hit in Physics.RaycastAll(camera.transform.position,delta.normalized,delta.magnitude+.02f,~0,QueryTriggerInteraction.Ignore).OrderBy(h=>h.distance))
        {
            if(hit.collider.GetComponentInParent<CharacterController>()!=null)continue;
            firstCollider=hit.collider.transform.parent!=null?hit.collider.transform.parent.name+"/"+hit.collider.name:hit.collider.name;
            return hit.collider.GetComponentInParent<CQBSoldierOccupant>()==actor;
        }
        return false;
    }
    public bool Begin(string source)
    {
        GetComponent<CQBTargetPractice>()?.EndPractice("case_begin");
        browser=generator.LayoutBrowser;
        if(Running||Preparing||!PreparedForActiveInput||browser.Busy){Status="Prepara de nuevo el caso: deben coincidir el JSON y las posiciones actuales de A/B.";return false;}
        foreach(var door in FindObjectsOfType<CQBDoorInteractable>())door.SetOpen(false,true);
        Actor("A").Initialize("A",Actor("A").roomId,Config.mapId,Config.inputSha256);
        Actor("B").Initialize("B",Actor("B").roomId,Config.mapId,Config.inputSha256);
        priorLock=browser.EvaluationLocked;browser.SetEvaluationLock(true);browser.CollapseControls();
        Folder=Path.Combine(browser.StorageDirectory,"ActivitySessions",Guid.NewGuid().ToString("N"));Directory.CreateDirectory(Folder);
        File.Copy(browser.Active.path,Path.Combine(Folder,"entrada.json"));
        Current=new Session{id=Path.GetFileName(Folder),startedUtc=DateTime.UtcNow.ToString("o"),executionSource=source,status="running",configuration=JsonUtility.FromJson<Configuration>(JsonUtility.ToJson(Config)),
            scope="Functional desktop case; image/route/pertinence review required. No human performance, VR or universal CQB validation."};
        Pose(Config.conditions[0].playerPosition,Actor("A").ReferencePoint);
        Running=true;lastDoor=false;nextSample=0;activityScroll=Vector2.zero;Record("start","P1 placement is initialization, not a walked route.");
        Status="V1: P1, puerta cerrada. Y visible / U no visible. Mira al ocupante de referencia.";Save();return true;
    }
    public bool Respond(bool reportedVisible)
    {
        if(!Running||!IdentityMatches()||Step>=Config.conditions.Length)return false;
        var c=Config.conditions[Step];var actor=Actor(c.occupant);string collider;
        var guide=GetStepGuide();
        if(!guide.Ready)
        {Status="No evaluable: "+guide.instruction;Record("response_rejected",Status);return false;}
        bool ray=Visible(actor,out collider);var projected=camera.WorldToViewportPoint(actor.ReferencePoint);
        bool inField=projected.z>0&&projected.x>=0&&projected.x<=1&&projected.y>=0&&projected.y<=1;
        float distance=Vector2.Distance(new Vector2(generator.DesktopPlayer.position.x,generator.DesktopPlayer.position.z),new Vector2(c.playerPosition.x,c.playerPosition.z));
        float aim=Vector3.Angle(camera.transform.forward,actor.ReferencePoint-camera.transform.position);
        string image=c.id+".png";
        var o=new Observation{condition=c.id,occupant=c.occupant,utc=DateTime.UtcNow.ToString("o"),classification=ray?"reference_visible":"reference_occluded",
            playerPosition=generator.DesktopPlayer.position,cameraPosition=camera.transform.position,cameraEuler=camera.transform.eulerAngles,reference=actor.ReferencePoint,
            expectedVisible=c.expectedVisible,reportedVisible=reportedVisible,rayVisible=ray,inField=inField,doorOpen=TargetDoor.IsOpen,firstCollider=collider,
            zoneDistance=distance,aimDegrees=aim,image=image,matched=reportedVisible==c.expectedVisible&&ray==c.expectedVisible};
        Capture(Path.Combine(Folder,image));Current.observations.Add(o);activityScroll=Vector2.zero;
        if(reportedVisible&&ray)actor.ConfirmObservation();Record("observation",JsonUtility.ToJson(o));Save();
        if(Step==Config.conditions.Length)Finish();
        else{var next=Config.conditions[Step];Status=next.id+": "+next.point+", ocupante "+next.occupant+", puerta "+(next.doorOpen?"abierta":"cerrada")+". Y / U.";}
        return true;
    }
    void Finish()
    {
        Current.sequenceComplete=true;Current.technicalAnswersMatch=Current.observations.All(o=>o.matched);
        Current.status=Current.technicalAnswersMatch?"sequence_complete_review_pending":"sequence_complete_discrepancy";
        Current.endedUtc=DateTime.UtcNow.ToString("o");Record("end",Current.status);Running=false;browser.SetEvaluationLock(priorLock);Save();
        Status="Secuencia guardada. Revisar imágenes, recorrido y pertinencia antes del dictamen. F8 reinicia.";
    }
    public void Abort(string reason)
    {
        if(!Running)return;Current.status="interrupted";Current.endedUtc=DateTime.UtcNow.ToString("o");Record("interruption",reason);
        Running=false;if(browser!=null&&!browser.Busy)browser.SetEvaluationLock(priorLock);Save();Status="Sesión interrumpida y conservada: "+reason;
    }
    public void ResetCase(string reason)
    {
        GetComponent<CQBTargetPractice>()?.EndPractice("case_reset");
        if(Running)Abort(reason);
        if(!IdentityMatches()){Status="El JSON cambió. Prepara otro caso.";return;}
        foreach(var door in FindObjectsOfType<CQBDoorInteractable>())door.SetOpen(false,true);
        foreach(var id in new[]{"A","B"}){var a=Actor(id);if(a!=null){a.transform.position=id=="A"?Config.occupantA:Config.occupantB;a.Initialize(id,a.roomId,Config.mapId,Config.inputSha256);}}
        Pose(Config.conditions[0].playerPosition,Actor("A").ReferencePoint);Physics.SyncTransforms();
        if(Current!=null){Record("reset",reason);Save();}Status="Estado inicial restaurado; la sesión anterior se conserva. F7 inicia otra.";
    }
    void OnDisable(){if(Running)Abort("component_disabled_or_play_stopped");}
    void Record(string action,string detail)
    {
        if(Current==null)return;
        // OnDisable may run after the rig or generator has already been destroyed.
        var player=generator!=null?generator.DesktopPlayer:null;
        bool hasPlayer=player!=null,hasCamera=camera!=null,hasDoor=TargetDoor!=null;
        Current.events.Add(new Event{utc=DateTime.UtcNow.ToString("o"),action=action,detail=detail,
            positionAvailable=hasPlayer,cameraAvailable=hasCamera,doorAvailable=hasDoor,
            position=hasPlayer?player.position:Vector3.zero,
            cameraEuler=hasCamera?camera.transform.eulerAngles:Vector3.zero,doorOpen=hasDoor&&TargetDoor.IsOpen});
        Save();
    }
    void Save(){if(Current!=null&&Folder!=null)File.WriteAllText(Path.Combine(Folder,"session.json"),JsonUtility.ToJson(Current,true));}
    void Capture(string path)
    {
        // Same camera projection/aspect as the live view; no UI overlay or changed FOV.
        int w=Mathf.Max(64,camera.pixelWidth),h=Mathf.Max(64,camera.pixelHeight);var rt=new RenderTexture(w,h,24);
        var previous=camera.targetTexture;var active=RenderTexture.active;Texture2D image=null;
        try{camera.targetTexture=rt;camera.Render();RenderTexture.active=rt;image=new Texture2D(w,h,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,w,h),0,0);image.Apply();File.WriteAllBytes(path,image.EncodeToPNG());}
        finally{camera.targetTexture=previous;RenderTexture.active=active;rt.Release();Destroy(rt);if(image!=null)Destroy(image);}
    }
    void EnsureActivityStyles()
    {
        if(label!=null&&label.fontSize==16&&label.normal.textColor.r>.9f&&activityHeading!=null&&activityHeading.fontSize==21&&activitySection!=null&&activityValue!=null&&activityHint!=null)return;
        label=new GUIStyle(GUI.skin.label){fontSize=16,wordWrap=true,padding=new RectOffset(0,0,2,2)};
        label.normal.textColor=new Color32(238,244,250,255);
        activityHeading=new GUIStyle(label){fontSize=21,fontStyle=FontStyle.Bold};
        activitySection=new GUIStyle(label){fontSize=13,fontStyle=FontStyle.Bold};
        activitySection.normal.textColor=new Color32(171,194,211,255);
        activityValue=new GUIStyle(label){fontSize=18,fontStyle=FontStyle.Bold};
        activityValue.normal.textColor=new Color32(104,230,240,255);
        activityHint=new GUIStyle(label){fontSize=13};
        activityHint.normal.textColor=new Color32(195,210,224,255);
        button=new GUIStyle(GUI.skin.button){fontSize=16,fontStyle=FontStyle.Bold,wordWrap=true,padding=new RectOffset(10,10,7,7)};
        button.normal.textColor=button.hover.textColor=button.active.textColor=button.focused.textColor=Color.white;
    }
    void OnGUI()
    {
        if(!PanelVisible||generator==null||browser==null)return;
        var desktopInterface=GetComponent<CQBDesktopInterface>();
        if(desktopInterface!=null&&!desktopInterface.DrawActivity)return;
        EnsureActivityStyles();
        var matrix=GUI.matrix;int depth=GUI.depth;bool enabled=GUI.enabled;
        var color=GUI.color;var contentColor=GUI.contentColor;var backgroundColor=GUI.backgroundColor;
        GUI.depth=-30;GUI.enabled=true;GUI.color=GUI.contentColor=Color.white;
        // This reading panel must not inherit the 0.8 downscale used by compact controls.
        float scale=Mathf.Clamp(CQBDesktopInterface.InterfaceScale,1f,1.6f);
        GUI.matrix=matrix*Matrix4x4.Scale(new Vector3(scale,scale,1));
        float width=Mathf.Min(520,Screen.width/scale-32),height=Mathf.Min(570,Screen.height/scale-70),x=16,y=16;
        try
        {
            GUI.color=new Color32(15,27,41,255);GUI.DrawTexture(new Rect(x,y,width,height),Texture2D.whiteTexture);
            GUI.color=Color.white;
            GUI.Label(new Rect(x+20,y+12,width-132,32),"Actividad C01",activityHeading);
            Condition condition=Config!=null&&Config.conditions!=null&&Config.conditions.Length>0
                ?Config.conditions[Running?Mathf.Min(Step,Config.conditions.Length-1):0]:null;
            GUI.Label(new Rect(x+20,y+47,width-40,22),Running&&condition!=null?"Paso "+(Step+1)+" de "+Config.conditions.Length+" · "+condition.id+" · Ocupante "+condition.occupant:"Estado y controles",activitySection);
            if(GUI.Button(new Rect(x+width-104,y+13,84,36),"Cerrar",button))
            {if(desktopInterface!=null)desktopInterface.ClosePanels();else PanelVisible=false;GUIUtility.ExitGUI();}
            GUI.color=new Color32(62,86,108,255);GUI.DrawTexture(new Rect(x+20,y+78,width-40,1),Texture2D.whiteTexture);GUI.color=Color.white;
            GUILayout.BeginArea(new Rect(x+20,y+91,width-40,Mathf.Max(20,height-199)));
            activityScroll=GUILayout.BeginScrollView(activityScroll,false,false);
            GUILayout.BeginVertical(GUILayout.Width(width-86));
            if(Running&&condition!=null)
            {
                var guide=GetStepGuide();
                GUILayout.Label("AHORA",activitySection);
                GUILayout.Label(guide.instruction,label);GUILayout.Space(12);
                GUILayout.Label((guide.pointReady?"Listo":"Pendiente")+" · Estar en "+condition.point+"   |   "+(guide.doorReady?"Listo":"Pendiente")+" · Puerta "+(condition.doorOpen?"abierta":"cerrada"),activityHint);
                GUILayout.Label((guide.aimReady?"Listo":"Pendiente")+" · Mirar hacia "+condition.occupant,activityHint);GUILayout.Space(12);
                GUILayout.Label("DONDE DEBES COLOCARTE TÚ",activitySection);
                GUILayout.Label(condition.point+"     X "+condition.playerPosition.x.ToString("0.00")+" m     Z "+condition.playerPosition.z.ToString("0.00")+" m",activityValue);
                GUILayout.Space(8);
                GUILayout.Label("PUERTA REQUERIDA",activitySection);
                GUILayout.Label(condition.doorOpen?"Abierta":"Cerrada",activityValue);
                if(generator.DesktopPlayer!=null)
                {
                    var p=generator.DesktopPlayer.position;
                    GUILayout.Space(8);GUILayout.Label("TU POSICIÓN",activitySection);
                    GUILayout.Label("X "+p.x.ToString("0.00")+" m     Z "+p.z.ToString("0.00")+" m",label);
                }
                GUILayout.Space(12);
                GUILayout.Label("F4: Tú en P1/P2; ocupantes A/B en sus posiciones reales; D es la puerta. No se calcula una ruta.",activityHint);
            }
            else
            {
                bool ready=PreparedForActiveInput;
                bool complete=ready&&Current!=null&&Current.sequenceComplete;
                GUILayout.Label(Preparing?"PREPARANDO":complete?"SECUENCIA GUARDADA":ready?"2 · INICIAR":"1 · PREPARAR",activitySection);
                GUILayout.Label(Preparing?"Se buscan los dos puntos y una puerta para el plano activo.":complete?"Las cuatro respuestas se guardaron. Falta revisar imágenes, recorrido y pertinencia del caso.":ready?"Pulsa Iniciar. Se fija este plano y se te coloca en P1; después el recorrido es manual.":"Usa el plano cargado o elige otro en F5. Pulsa Preparar para proponer P1, P2 y la puerta D.",label);
                GUILayout.Space(8);GUILayout.Label(Status,activityHint);
                if(Current!=null&&Current.executionSource!=null&&Current.executionSource.StartsWith("automated",StringComparison.Ordinal))
                    GUILayout.Label("El registro anterior corresponde a una comprobación automática.",activityHint);
                if(complete&&Folder!=null){GUILayout.Space(8);GUILayout.Label("REGISTRO GUARDADO",activitySection);GUILayout.Label(Folder,activityHint);}
                if(condition!=null)
                {
                    GUILayout.Space(16);GUILayout.Label("PUNTO INICIAL",activitySection);
                    GUILayout.Label(condition.point+"     X "+condition.playerPosition.x.ToString("0.00")+" m     Z "+condition.playerPosition.z.ToString("0.00")+" m",activityValue);
                }
            }
            GUILayout.EndVertical();GUILayout.EndScrollView();GUILayout.EndArea();
            float half=(width-52)*.5f,actionY=y+height-102;int action=0;
            GUI.backgroundColor=new Color(.18f,.43f,.48f);
            if(Running)
            {
                GUI.enabled=GetStepGuide().Ready;
                if(GUI.Button(new Rect(x+20,actionY,half,43),"Visible · Y",button))action=3;
                if(GUI.Button(new Rect(x+32+half,actionY,half,43),"No visible · U",button))action=4;
            }
            else
            {
                GUI.enabled=!Preparing&&!browser.Busy;
                if(GUI.Button(new Rect(x+20,actionY,half,43),"Preparar · F6",button))action=1;
                GUI.enabled=PreparedForActiveInput&&!Preparing&&!browser.Busy;
                if(GUI.Button(new Rect(x+32+half,actionY,half,43),"Iniciar · F7",button))action=2;
            }
            GUI.backgroundColor=Color.white;GUI.enabled=Config!=null&&!Preparing;
            if(GUI.Button(new Rect(x+20,y+height-56,half,32),"Reiniciar · F8",button))action=5;
            GUI.enabled=true;
            if(desktopInterface!=null&&GUI.Button(new Rect(x+32+half,y+height-56,half,32),"Ver escena · F9",button))action=6;
            GUI.Label(new Rect(x+20,y+height-21,width-40,20),"F1 ayuda · F4 mapa · F2 ocultar · Rueda: desplazar",activityHint);
            // Execute after balanced layout groups; rebuild layout when the phase changes.
            if(action!=0)
            {
                if(action==1)StartCoroutine(Prepare());
                if(action==2)Begin("desktop_button");
                if(action==3)Respond(true);
                if(action==4)Respond(false);
                if(action==5)ResetCase("button_reset");
                if(action==6)desktopInterface.ClosePanels();
                GUIUtility.ExitGUI();
            }
        }
        finally{GUI.matrix=matrix;GUI.depth=depth;GUI.enabled=enabled;GUI.color=color;GUI.contentColor=contentColor;GUI.backgroundColor=backgroundColor;}
    }
}
