using System;
using System.IO;
using System.Text;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Security.Cryptography;
using UnityEngine;
using UnityEngine.Networking;

// Local desktop exploration catalog. The evaluation lock fixes an input, not
// the approval of an activity or the validity of the full thesis case.
public sealed class CQBLayoutBrowser : MonoBehaviour
{
    [Serializable] public class Entry
    {
        public string path, hash, mapId, source;
        public long seed;
        public float mapSize;
        public string algorithm;
        public bool sessionVerified;
    }
    [Serializable] class SavedState { public string activeHash; public bool locked; public int nextSeed=1; public string algorithm; }
    // Methods offered by the local API; Shape Grammar stays the default.
    public static readonly string[] Methods={"shape_grammar","partition_pack","bsp_baseline"};
    public static string MethodName(string algo)
    {
        switch(algo){case "shape_grammar":return "Shape Grammar";case "partition_pack":return "Partition-Pack";
            case "bsp_baseline":return "Binary Space Partitioning";default:return string.IsNullOrEmpty(algo)?"Método no declarado":algo;}
    }
    int methodIndex;
    public string RequestedAlgorithm => Methods[methodIndex];
    public void SelectMethod(string algo)
    {
        int i=Array.IndexOf(Methods,algo);
        if(i<0||Busy||EvaluationLocked)return;
        methodIndex=i;SaveState();
        Status="Método para el siguiente plano: "+MethodName(RequestedAlgorithm)+".";
    }
    public void NextMethod(){SelectMethod(Methods[(methodIndex+1)%Methods.Length]);}
    [Serializable] public class EventRecord
    {
        public string utc, session, action, status, mapId, hash, source, detail;
        public long seed;
        public bool evaluationLocked;
        public CQBLayoutChecks.Result checks;
    }
    CQBLevelGenerator generator;
    public Entry Active {get;private set;}
    public bool Busy {get;private set;}
    public bool EvaluationLocked {get;private set;}
    public bool AcceptingLoad {get;private set;}
    public bool CanWalk => Active!=null && Active.sessionVerified && !Busy && (!showCatalog||GetComponent<CQBDesktopInterface>()?.DrawPlans==false);
    public string Status {get;private set;} = "Preparando catálogo…";
    public string StorageDirectory {get;private set;}
    public string SessionId {get;private set;}
    public int SuccessfulLoads {get;private set;}
    public int RejectedLoads {get;private set;}
    public IReadOnlyList<Entry> Catalog => catalog;
    readonly List<Entry> catalog=new List<Entry>();
    byte[] activeBytes;
    int nextSeed=1,page;
    bool showCatalog;
    bool panelOpen=true;
    public bool HideNavigationForControls => showCatalog || (panelOpen && Screen.width/InterfaceScale()<650f);
    public void CollapseControls() { panelOpen=false;showCatalog=false; }
    public void OpenControls() { panelOpen=true;showCatalog=false; }
    public void CloseCatalog() { showCatalog=false; }
    GUIStyle label,small,title,button;
    public const int MaximumCandidatesPerRequest=4;

    public static string Hash(byte[] bytes)
    {using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();}

    public void Initialize(CQBLevelGenerator g)
    {
        generator=g;
        StorageDirectory=Path.Combine(Application.persistentDataPath,"CQBPlans_UnityCaso");
        Directory.CreateDirectory(Path.Combine(StorageDirectory,"Plans"));
        Directory.CreateDirectory(Path.Combine(StorageDirectory,"Attempts"));
        Directory.CreateDirectory(Path.Combine(StorageDirectory,"Checks"));
        SessionId=Guid.NewGuid().ToString("N");
        g.useOfflineFixture=true;g.autoConfigureTrainingProfile=false;g.usePlayerPrefab=false;
        g.spawnTrainedAgent=false;g.enableDesktopTrainingRig=true;g.finish3DScene=true;
        g.showTacticalMarkersIn3D=false;g.showFunnelMarkersOnPlan=false;
        g.showReferenceMinimap=true;g.showRuntimeOverlay=false;g.showRuntimeButtons=false;
        RefreshCatalog();
        SavedState saved=null;
        try { if(File.Exists(Path.Combine(StorageDirectory,"state.json"))) saved=JsonUtility.FromJson<SavedState>(File.ReadAllText(Path.Combine(StorageDirectory,"state.json"))); }
        catch(Exception ex){Debug.LogWarning("[CQB_CATALOG] Estado previo ilegible: "+ex.Message);}
        if(saved!=null)methodIndex=Math.Max(0,Array.IndexOf(Methods,saved.algorithm));
        nextSeed=Math.Max(1,Math.Max(saved!=null?saved.nextSeed:1,(int)catalog.Where(e=>e.seed>=0&&e.seed<int.MaxValue-1).Select(e=>e.seed+1).DefaultIfEmpty(1).Max()));
        if(saved!=null&&!string.IsNullOrEmpty(saved.activeHash))
        {
            var stored=catalog.FirstOrDefault(e=>e.hash==saved.activeHash);
            if(stored!=null){StartCoroutine(Resume(File.ReadAllBytes(stored.path),saved.locked));return;}
            if(saved.locked){EvaluationLocked=true;Status="Falta el JSON fijado. Desbloquea explícitamente para elegir otro plano.";return;}
        }
        var initial=g.offlineFixture!=null?g.offlineFixture:Resources.Load<TextAsset>("CQBDesktopFixtureActual");
        if(initial==null){Status="Falta el JSON inicial. Puedes generar un plano por API.";return;}
        StartCoroutine(Load(initial.bytes,"incluido",false));
    }
    IEnumerator Resume(byte[] bytes,bool locked)
    {yield return Load(bytes,"guardado al cerrar",false);if(Active!=null&&Active.hash==Hash(bytes)&&Active.sessionVerified)SetEvaluationLock(locked);}
    void SaveState()
    {File.WriteAllText(Path.Combine(StorageDirectory,"state.json"),JsonUtility.ToJson(new SavedState{activeHash=Active!=null?Active.hash:"",locked=EvaluationLocked,nextSeed=nextSeed,algorithm=RequestedAlgorithm},true));}

    public void GenerateNext()
    {
        if(Busy||EvaluationLocked){Status=EvaluationLocked?"Modo Evaluación: desbloquea para cambiar de plano.":Status;return;}
        StartCoroutine(Generate());
    }
    public void ReloadActive()
    {if(GetComponent<CQBDesktopActivity>()?.Running==true){Status="Reinicia el caso con F8 antes de recargar.";return;}if(!Busy&&activeBytes!=null)StartCoroutine(Load(activeBytes,"repetición del mismo plano",true));}
    public void LoadSaved(string hash)
    {
        if(Busy||EvaluationLocked){Status="Modo Evaluación: no se cambia el plano.";return;}
        var entry=catalog.FirstOrDefault(e=>e.hash==hash);
        if(entry==null){Status="El plano ya no está en el catálogo.";return;}
        try
        {
            var bytes=File.ReadAllBytes(entry.path);
            if(Hash(bytes)!=entry.hash){Status="El archivo cambió; actualiza el catálogo.";Record("load","rejected",null,entry.hash,entry.path,Status);return;}
            StartCoroutine(Load(bytes,"guardado",false));
        }
        catch(Exception ex){Status="No se pudo leer el plano: "+ex.Message;}
    }
    public void SetEvaluationLock(bool value)
    {
        if(!value&&GetComponent<CQBDesktopActivity>()?.Running==true){Status="El caso mantiene fijo el JSON hasta terminar o reiniciar.";return;}
        if(Busy||(value&&Active==null))return;
        EvaluationLocked=value;showCatalog=false;
        Status=value?"Evaluación: plano fijo. Reiniciar conserva el mismo JSON.":"Exploración: puedes cambiar de plano.";
        SaveState();
        Record("mode","changed",generator.CurrentLevelData,Active!=null?Active.hash:"","local",Status);
    }
    public void RefreshCatalog()
    {
        catalog.Clear();
        foreach(var path in Directory.GetFiles(Path.Combine(StorageDirectory,"Plans"),"*.json").OrderBy(p=>p))
        {
            try
            {
                var bytes=File.ReadAllBytes(path);var data=JsonUtility.FromJson<CQBLevelData>(Encoding.UTF8.GetString(bytes));
                if(data==null||data.meta==null||data.stats==null)continue;
                catalog.Add(new Entry{path=path,hash=Hash(bytes),mapId=data.meta.map_id,seed=data.stats.seed,mapSize=data.@params!=null?data.@params.MAP_SIZE:0f,algorithm=data.meta.algorithm,source="guardado"});
            }
            catch(Exception ex){Debug.LogWarning("[CQB_CATALOG] No se puede leer "+Path.GetFileName(path)+": "+ex.Message);}
        }
        catalog.Sort((a,b)=>a.seed.CompareTo(b.seed));
        page=Mathf.Clamp(page,0,Mathf.Max(0,(catalog.Count-1)/4));
    }

    IEnumerator Generate()
    {
        GetComponent<CQBTargetPractice>()?.EndPractice("layout_request_or_load");
        Busy=true;generator.DesktopProbeActive=true;Cursor.lockState=CursorLockMode.None;
        string lastFailure="";
        for(int attempt=0;attempt<MaximumCandidatesPerRequest;attempt++)
        {
            int seed=nextSeed++;
            SaveState();
            Status="Solicitando semilla "+seed+" · "+MethodName(RequestedAlgorithm)+" · intento "+(attempt+1)+"/"+MaximumCandidatesPerRequest;
            string url=generator.apiUrl+"?algo="+RequestedAlgorithm+"&map_size=20&seed="+seed+"&strict=false&max_retries=1&min_score=0&include_image=false";
            Record("request","started",null,"",url,Status);
            using(var request=UnityWebRequest.Get(url))
            {
                request.timeout=20;yield return request.SendWebRequest();
                byte[] bytes=request.downloadHandler.data??new byte[0];
                string hash=Hash(bytes);
                string responseFile=Path.Combine(StorageDirectory,"Attempts",hash+".json");
                File.WriteAllBytes(responseFile,bytes);
                if(request.result!=UnityWebRequest.Result.Success)
                {
                    lastFailure=request.responseCode==0?"API no disponible. Ejecuta INICIAR_API_LOCAL.cmd.":"El servicio rechazó la semilla "+seed+" (HTTP "+request.responseCode+").";
                    Record("request","failed",null,hash,url,lastFailure);
                    if(request.responseCode==0)break;
                    continue;
                }
                yield return Load(bytes,url,false);
                if(Active!=null&&Active.hash==hash&&Active.sessionVerified)
                {Status="Plano nuevo comprobado · semilla "+Active.seed;Busy=false;generator.DesktopProbeActive=false;yield break;}
                lastFailure=Status;Busy=true;generator.DesktopProbeActive=true;
            }
        }
        Busy=false;generator.DesktopProbeActive=false;
        Status="No se cambió el plano. "+lastFailure;
        Record("generation","not_replaced",generator.CurrentLevelData,Active!=null?Active.hash:"","API",Status);
    }

    public IEnumerator Load(byte[] bytes,string source,bool samePlan)
    {
        if(GetComponent<CQBDesktopActivity>()?.Running==true){Status="Carga rechazada durante el caso. Finaliza o reinicia con F8.";yield break;}
        if(EvaluationLocked&&(!samePlan||activeBytes==null||Hash(bytes)!=Hash(activeBytes)))
        {Status="Modo Evaluación: cambio de JSON rechazado.";Record("load","locked",null,Hash(bytes),source,Status);yield break;}
        GetComponent<CQBTargetPractice>()?.EndPractice("layout_request_or_load");
        Busy=true;generator.DesktopProbeActive=true;Cursor.lockState=CursorLockMode.None;
        string hash=Hash(bytes);CQBLevelData data=null;string failure=null;
        File.WriteAllBytes(Path.Combine(StorageDirectory,"Attempts",hash+".json"),bytes);
        try{data=JsonUtility.FromJson<CQBLevelData>(Encoding.UTF8.GetString(bytes));failure=CQBLayoutChecks.Input(data,generator);}
        catch(Exception ex){failure="JSON no válido: "+ex.Message;}
        if(failure!=null)
        {RejectedLoads++;Status=failure;Record("load","rejected_input",data,hash,source,failure);Busy=false;generator.DesktopProbeActive=false;yield break;}
        Status="Construyendo y comprobando semilla "+data.stats.seed+"…";
        yield return null;
        failure=Build(bytes);
        yield return null;yield return null;Physics.SyncTransforms();
        CQBLayoutChecks.Result checks=null;
        if(failure==null)
        {try{checks=CQBLayoutChecks.Scene(generator,hash);if(!checks.passed)failure=checks.failure;}catch(Exception ex){failure=ex.Message;}}
        if(checks!=null)File.WriteAllText(Path.Combine(StorageDirectory,"Checks",Guid.NewGuid().ToString("N")+".json"),JsonUtility.ToJson(checks,true));
        if(failure==null)
        {
            string path=Path.Combine(StorageDirectory,"Plans",hash+".json");
            File.WriteAllBytes(path,bytes);activeBytes=(byte[])bytes.Clone();
            Active=new Entry{path=path,hash=hash,mapId=data.meta.map_id,seed=data.stats.seed,mapSize=data.@params.MAP_SIZE,algorithm=data.meta.algorithm,source=source,sessionVerified=true};
            SuccessfulLoads++;RefreshCatalog();
            SaveState();
            Status="Comprobación técnica superada · semilla "+Active.seed;
            Record("load","committed",data,hash,source,Status,checks);
            CQBSoldierPopulation.Rebuild(generator);
        }
        else
        {
            RejectedLoads++;Status="Entrada rechazada: "+failure;
            Record("load","rejected_scene",data,hash,source,Status,checks);
            if(activeBytes!=null)
            {
                string rollback=Build(activeBytes);yield return null;yield return null;
                var recovery=rollback==null?CQBLayoutChecks.Scene(generator,Active.hash):null;
                if(recovery==null||!recovery.passed){Active.sessionVerified=false;Status="Falló la recuperación. Recorrido bloqueado.";}
                Record("rollback",recovery!=null&&recovery.passed?"restored":"failed",generator.CurrentLevelData,Active.hash,"guardado",Status,recovery);
                if(recovery!=null&&recovery.passed)CQBSoldierPopulation.Rebuild(generator);
            }
            else
            {
                var invalid=GameObject.Find("CQB_Procedural_Level");if(invalid!=null)invalid.SetActive(false);
                Status+=" No hay plano habilitado.";
            }
        }
        Busy=false;generator.DesktopProbeActive=false;
    }

    float InterfaceScale()
    {
        if(GetComponent<CQBDesktopInterface>()!=null)return CQBDesktopInterface.InterfaceScale;
#if UNITY_EDITOR
        return Mathf.Clamp(UnityEditor.EditorGUIUtility.pixelsPerPoint*1.5f,1.5f,3f);
#else
        return Screen.dpi>0?Mathf.Clamp(Screen.dpi/96f*1.5f,1.5f,3f):1.5f;
#endif
    }
    string Build(byte[] bytes)
    {
        AcceptingLoad=true;
        try{generator.LoadDesktopJson(bytes);return null;}
        catch(Exception ex){return "Error de construcción: "+ex.Message;}
        finally{AcceptingLoad=false;}
    }
    void Record(string action,string state,CQBLevelData d,string hash,string source,string detail,CQBLayoutChecks.Result checks=null)
    {
        var e=new EventRecord{utc=DateTime.UtcNow.ToString("o"),session=SessionId,action=action,status=state,
            mapId=d!=null&&d.meta!=null?d.meta.map_id:"",seed=d!=null&&d.stats!=null?d.stats.seed:0,
            hash=hash,source=source,detail=detail,evaluationLocked=EvaluationLocked,checks=checks};
        File.AppendAllText(Path.Combine(StorageDirectory,"session_"+SessionId+".jsonl"),JsonUtility.ToJson(e)+"\n");
        Debug.Log("[CQB_LAYOUT_BROWSER] "+action+" "+state+" | "+e.mapId+" | "+detail);
    }

    void OnGUI()
    {
        if(generator==null)return;
        var desktopInterface=GetComponent<CQBDesktopInterface>();
        if(desktopInterface!=null&&!desktopInterface.DrawPlans)return;
        if(label==null)
        {
            label=new GUIStyle(GUI.skin.label){fontSize=13,wordWrap=true};label.normal.textColor=new Color(.88f,.94f,1f);
            small=new GUIStyle(label){fontSize=11};title=new GUIStyle(label){fontSize=14,fontStyle=FontStyle.Bold};
            button=new GUIStyle(GUI.skin.button){fontSize=12};
        }
        var previous=GUI.matrix;int depth=GUI.depth;GUI.depth=-15;
        float scale=InterfaceScale();
        GUI.matrix=previous*Matrix4x4.Scale(new Vector3(scale,scale,1f));
        float sw=Screen.width/scale,sh=Screen.height/scale;
        float width=Mathf.Min(342f,sw-32f);
        float topY=desktopInterface!=null?16f:128f;
        var panel=new Rect(16f,topY,width,panelOpen?226f:88f);
        var color=GUI.color;GUI.color=new Color(.07f,.105f,.15f,.97f);GUI.DrawTexture(panel,Texture2D.whiteTexture);GUI.color=color;
        GUI.Label(new Rect(28f,topY+10f,width-100f,21f),EvaluationLocked?"EVALUACIÓN · PLANO FIJO":"EXPLORACIÓN · PLANOS",title);
        if(GUI.Button(new Rect(panel.xMax-75,topY+9f,63f,23f),desktopInterface!=null?"Cerrar":panelOpen?"Ocultar":"Planos",button))
        {if(desktopInterface!=null)desktopInterface.ClosePanels();else panelOpen=!panelOpen;}
        GUI.Label(new Rect(28f,topY+34f,width-24f,22f),Active!=null?"Semilla "+Active.seed+"   |   "+MethodName(Active.algorithm)+" · "+Active.mapSize.ToString("0.#")+" m":"Sin plano habilitado",label);
        var idStyle=new GUIStyle(small){fontSize=10};
        GUI.Label(new Rect(28f,topY+56f,width-24f,30f),Active!=null?Active.mapId:"Esperando una entrada válida",idStyle);
        if(!panelOpen){GUI.matrix=previous;GUI.depth=depth;return;}
        GUI.enabled=!Busy&&!EvaluationLocked&&!showCatalog;
        GUI.Label(new Rect(28f,topY+92f,62f,20f),"Método",label);
        if(GUI.Button(new Rect(92f,topY+88f,width-92f,26f),MethodName(RequestedAlgorithm)+"  ›",button))NextMethod();
        if(GUI.Button(new Rect(28f,topY+120f,(width-32f)*.5f,28f),"Generar otro",button)){showCatalog=false;GenerateNext();}
        if(GUI.Button(new Rect(32f+(width-32f)*.5f,topY+120f,(width-32f)*.5f,28f),"Guardados ("+catalog.Count+")",button)){RefreshCatalog();showCatalog=!showCatalog;Cursor.lockState=CursorLockMode.None;}
        GUI.enabled=!Busy&&Active!=null&&!showCatalog;
        if(GUI.Button(new Rect(28f,topY+153f,(width-32f)*.5f,26f),"Reiniciar plano",button))ReloadActive();
        GUI.enabled=!Busy&&(Active!=null||EvaluationLocked)&&!showCatalog;
        if(GUI.Button(new Rect(32f+(width-32f)*.5f,topY+153f,(width-32f)*.5f,26f),EvaluationLocked?"Volver a explorar":"Fijar evaluación",button))SetEvaluationLock(!EvaluationLocked);
        GUI.enabled=true;
        GUI.Label(new Rect(28f,topY+185f,width-24f,36f),Status,small);
        if(showCatalog)
        {
            float w=Mathf.Min(460f,sw-32f),h=306f,x=(sw-w)*.5f,y=Mathf.Max(10f,(sh-h)*.5f);
            GUI.color=new Color(.06f,.09f,.135f,1f);GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=color;
            GUI.Label(new Rect(x+14,y+12,w-80,23),"PLANOS GUARDADOS",title);
            if(GUI.Button(new Rect(x+w-48,y+10,34,25),"X",button))showCatalog=false;
            var entries=catalog.Skip(page*4).Take(4).ToArray();
            for(int i=0;i<entries.Length;i++)
            {
                var e=entries[i];float top=y+46+i*48;
                GUI.Label(new Rect(x+14,top,w-100,20),"Semilla "+e.seed+" · "+MethodName(e.algorithm)+(Active!=null&&e.hash==Active.hash?" · actual":""),label);
                GUI.Label(new Rect(x+14,top+19,w-100,20),e.mapId,idStyle);
                GUI.enabled=!Busy&&!EvaluationLocked;
                if(GUI.Button(new Rect(x+w-80,top+5,64,29),"Cargar",button)){showCatalog=false;LoadSaved(e.hash);}
            }
            GUI.enabled=!Busy;
            if(GUI.Button(new Rect(x+14,y+h-47,62,26),"Anterior",button))page=Mathf.Max(0,page-1);
            if(GUI.Button(new Rect(x+w-76,y+h-47,62,26),"Siguiente",button))page=Mathf.Min(Mathf.Max(0,(catalog.Count-1)/4),page+1);
            GUI.Label(new Rect(x+90,y+h-45,w-180,24),"Se comprueba de nuevo antes de habilitar el recorrido.",small);
            GUI.enabled=true;
        }
        GUI.matrix=previous;GUI.depth=depth;
    }
}
