using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

// Optional desktop target interaction. Not an extension of the evaluated C01 protocol.
// The user chooses when to click. This component does not identify threats or fire automatically.
[DisallowMultipleComponent]
public sealed class CQBTargetPractice : MonoBehaviour
{
    public const string Revision="desktop_identification_articulated_r5_20261208";
    public bool PracticeEnabled {get;private set;}
    public string Status {get;private set;}="Activa la práctica con el botón o F10; después, clic izquierdo.";
    public int Shots {get;private set;}
    public int Hits {get;private set;}
    public bool IdentificationEnabled {get;private set;}=true;
    public Identification LastIdentification {get;private set;}
    public int Identifications {get;private set;}
    public int CorrectIdentifications {get;private set;}
    public int MarkerCount=>markers.Count(m=>m!=null);
    public bool MarkerPhysicsFree=>markers.All(m=>m==null||m.GetComponentsInChildren<Collider>().Length==0);
    [Serializable] public class Identification
    {
        public string utc,source,result,declaredCategory,actualCategory,occupant,mapId,inputSha256;
        public bool correct,doorOpen;
        public Vector3 cameraPosition,cameraDirection;
    }
    public int RemovedCount=>targets.Count(t=>t!=null&&!t.gameObject.activeSelf);
    public Shot LastShot {get;private set;}
    public string ShotSoundName=>clickClip!=null?clickClip.name:"";
    public string RecordPath {get;private set;}
    [Serializable] public class Shot
    {
        public string utc,source,result,mapId,inputSha256,occupant,collider; public Identification identification;
        public bool fired,hitAvailable;
        public Vector3 cameraPosition,cameraDirection,muzzlePosition,hitPoint;
    }
    [Serializable] class Event
    {public string utc,action,detail,mapId,inputSha256,revision=Revision;public int shots,hits,removed,identifications,correctIdentifications;public bool identificationEnabled;public Shot shot;public Identification identification;}
    CQBLevelGenerator generator;
    readonly List<CQBSoldierOccupant> targets=new List<CQBSoldierOccupant>();
    readonly List<GameObject> markers=new List<GameObject>();
    readonly List<Mesh> markerMeshes=new List<Mesh>();
    readonly List<Material> markerMaterials=new List<Material>();
    string boundHash;
    const float IdentificationPositionTolerance=.15f,IdentificationAngleTolerance=3f;
    float nextShot,flashUntil,noticeUntil;
    GameObject flash;
    Mesh flashMesh;
    Material flashMaterial,traceMaterial;
    LineRenderer trace;
    AudioSource audioSource;
    AudioClip clickClip;
    const float Cooldown=.25f,MaxRange=30f;
    void Awake(){generator=GetComponent<CQBLevelGenerator>();}
    void OnEnable(){generator=GetComponent<CQBLevelGenerator>();if(GetComponent<CQBOccupantIdlePresentation>()==null)gameObject.AddComponent<CQBOccupantIdlePresentation>();}
    CQBLayoutBrowser Browser=>generator!=null?generator.LayoutBrowser:null;
    CQBDesktopActivity Activity=>GetComponent<CQBDesktopActivity>();
    bool EvaluationBlocked=>Activity!=null&&(Activity.Running||Activity.Preparing)||Browser!=null&&Browser.EvaluationLocked;
    bool PanelBlocked
    {
        get{var ui=GetComponent<CQBDesktopInterface>();return ui!=null&&(ui.BlocksNavigation||!ui.Hidden&&ui.OpenPanel!=CQBDesktopInterface.Panel.None);}
    }
    void Notice(string message){Status=message;noticeUntil=Time.unscaledTime+5f;}
    public Rect PracticePanelRect
    {get{return new Rect(12,12,Mathf.Min(650,Screen.width/CQBDesktopInterface.InterfaceScale-24),PracticeEnabled?(IdentificationEnabled?178:130):76);}}
    public bool PracticePanelVisible
    {
        get{var ui=GetComponent<CQBDesktopInterface>();return ui==null||!ui.Hidden&&(ui.OpenPanel==CQBDesktopInterface.Panel.None||Time.unscaledTime<noticeUntil);}
    }
    public bool PointerOverControls(Vector2 screenPosition)
    {
        var ui=GetComponent<CQBDesktopInterface>();if(ui!=null&&ui.Hidden)return false;
        float scale=CQBDesktopInterface.InterfaceScale;var point=new Vector2(screenPosition.x,Screen.height-screenPosition.y)/scale;
        if(PracticePanelVisible&&PracticePanelRect.Contains(point))return true;
        float sw=Screen.width/scale,sh=Screen.height/scale;
        return ui!=null&&(ui.OpenPanel!=CQBDesktopInterface.Panel.None||new Rect(12,sh-43,Mathf.Min(628,sw-24),33).Contains(point));
    }
    public Shot HandlePrimaryClick(Vector2 screenPosition)
    {
        if(PracticeEnabled&&PanelBlocked)return TryFire("desktop_mouse");
        if(PointerOverControls(screenPosition))return new Shot{result="interface_click",source="desktop_interface",fired=false};
        return TryFire("desktop_mouse");
    }
    public bool SetPractice(bool enable,string source="desktop_keyboard")
    {
        if(!enable){EndPractice(source);return true;}
        if(generator==null||Browser==null||Browser.Active==null||!Browser.Active.sessionVerified||Browser.Busy)
        {Notice("Espera a que termine la carga de un plano admitido.");return false;}
        if(Activity!=null&&(Activity.Running||Activity.Preparing))
        {Notice("C01 está activo: termina o reinicia con F8 antes de usar la práctica.");return false;}
        if(Browser.EvaluationLocked)
        {Notice("Plano fijado para evaluación: F5 > Volver a explorar; después activa la práctica.");return false;}
        if(PracticeEnabled)return true;
        targets.Clear();targets.AddRange(FindObjectsOfType<CQBSoldierOccupant>().Where(t=>t.mapId==Browser.Active.mapId&&t.inputSha256==Browser.Active.hash));
        if(targets.Count==0){Notice("No hay objetivos activos de esta entrada.");return false;}
        boundHash=Browser.Active.hash;Shots=0;Hits=0;Identifications=0;CorrectIdentifications=0;LastIdentification=null;IdentificationEnabled=true;nextShot=0;
        var folder=Path.Combine(Browser.StorageDirectory,"TargetPractice");Directory.CreateDirectory(folder);
        RecordPath=Path.Combine(folder,"practice_"+Guid.NewGuid().ToString("N")+".jsonl");
        PracticeEnabled=true;CreateMarkers();Status="Identifica: I = azul/círculo, O = naranja/rombo. Sólo azul permite interacción.";
        GetComponent<CQBDesktopInterface>()?.ClosePanels();
        Record("start",source);return true;
    }
    public void EndPractice(string reason)
    {
        GetComponent<CQBOccupantIdlePresentation>()?.ResetVisuals();
        if(generator!=null&&generator.DesktopPlayer!=null)generator.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>()?.ResetShotPresentation();
        if(!PracticeEnabled)return;
        RestoreTargets("automatic_restore_"+reason);Record("end",reason);PracticeEnabled=false;ClearMarkers();
        if(trace!=null)trace.enabled=false;if(flash!=null)flash.SetActive(false);
        Notice("Práctica apagada; objetivos restaurados. El botón o F10 la activan.");
    }
    public void RestoreTargets(string source="desktop_reset")
    {
        foreach(var t in targets)if(t!=null)t.gameObject.SetActive(true);
        LastIdentification=null;nextShot=0;Physics.SyncTransforms();Status="Personajes restaurados. Identifica de nuevo antes de interactuar.";
        if(PracticeEnabled)Record("reset",source);
    }
    // Neutral visual categories are task labels, not threat recognition or a tactical policy.
    public string Category(CQBSoldierOccupant actor)=>actor!=null&&actor.occupantId=="A"?"azul":"naranja";
    public bool SetIdentification(bool enabled,string source="desktop_button")
    {
        if(!PracticeEnabled||EvaluationBlocked)return false;
        IdentificationEnabled=enabled;LastIdentification=null;
        if(enabled)CreateMarkers();else ClearMarkers();
        Notice(enabled?"I: azul/círculo; O: naranja/rombo. Sólo azul permite interacción.":"Práctica libre: sin clasificación. No es la demostración de identificación.");
        Record("identification_mode",source);return true;
    }
    public Identification TryIdentify(string declared,string source="desktop_keyboard")
    {
        var item=new Identification{utc=DateTime.UtcNow.ToString("o"),source=source,declaredCategory=declared,result="unavailable"};
        LastIdentification=item;
        if(!PracticeEnabled||!IdentificationEnabled){item.result="disabled";Notice("Activa la práctica y el modo Identificación.");return item;}
        if(EvaluationBlocked||Browser==null||Browser.Busy||Browser.Active==null||Browser.Active.hash!=boundHash)
        {item.result="evaluation_or_input_blocked";Notice("Identificación bloqueada por evaluación o cambio de entrada.");Record("identification",item.result,identification:item);return item;}
        if(PanelBlocked){item.result="panel_open";Notice("Cierra el panel para identificar en la escena.");Record("identification",item.result,identification:item);return item;}
        if(declared!="azul"&&declared!="naranja")
        {item.result="invalid_category";Notice("Categorías válidas: azul/círculo y naranja/rombo.");Record("identification",item.result,identification:item);return item;}
        var view=generator.DesktopPlayer!=null?generator.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>():null;
        if(view==null||view.WorldCamera==null){item.result="view_unavailable";return item;}
        var cam=view.WorldCamera;item.cameraPosition=cam.transform.position;item.cameraDirection=cam.transform.forward;
        item.mapId=Browser.Active.mapId;item.inputSha256=boundHash;
        item.doorOpen=Activity!=null&&Activity.TargetDoor!=null&&Activity.TargetDoor.IsOpen;
        RaycastHit hit;var actor=FirstHit(cam.transform.position,cam.transform.forward,MaxRange,out hit)?hit.collider.GetComponentInParent<CQBSoldierOccupant>():null;
        if(actor==null||!targets.Contains(actor))
        {item.result="no_visible_character";Notice("La retícula no alcanza directamente a un personaje: revisa la vista y los obstáculos.");}
        else
        {
            item.occupant=actor.occupantId;item.actualCategory=Category(actor);item.correct=declared==item.actualCategory;
            item.result=item.correct?"matched":"mismatched";Identifications++;if(item.correct)CorrectIdentifications++;
            Notice(item.correct?(item.actualCategory=="azul"?"Azul identificado. Clic izquierdo permite la interacción simulada.":"Naranja identificado: conservar como control; no se retira."):"La categoría declarada no coincide. Vuelve a observar e identificar.");
        }
        Record("identification",item.result,identification:item);return item;
    }
    bool IdentificationMatches(CQBSoldierOccupant actor,Camera camera)
    {
        var item=LastIdentification;
        return item!=null&&item.correct&&item.result=="matched"&&item.occupant==actor.occupantId&&item.inputSha256==boundHash
            &&Vector3.Distance(item.cameraPosition,camera.transform.position)<=IdentificationPositionTolerance
            &&Vector3.Angle(item.cameraDirection,camera.transform.forward)<=IdentificationAngleTolerance
            &&item.doorOpen==(Activity!=null&&Activity.TargetDoor!=null&&Activity.TargetDoor.IsOpen);
    }
    // A Resources material keeps the shader in standalone builds; Shader.Find alone can be stripped.
    static Material ColorMaterial(Color color)
    {
        var reference=Resources.Load<Material>("CQBPracticeColor");
        if(reference!=null)return new Material(reference){color=color};
        var shader=Shader.Find("Unlit/Color");
        if(shader==null)throw new InvalidOperationException("Falta Resources/CQBPracticeColor.mat en esta compilación.");
        return new Material(shader){color=color};
    }
    void CreateMarkers()
    {
        ClearMarkers();
        foreach(var actor in targets.Where(t=>t!=null))
        {
            bool blue=Category(actor)=="azul";int n=blue?24:4;
            var vertices=new Vector3[n+1];var tris=new int[n*6];
            for(int i=0;i<n;i++){float a=i*2*Mathf.PI/n;vertices[i+1]=new Vector3(Mathf.Sin(a)*.13f,Mathf.Cos(a)*.13f,0);int j=i*6;tris[j]=0;tris[j+1]=(i+1)%n+1;tris[j+2]=i+1;tris[j+3]=0;tris[j+4]=i+1;tris[j+5]=(i+1)%n+1;}
            var mesh=new Mesh{name="NeutralCategoryBadge"};mesh.vertices=vertices;mesh.triangles=tris;mesh.RecalculateBounds();markerMeshes.Add(mesh);
            var material=ColorMaterial(blue?new Color(.08f,.48f,1f):new Color(1f,.48f,.05f));markerMaterials.Add(material);
            var go=new GameObject(blue?"Category_BlueCircle":"Category_OrangeDiamond");go.transform.SetParent(actor.transform,false);go.transform.localPosition=Vector3.up*1.96f;
            go.AddComponent<MeshFilter>().sharedMesh=mesh;go.AddComponent<MeshRenderer>().sharedMaterial=material;markers.Add(go);
        }
    }
    void ClearMarkers()
    {
        foreach(var go in markers)if(go!=null){go.SetActive(false);Destroy(go);}markers.Clear();
        foreach(var mesh in markerMeshes)if(mesh!=null)Destroy(mesh);markerMeshes.Clear();
        foreach(var material in markerMaterials)if(material!=null)Destroy(material);markerMaterials.Clear();
    }
    void LateUpdate()
    {
        var view=generator!=null&&generator.DesktopPlayer!=null?generator.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>():null;
        if(view==null||view.WorldCamera==null)return;
        foreach(var marker in markers)if(marker!=null)marker.transform.rotation=view.WorldCamera.transform.rotation;
    }
    public Shot TryFire(string source="desktop_mouse")
    {
        var shot=new Shot{utc=DateTime.UtcNow.ToString("o"),source=source,result="disabled"};LastShot=shot;
        if(!PracticeEnabled){Notice("Práctica apagada: pulsa Activar práctica o F10 antes de disparar.");return shot;}
        if(EvaluationBlocked){shot.result="evaluation_locked";Notice("Disparo bloqueado durante C01 o con el plano fijado para evaluación.");Record("rejected",shot.result,shot);return shot;}
        if(Browser==null||Browser.Busy||Browser.Active==null||Browser.Active.hash!=boundHash)
        {shot.result="input_unavailable";Notice("Espera a que termine la carga del plano.");Record("rejected",shot.result,shot);return shot;}
        if(PanelBlocked){shot.result="panel_open";Notice("Cierra el mapa, la ayuda o el panel abierto para disparar.");Record("rejected",shot.result,shot);return shot;}
        if(Time.unscaledTime<nextShot){shot.result="cooldown";return shot;}
        var view=generator.DesktopPlayer!=null?generator.DesktopPlayer.GetComponent<CQBDesktopPlayerVisual>():null;
        if(view==null||!view.AimAnchorsReady){shot.result="view_unavailable";Notice("La vista del arma no está lista. Reinicia Play y espera a que cargue.");Record("rejected",shot.result,shot);return shot;}
        if(IdentificationEnabled)
        {
            RaycastHit identifiedHit;var camera=view.WorldCamera;
            var actor=FirstHit(camera.transform.position,camera.transform.forward,MaxRange,out identifiedHit)?identifiedHit.collider.GetComponentInParent<CQBSoldierOccupant>():null;
            if(actor!=null&&targets.Contains(actor))
            {
                shot.occupant=actor.occupantId;
                if(Category(actor)!="azul")
                {shot.result="control_preserved";Notice("Naranja/rombo: personaje de control. Interacción bloqueada.");Record("rejected",shot.result,shot);return shot;}
                if(!IdentificationMatches(actor,camera))
                {shot.result="identification_required";Notice("Identifica de nuevo con I/O desde esta vista antes de interactuar.");Record("rejected",shot.result,shot);return shot;}
                shot.identification=LastIdentification;
            }
        }
        nextShot=Time.unscaledTime+Cooldown;shot.fired=true;Shots++;
        var cam=view.WorldCamera;shot.mapId=Browser.Active.mapId;shot.inputSha256=boundHash;
        shot.cameraPosition=cam.transform.position;shot.cameraDirection=cam.transform.forward;shot.muzzlePosition=view.MuzzleWorld;
        RaycastHit cameraHit;bool hasHit=FirstHit(cam.transform.position,cam.transform.forward,MaxRange,out cameraHit);
        var endpoint=hasHit?cameraHit.point:cam.transform.position+cam.transform.forward*MaxRange;
        shot.hitAvailable=hasHit;shot.hitPoint=endpoint;shot.collider=hasHit?cameraHit.collider.name:"none";
        // A cosmetic gun must not permit a shot from beyond a wall or closed door.
        var toMuzzle=shot.muzzlePosition-cam.transform.position;RaycastHit obstruction;
        if(FirstHit(cam.transform.position,toMuzzle.normalized,toMuzzle.magnitude,out obstruction))
        {shot.result="muzzle_obstructed";shot.hitPoint=obstruction.point;shot.collider=obstruction.collider.name;shot.hitAvailable=true;}
        else if(hasHit)
        {
            var actor=cameraHit.collider.GetComponentInParent<CQBSoldierOccupant>();
            if(actor!=null&&targets.Contains(actor))
            {
                var fromMuzzle=cameraHit.point-shot.muzzlePosition;RaycastHit pathHit;
                bool reaches=FirstHit(shot.muzzlePosition,fromMuzzle.normalized,fromMuzzle.magnitude+.03f,out pathHit)
                    &&pathHit.collider.GetComponentInParent<CQBSoldierOccupant>()==actor;
                if(reaches)
                {shot.result="target_hit";shot.occupant=actor.occupantId;Hits++;actor.gameObject.SetActive(false);Physics.SyncTransforms();}
                else{shot.result="path_obstructed";if(pathHit.collider!=null){shot.collider=pathHit.collider.name;shot.hitPoint=pathHit.point;}}
            }
            else shot.result="geometry_hit";
        }
        else shot.result="miss";
        Feedback(view,shot.hitPoint);Status=shot.result=="target_hit"?"Impacto: objetivo "+shot.occupant+" retirado. F11 restaura.":shot.result=="miss"?"Sin impacto en objetivo.":"Impacto o bloqueo en la geometría; objetivo sin cambios.";
        Record("shot",shot.result,shot);return shot;
    }
    bool FirstHit(Vector3 origin,Vector3 direction,float distance,out RaycastHit found)
    {
        foreach(var hit in Physics.RaycastAll(origin,direction,distance,~0,QueryTriggerInteraction.Ignore).OrderBy(h=>h.distance))
        {if(generator.DesktopPlayer!=null&&hit.collider.transform.IsChildOf(generator.DesktopPlayer))continue;found=hit;return true;}
        found=new RaycastHit();return false;
    }
    void Record(string action,string detail,Shot shot=null,Identification identification=null)
    {
        if(string.IsNullOrEmpty(RecordPath))return;
        var active=Browser!=null?Browser.Active:null;
        var e=new Event{utc=DateTime.UtcNow.ToString("o"),action=action,detail=detail,mapId=active!=null?active.mapId:"",inputSha256=boundHash,shots=Shots,hits=Hits,removed=RemovedCount,identifications=Identifications,correctIdentifications=CorrectIdentifications,identificationEnabled=IdentificationEnabled,shot=shot,identification=identification};
        File.AppendAllText(RecordPath,JsonUtility.ToJson(e)+"\n");
    }
    void Feedback(CQBDesktopPlayerVisual view,Vector3 endpoint)
    {
        if(flash==null)
        {
            if(flashMesh!=null)Destroy(flashMesh);if(flashMaterial!=null)Destroy(flashMaterial);
            flash=new GameObject("PracticeMuzzleFlash");flash.transform.SetParent(view.FirstPerson.transform,false);flash.layer=CQBDesktopPlayerVisual.ViewLayer;
            var vertices=new Vector3[17];var triangles=new int[96];
            for(int i=0;i<16;i++){float angle=i*Mathf.PI/8;float radius=i%2==0?.026f:.008f;vertices[i+1]=new Vector3(Mathf.Cos(angle)*radius,Mathf.Sin(angle)*radius,0);int n=(i+1)%16+1;int j=i*6;triangles[j]=0;triangles[j+1]=i+1;triangles[j+2]=n;triangles[j+3]=0;triangles[j+4]=n;triangles[j+5]=i+1;}
            flashMesh=new Mesh();flashMesh.vertices=vertices;flashMesh.triangles=triangles;flashMesh.RecalculateBounds();
            flash.AddComponent<MeshFilter>().sharedMesh=flashMesh;flashMaterial=ColorMaterial(new Color(1f,.78f,.25f));flash.AddComponent<MeshRenderer>().sharedMaterial=flashMaterial;
        }
        flash.transform.position=view.MuzzleWorld;flash.transform.rotation=view.ViewCamera.transform.rotation;flash.SetActive(true);
        if(trace==null)
        {
            var go=new GameObject("PracticeShotTrace");go.transform.SetParent(transform,false);trace=go.AddComponent<LineRenderer>();trace.positionCount=2;trace.startWidth=.004f;trace.endWidth=.002f;trace.useWorldSpace=true;
            traceMaterial=ColorMaterial(new Color(1f,.86f,.5f));trace.sharedMaterial=traceMaterial;
        }
        trace.SetPositions(new[]{view.MuzzleWorld,endpoint});trace.enabled=true;flashUntil=Time.unscaledTime+.09f;
        if(audioSource==null)
        {
            audioSource=gameObject.AddComponent<AudioSource>();audioSource.playOnAwake=false;audioSource.spatialBlend=0;audioSource.volume=.20f;
            var recorded=Resources.Load<AudioClip>("CQBShotPresentation");
            if(recorded!=null)clickClip=Instantiate(recorded);
            else
            {
            const int rate=22050;var samples=new float[1323];var rng=new System.Random(71);
            for(int i=0;i<samples.Length;i++)samples[i]=(float)(rng.NextDouble()*2-1)*Mathf.Exp(-i/(float)rate*95);
            clickClip=AudioClip.Create("SyntheticPracticeClick",samples.Length,1,rate,false);clickClip.SetData(samples,0);
            }
        }
        view.TriggerShotPresentation();
        audioSource.PlayOneShot(clickClip);
    }
    void Update()
    {
        if(generator==null)generator=GetComponent<CQBLevelGenerator>();if(generator==null)return;
        if(Time.unscaledTime>flashUntil){if(flash!=null)flash.SetActive(false);if(trace!=null)trace.enabled=false;}
        if(PracticeEnabled&&(Browser==null||Browser.Busy||Browser.Active==null||Browser.Active.hash!=boundHash||EvaluationBlocked))EndPractice("scene_or_evaluation_change");
        if(generator.DesktopProbeActive)return;
        if(Input.GetKeyDown(KeyCode.F10))SetPractice(!PracticeEnabled);
        if(PracticeEnabled&&Input.GetKeyDown(KeyCode.F11))RestoreTargets();
        if(PracticeEnabled&&IdentificationEnabled&&Input.GetKeyDown(KeyCode.I))TryIdentify("azul");
        if(PracticeEnabled&&IdentificationEnabled&&Input.GetKeyDown(KeyCode.O))TryIdentify("naranja");
        if(Input.GetMouseButtonDown(0))HandlePrimaryClick(Input.mousePosition);
    }
    void OnGUI()
    {
        if(!PracticePanelVisible)return;
        var matrix=GUI.matrix;float scale=CQBDesktopInterface.InterfaceScale;GUI.matrix=matrix*Matrix4x4.Scale(new Vector3(scale,scale,1));
        int depth=GUI.depth;GUI.depth=-65;
        var style=new GUIStyle(GUI.skin.label){fontSize=13,wordWrap=true};style.normal.textColor=Color.white;
        var button=new GUIStyle(GUI.skin.button){fontSize=13};var rect=PracticePanelRect;
        var old=GUI.color;GUI.color=new Color(.04f,.09f,.12f,.96f);GUI.DrawTexture(rect,Texture2D.whiteTexture);GUI.color=old;
        GUI.Label(new Rect(22,18,rect.width-185,22),PracticeEnabled?(IdentificationEnabled?"IDENTIFICAR → INTERACTUAR · Fuera de C01":"PRÁCTICA LIBRE · Fuera de C01"):"DEMOSTRACIÓN APAGADA · Fuera de C01",style);
        if(GUI.Button(new Rect(rect.xMax-167,17,157,27),PracticeEnabled?"Salir (F10)":"Activar práctica",button))SetPractice(!PracticeEnabled,"desktop_button");
        if(PracticeEnabled)
        {
            GUI.Label(new Rect(22,44,rect.width-183,22),"Disparos: "+Shots+" · Impactos: "+Hits+" · Retirados: "+RemovedCount+" / "+targets.Count,style);
            if(GUI.Button(new Rect(rect.xMax-167,47,157,25),"Restaurar (F11)",button))RestoreTargets("desktop_button");
            if(GUI.Button(new Rect(22,75,155,26),IdentificationEnabled?"Modo libre":"Modo identificación",button))SetIdentification(!IdentificationEnabled);
            if(IdentificationEnabled)
            {
                if(GUI.Button(new Rect(184,75,155,26),"Azul / círculo (I)",button))TryIdentify("azul","desktop_button");
                if(GUI.Button(new Rect(346,75,170,26),"Naranja / rombo (O)",button))TryIdentify("naranja","desktop_button");
                GUI.Label(new Rect(22,107,rect.width-20,23),"Observa → declara la categoría → sólo azul admite clic. Naranja se conserva.",style);
            }
            GUI.Label(new Rect(22,IdentificationEnabled?133:106,rect.width-20,40),Status,style);
        }
        else GUI.Label(new Rect(22,47,rect.width-20,35),Status+" "+(GetComponent<CQBOccupantIdlePresentation>()?.IsFrozen==true?"Postura fija para evaluación.":"Postura animada en exploración."),style);
        GUI.matrix=matrix;GUI.depth=depth;
    }
    void OnDisable(){EndPractice("component_disabled");}
    void OnDestroy()
    {ClearMarkers();if(trace!=null)Destroy(trace.gameObject);if(flash!=null)Destroy(flash);if(flashMesh!=null)Destroy(flashMesh);if(flashMaterial!=null)Destroy(flashMaterial);if(traceMaterial!=null)Destroy(traceMaterial);if(clickClip!=null)Destroy(clickClip);}
}
