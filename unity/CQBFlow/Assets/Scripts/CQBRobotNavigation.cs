using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

// N01: known-map point navigation. A kinematic volume, not a wheel/dynamics model.
// C01, D02, historical inputs and generator/evaluator code are not changed.
public sealed class CQBRobotNavigation : MonoBehaviour
{
    public const string Revision="known_map_mobile_observer_r1_1_20261209";
    public const float Radius=.20f,Height=.70f,BaseY=.13f,CameraHeight=.55f,Margin=.03f;
    public const float Cell=.20f,Speed=.8f,Dt=1f/30f,GoalTolerance=.08f,MaxTime=120f;
    [Serializable] public class Episode
    {
        public string caseId,inputSha256,mapId,revision=Revision,doorState,status="not_started",failure;
        public bool admitted,endpointsFound,pathFound,executionAttempted,success,observationRecorded,referenceVisible,inField;
        public string metricAvailability="Lengths/duration require executionAttempted; plannedLength requires pathFound. Derived tables use null otherwise. RGB acquisition does not imply visible reference.";
        public int seed,startRoom,goalRoom,gridWidth,gridHeight,freeNodes,expanded,steps,lateralContacts,penetrations,supportLosses;
        public float radius=Radius,height=Height,cell=Cell,speed=Speed,dt=Dt,plannedLength,executedLength,simulatedSeconds,goalError;
        public Vector3 start,goal,finalPosition,cameraPosition,reference;
        public string referenceId,firstCollider,sensorImage,overviewImage;
        public List<Vector3> path=new List<Vector3>(),trajectory=new List<Vector3>();
    }
    public sealed class Grid
    {
        public int width,height;public float x,z,cell;public bool[] free;
        public Vector3 Point(int id)=>new Vector3(x+(id%width+.5f)*cell,BaseY,z+(id/width+.5f)*cell);
        public int Snap(Vector3 p)=>Mathf.Clamp(Mathf.FloorToInt((p.z-z)/cell),0,height-1)*width+Mathf.Clamp(Mathf.FloorToInt((p.x-x)/cell),0,width-1);
    }
    sealed class Queue
    {
        public struct Item { public int id;public float f,g; }
        readonly List<Item> heap=new List<Item>();
        static bool Less(Item a,Item b)=>a.f<b.f||a.f==b.f&&(a.g>b.g||a.g==b.g&&a.id<b.id);
        public int Count=>heap.Count;
        public void Push(Item v){heap.Add(v);int i=heap.Count-1;while(i>0){int p=(i-1)/2;if(!Less(v,heap[p]))break;heap[i]=heap[p];i=p;}heap[i]=v;}
        public Item Pop(){var root=heap[0];var tail=heap[heap.Count-1];heap.RemoveAt(heap.Count-1);if(heap.Count==0)return root;int i=0;while(i*2+1<heap.Count){int c=i*2+1;if(c+1<heap.Count&&Less(heap[c+1],heap[c]))c++;if(!Less(heap[c],tail))break;heap[i]=heap[c];i=c;}heap[i]=tail;return root;}
    }
    // Public pure grid search for analytic calibration. Optional swept-edge predicate.
    public static List<int> Search(Grid grid,int start,int goal,Func<int,int,bool> edge,out int expanded)
    {
        expanded=0;var empty=new List<int>();if(start<0||goal<0||start>=grid.free.Length||goal>=grid.free.Length||!grid.free[start]||!grid.free[goal])return empty;
        var cost=Enumerable.Repeat(float.PositiveInfinity,grid.free.Length).ToArray();var parent=Enumerable.Repeat(-1,grid.free.Length).ToArray();
        var done=new bool[grid.free.Length];var q=new Queue();cost[start]=0;q.Push(new Queue.Item{id=start,g=0,f=Vector3.Distance(grid.Point(start),grid.Point(goal))});
        while(q.Count>0)
        {
            var v=q.Pop();int at=v.id;if(done[at]||v.g>cost[at]+1e-6f)continue;done[at]=true;expanded++;
            if(at==goal){var path=new List<int>();for(int p=at;p>=0;p=parent[p])path.Add(p);path.Reverse();return path;}
            int ax=at%grid.width,az=at/grid.width;
            for(int dz=-1;dz<=1;dz++)for(int dx=-1;dx<=1;dx++)
            {
                if(dx==0&&dz==0)continue;int x=ax+dx,z=az+dz;
                if(x<0||z<0||x>=grid.width||z>=grid.height)continue;int next=z*grid.width+x;
                if(!grid.free[next]||done[next])continue;
                if(dx!=0&&dz!=0&&(!grid.free[az*grid.width+x]||!grid.free[z*grid.width+ax]))continue;
                if(edge!=null&&!edge(at,next))continue;
                float nc=cost[at]+grid.cell*(dx!=0&&dz!=0?Mathf.Sqrt(2):1);
                if(nc>=cost[next]-1e-6f)continue;cost[next]=nc;parent[next]=at;
                q.Push(new Queue.Item{id=next,g=nc,f=nc+Vector3.Distance(grid.Point(next),grid.Point(goal))});
            }
        }
        return empty;
    }
    public bool Running {get;private set;}
    public bool PanelVisible {get;private set;}
    public bool FastExecution;
    public Episode Last {get;private set;}
    public string Status {get;private set;}="F12: navegación y observación N01";
    public string LastFolder {get;private set;}
    public GameObject Robot {get;private set;}
    CQBLevelGenerator generator;Camera sensor;CharacterController controller;GameObject graphics;
    bool cancel;Vector2 scroll;
    // Interactive explanation layer (not used in batch; records and metrics are unchanged).
    const int LiveLayer=31;
    bool Live=>!FastExecution;
    Camera live;GameObject liveRoot,liveState,robotMark;LineRenderer trail;float liveSize;
    Renderer[] liveHidden;bool[] liveHiddenStates;
    string phaseTitle="",phaseBody="";Episode closedEp,openEp;bool showSummary;
    void Awake(){generator=GetComponent<CQBLevelGenerator>();}
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Install(){new GameObject("N01_AutoAttach").AddComponent<CQBRobotBootstrap>();}
    void Update()
    {
        if(Input.GetKeyDown(KeyCode.F12))
        {
            PanelVisible=!PanelVisible;var ui=GetComponent<CQBDesktopInterface>();
            if(PanelVisible&&ui!=null){if(ui.Hidden)ui.ToggleHidden();ui.ClosePanels();}
        }
        if(Running&&Input.GetKeyDown(KeyCode.F2))PanelVisible=!PanelVisible;
        if(Running&&Input.GetKeyDown(KeyCode.Escape)){cancel=true;if(Live)Narrate("Detenido","Se detuvo a petición del usuario; el registro se conserva.");}
    }
    void OnGUI()
    {
        if(!PanelVisible||!Running&&GetComponent<CQBDesktopInterface>()?.Hidden==true)return;
        if(Running&&Live){DrawLive();return;}
        float w=Mathf.Min(640,Screen.width-24),h=Mathf.Min(showSummary?440:480,Screen.height-24);var box=new Rect(12,12,w,h);
        var prior=GUI.color;GUI.color=new Color(.035f,.07f,.10f,1f);GUI.DrawTexture(box,Texture2D.whiteTexture);GUI.color=prior;
        var text=new GUIStyle(GUI.skin.label){fontSize=15,wordWrap=true};text.normal.textColor=Color.white;
        GUILayout.BeginArea(new Rect(28,24,w-32,h-24));scroll=GUILayout.BeginScrollView(scroll);
        GUILayout.Label("N01 · AGENTE MÓVIL SIMULADO",new GUIStyle(text){fontSize=20,fontStyle=FontStyle.Bold});
        var head=new GUIStyle(text){fontStyle=FontStyle.Bold,fontSize=16};head.normal.textColor=new Color(.45f,.85f,.95f);
        if(showSummary&&!Running&&closedEp!=null)
        {
            GUILayout.Label("Resultado del último caso",head);
            GUILayout.Label("Puertas cerradas: "+Describe(closedEp),text);
            GUILayout.Label("Puertas abiertas: "+Describe(openEp),text);
            GUILayout.Space(6);GUILayout.Label("Qué demuestra",head);GUILayout.Label(Conclusion(),text);
            GUILayout.Space(6);
            if(GUILayout.Button("Ver otra vez la explicación",GUILayout.Height(28)))showSummary=false;
        }
        else
        {
            GUILayout.Label("¿Qué es?",head);
            GUILayout.Label("Un robot móvil simulado: un cilindro de 0.40 m de diámetro y 0.70 m de alto con una cámara. Conoce el plano y su posición exacta; no toma decisiones tácticas.",text);
            GUILayout.Label("¿Qué hace?",head);
            GUILayout.Label("1. Convierte el plano en una cuadrícula y marca las celdas donde su cuerpo cabe.\n2. Elige los dos cuartos más alejados entre sí.\n3. Busca la ruta más corta con A*.\n4. La recorre y cuenta choques y salidas del piso.\n5. Apunta su cámara a un ocupante y guarda la foto.\nLo hace dos veces: con las puertas cerradas y con las puertas abiertas.",text);
            GUILayout.Label("¿Para qué sirve?",head);
            GUILayout.Label("Comprueba que el plano generado no solo se ve bien: un robot puede usarlo para planificar, moverse y observar (OE7). N02 repite la prueba con robots de distintos tamaños.",text);
        }
        GUILayout.Space(8);if(Running)GUILayout.Label(Status,new GUIStyle(text){fontSize=13});
        GUILayout.Label("F12 oculta el panel · F2 oculta el texto durante el recorrido.",new GUIStyle(text){fontSize=12});
        if(!Running&&GUILayout.Button("Evaluar el plano activo (cerradas y abiertas)",GUILayout.Height(38)))
        {
            string folder=Path.Combine(Application.persistentDataPath,"CQBPlans_UnityCaso","N01",Guid.NewGuid().ToString("N"));
            StartCoroutine(Evaluate(folder,"interactive_"+DateTime.UtcNow.ToString("yyyyMMddTHHmmss")));
        }
        if(Running&&GUILayout.Button("Detener y conservar el registro",GUILayout.Height(32)))cancel=true;
        if(!string.IsNullOrEmpty(LastFolder))GUILayout.Label("Registros: "+LastFolder,new GUIStyle(text){fontSize=12});
        GUILayout.EndScrollView();GUILayout.EndArea();
    }
    void CreateRobot()
    {
        if(Robot!=null)DestroyImmediate(Robot);if(graphics!=null)DestroyImmediate(graphics);
        graphics=new GameObject("N01_Routes");Robot=new GameObject("N01_MobileAgent");
        controller=Robot.AddComponent<CharacterController>();controller.radius=Radius;controller.height=Height;
        controller.center=Vector3.up*Height*.5f;controller.skinWidth=.002f;controller.stepOffset=0;controller.minMoveDistance=0;
        var body=GameObject.CreatePrimitive(PrimitiveType.Cylinder);body.name="Ideal_mobile_body";body.transform.SetParent(Robot.transform,false);
        body.transform.localPosition=Vector3.up*.16f;body.transform.localScale=new Vector3(Radius*2,.15f,Radius*2);DestroyImmediate(body.GetComponent<Collider>());
        body.GetComponent<Renderer>().material.color=new Color(.05f,.62f,.75f);
        var head=GameObject.CreatePrimitive(PrimitiveType.Cube);head.name="RGB_sensor_housing";head.transform.SetParent(Robot.transform,false);
        head.transform.localPosition=new Vector3(0,CameraHeight,0);head.transform.localScale=new Vector3(.16f,.10f,.14f);DestroyImmediate(head.GetComponent<Collider>());
        head.GetComponent<Renderer>().material.color=Color.black;
        var cam=new GameObject("N01_RGB_Camera");cam.transform.SetParent(Robot.transform,false);cam.transform.localPosition=new Vector3(0,CameraHeight,.08f);
        sensor=cam.AddComponent<Camera>();sensor.fieldOfView=60;sensor.nearClipPlane=.03f;sensor.farClipPlane=70;sensor.depth=100;sensor.cullingMask&=~(1<<LiveLayer);sensor.aspect=16f/9;
    }
    bool Obstacle(Collider c)=>c!=null&&c.enabled&&!c.isTrigger&&(Robot==null||!c.transform.IsChildOf(Robot.transform));
    public bool Occupied(Vector3 p,float radius)
    {return Physics.OverlapCapsule(p+Vector3.up*radius,p+Vector3.up*(Height-radius),radius,~0,QueryTriggerInteraction.Ignore).Any(Obstacle);}
    bool Supported(Vector3 p,float radius)
    {
        var floors=GameObject.Find("CQB_Procedural_Level")?.transform.Find("Floors");if(floors==null)return false;
        for(int i=-1;i<8;i++)
        {
            float angle=i*Mathf.PI/4;var offset=i<0?Vector3.zero:new Vector3(Mathf.Cos(angle),0,Mathf.Sin(angle))*radius;
            if(!Physics.RaycastAll(p+offset+Vector3.up*.03f,Vector3.down,.20f,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider.transform.IsChildOf(floors)))return false;
        }
        return true;
    }
    public bool EdgeFree(Vector3 a,Vector3 b)
    {
        if(Occupied(a,Radius+Margin)||Occupied(b,Radius+Margin))return false;
        Vector3 d=b-a;
        if(d.magnitude>1e-6f&&Physics.CapsuleCastAll(a+Vector3.up*(Radius+Margin),a+Vector3.up*(Height-Radius-Margin),Radius+Margin,d.normalized,d.magnitude,~0,QueryTriggerInteraction.Ignore).Any(h=>Obstacle(h.collider)))return false;
        return Supported((a+b)*.5f,Radius+Margin);
    }
    Grid NewGrid()
    {
        var data=generator.CurrentLevelData;
        float minX=data.rooms.Min(r=>r.x),minZ=data.rooms.Min(r=>r.y),maxX=data.rooms.Max(r=>r.x+r.w),maxZ=data.rooms.Max(r=>r.y+r.h);
        if(data.corridors!=null&&data.corridors.Length>0){minX=Mathf.Min(minX,data.corridors.Min(c=>c.x));minZ=Mathf.Min(minZ,data.corridors.Min(c=>c.y));maxX=Mathf.Max(maxX,data.corridors.Max(c=>c.x+c.w));maxZ=Mathf.Max(maxZ,data.corridors.Max(c=>c.y+c.h));}
        var grid=new Grid{x=minX,z=minZ,width=Mathf.CeilToInt((maxX-minX)/Cell),height=Mathf.CeilToInt((maxZ-minZ)/Cell),cell=Cell};
        grid.free=new bool[grid.width*grid.height];return grid;
    }
    IEnumerator Raster(Grid grid)
    {
        for(int i=0;i<grid.free.Length;i++){var p=grid.Point(i);grid.free[i]=Supported(p,Radius+Margin)&&!Occupied(p,Radius+Margin);if(i%1000==999)yield return null;}
    }
    bool Endpoints(Grid grid,out int start,out int goal,out int startRoom,out int goalRoom)
    {
        var points=new List<KeyValuePair<int,int>>();var fractions=new[]{new Vector2(.5f,.5f),new Vector2(.3f,.3f),new Vector2(.7f,.3f),new Vector2(.3f,.7f),new Vector2(.7f,.7f)};
        foreach(var room in generator.CurrentLevelData.rooms.OrderBy(r=>r.id))foreach(var f in fractions)
        {
            int node=grid.Snap(new Vector3(room.x+room.w*f.x,BaseY,room.y+room.h*f.y));var p=grid.Point(node);
            if(!grid.free[node]||p.x<room.x+Radius+Margin||p.x>room.x+room.w-Radius-Margin||p.z<room.y+Radius+Margin||p.z>room.y+room.h-Radius-Margin)continue;
            points.Add(new KeyValuePair<int,int>(room.id,node));break;
        }
        start=goal=startRoom=goalRoom=-1;float best=-1;
        for(int a=0;a<points.Count;a++)for(int b=a+1;b<points.Count;b++)
        {float distance=(grid.Point(points[a].Value)-grid.Point(points[b].Value)).sqrMagnitude;if(distance<=best+1e-6f)continue;best=distance;start=points[a].Value;goal=points[b].Value;startRoom=points[a].Key;goalRoom=points[b].Key;}
        return start>=0&&goal>=0&&start!=goal;
    }
    public IEnumerator Evaluate(string folder,string caseId)
    {
        var browser=generator.LayoutBrowser;var activity=GetComponent<CQBDesktopActivity>();
        if(Running||browser==null||browser.Busy||browser.Active==null||activity!=null&&(activity.Running||activity.Preparing))
        {Status="Carga un plano y termina C01 antes de N01.";yield break;}
        Directory.CreateDirectory(folder);LastFolder=folder;cancel=false;Running=true;closedEp=openEp=null;showSummary=false;PanelVisible=true;
        var doors=FindObjectsOfType<CQBDoorInteractable>().OrderBy(d=>d.doorId).ToArray();var initial=doors.Select(d=>d.IsOpen).ToArray();
        bool locked=browser.EvaluationLocked,probe=generator.DesktopProbeActive;
        var player=generator.DesktopPlayer.gameObject;bool playerActive=player.activeSelf;
        var ui=GetComponent<CQBDesktopInterface>();bool uiEnabled=ui!=null&&ui.enabled,activityEnabled=activity!=null&&activity.enabled;
        var practice=GetComponent<CQBTargetPractice>();practice?.EndPractice("N01_start");
        bool browserEnabled=browser.enabled;
        try
        {
            browser.SetEvaluationLock(true);generator.DesktopProbeActive=true;ui?.ClosePanels();
            if(ui!=null)ui.enabled=false;if(activity!=null)activity.enabled=false;browser.enabled=false;
            player.SetActive(false);CreateRobot();controller.enabled=false;Robot.transform.position=new Vector3(-1000,BaseY,-1000);
            foreach(var d in doors)d.SetOpen(true,true);Physics.SyncTransforms();yield return null;
            var open=NewGrid();
            if(Live){StartLive(open);Narrate("Preparación","El robot convierte el plano en una cuadrícula de celdas de 0.20 m y marca dónde cabe su cuerpo de 0.40 m sin tocar paredes ni muebles.");}
            yield return Raster(open);int s,t,sr,tr;bool found=Endpoints(open,out s,out t,out sr,out tr);
            string identity=browser.Active.hash,map=browser.Active.mapId;int seed=(int)browser.Active.seed;
            foreach(bool opened in new[]{false,true})
            {
                var r=new Episode{caseId=caseId,inputSha256=identity,mapId=map,seed=seed,admitted=true,endpointsFound=found,startRoom=sr,goalRoom=tr,doorState=opened?"open_main":"closed_control"};Last=r;
                if(opened)openEp=r;else closedEp=r;
                string state=Path.Combine(folder,opened?"open":"closed");Directory.CreateDirectory(state);
                if(!found){r.status="endpoints_unavailable";Save(r,state);continue;}
                r.start=open.Point(s);r.goal=open.Point(t);r.goalError=Vector3.Distance(r.start,r.goal);
                controller.enabled=false;Robot.transform.position=r.start;Physics.SyncTransforms();
                foreach(var d in doors)d.SetOpen(opened,true);Physics.SyncTransforms();yield return null;
                var grid=opened?open:NewGrid();if(!opened)yield return Raster(grid);
                if(Live)
                {
                    LiveStateReset();float m=Mathf.Max(.5f,liveSize*.035f);
                    LiveSphere(r.start,new Color(.2f,.85f,.3f),m,"start");LiveSphere(r.goal,new Color(.95f,.25f,.25f),m,"goal");
                    if(robotMark!=null)robotMark.transform.position=r.start+Vector3.up*.2f;
                    Narrate("Prueba "+(opened?"2":"1")+" de 2 · puertas "+(opened?"ABIERTAS":"CERRADAS"),
                        "Inicio (verde) en el cuarto "+sr+" y meta (rojo) en el cuarto "+tr+", los más alejados entre sí. "+(opened?"Ahora todas las puertas están abiertas.":"Primero se cierran todas las puertas para comprobar que separan los espacios.")+" El robot busca la ruta con A*.");
                    yield return new WaitForSecondsRealtime(3f);
                }
                r.gridWidth=grid.width;r.gridHeight=grid.height;r.freeNodes=grid.free.Count(v=>v);
                Status="N01 · "+caseId+" · "+r.doorState+" · planificación";
                int expanded;var nodes=Search(grid,s,t,(a,b)=>EdgeFree(grid.Point(a),grid.Point(b)),out expanded);r.expanded=expanded;r.pathFound=nodes.Count>0;
                foreach(int node in nodes)r.path.Add(grid.Point(node));
                for(int i=1;i<r.path.Count;i++)r.plannedLength+=Vector3.Distance(r.path[i-1],r.path[i]);
                r.trajectory.Add(Robot.transform.position);
                if(Live)
                {
                    if(r.pathFound)
                    {
                        LiveLine(r.path,new Color(.1f,.8f,.9f),"planned_live");
                        trail=LiveLine(new List<Vector3>{Robot.transform.position+Vector3.up*.08f},new Color(1f,.75f,.1f),"executed_live");trail.startWidth=trail.endWidth=trail.startWidth*1.7f;
                        Narrate("Ruta encontrada","A* revisó "+expanded+" celdas y trazó una ruta de "+r.plannedLength.ToString("0.0")+" m (cian). Ahora el robot la recorre; su rastro se dibuja en amarillo.");
                    }
                    else Narrate("Sin ruta",opened
                        ?"Con las puertas abiertas tampoco hay paso para un robot de 0.40 m: alguna puerta o pasillo es más angosto que su cuerpo."
                        :"Con las puertas cerradas los cuartos quedan aislados y no hay por dónde pasar. Esto confirma que las puertas del plano son las que conectan los espacios.");
                    yield return new WaitForSecondsRealtime(r.pathFound?3f:4.5f);
                }
                if(!r.pathFound)r.status="no_discrete_path";
                else
                {
                    r.status="executing";r.executionAttempted=true;controller.enabled=true;
                    foreach(var waypoint in r.path.Skip(1))
                    {
                        while(Vector3.Distance(Robot.transform.position,waypoint)>.001f)
                        {
                            if(cancel){r.status="cancelled";break;}
                            if(browser.Active==null||browser.Active.hash!=identity){r.status="identity_changed";break;}
                            if(r.steps*Dt>=MaxTime){r.status="time_limit";break;}
                            var before=Robot.transform.position;var delta=Vector3.ClampMagnitude(waypoint-before,Speed*Dt);
                            if(delta.sqrMagnitude>1e-10f)Robot.transform.rotation=Quaternion.LookRotation(delta,Vector3.up);
                            var flags=controller.Move(delta);Physics.SyncTransforms();r.steps++;r.executedLength+=Vector3.Distance(before,Robot.transform.position);r.trajectory.Add(Robot.transform.position);
                            if(Live)
                            {
                                trail.positionCount=r.trajectory.Count;trail.SetPosition(r.trajectory.Count-1,Robot.transform.position+Vector3.up*.14f);
                                if(robotMark!=null)robotMark.transform.position=Robot.transform.position+Vector3.up*.2f;
                                phaseBody="Recorrido: "+r.executedLength.ToString("0.0")+" de "+r.plannedLength.ToString("0.0")+" m · "+(r.steps*Dt).ToString("0.0")+" s · choques: "+(r.lateralContacts+r.penetrations)+" · salidas del piso: "+r.supportLosses+". Abajo a la derecha se ve lo que capta su cámara.";
                            }
                            if((flags&CollisionFlags.Sides)!=0)r.lateralContacts++;
                            if(Occupied(Robot.transform.position,Radius-.004f))r.penetrations++;
                            if(!Supported(Robot.transform.position,Radius))r.supportLosses++;
                            if(r.lateralContacts>0||r.penetrations>0||r.supportLosses>0){r.status="execution_collision_or_support_loss";break;}
                            if(FastExecution){if(r.steps%60==0)yield return null;}else yield return new WaitForSecondsRealtime(Dt);
                        }
                        if(r.status!="executing")break;
                    }
                    r.goalError=Vector3.Distance(Robot.transform.position,r.goal);r.simulatedSeconds=r.steps*Dt;
                    r.success=r.status=="executing"&&r.goalError<=GoalTolerance&&r.lateralContacts==0&&r.penetrations==0&&r.supportLosses==0;
                    if(r.status=="executing")r.status=r.success?"reached":"goal_not_reached";
                    if(Live)
                    {
                        Narrate(r.success?"Llegó a la meta":"No llegó a la meta",r.success
                            ?"Recorrió "+r.executedLength.ToString("0.0")+" m en "+r.simulatedSeconds.ToString("0.0")+" s simulados, sin choques ni salidas del piso; quedó a "+r.goalError.ToString("0.00")+" m de la meta."
                            :"Se detuvo ("+r.status+") a "+r.goalError.ToString("0.00")+" m de la meta. El registro conserva dónde y por qué.");
                        yield return new WaitForSecondsRealtime(3f);
                    }
                }
                r.finalPosition=Robot.transform.position;controller.enabled=false;
                var target=FindObjectsOfType<CQBSoldierOccupant>().OrderBy(o=>o.occupantId).FirstOrDefault();
                if(target!=null)
                {
                    r.referenceId=target.occupantId;r.reference=target.ReferencePoint;sensor.transform.LookAt(target.ReferencePoint);
                    r.cameraPosition=sensor.transform.position;var vp=sensor.WorldToViewportPoint(r.reference);r.inField=vp.z>0&&vp.x>=0&&vp.x<=1&&vp.y>=0&&vp.y<=1;
                    var direction=r.reference-r.cameraPosition;
                    var hits=Physics.RaycastAll(r.cameraPosition,direction.normalized,direction.magnitude+.02f,~0,QueryTriggerInteraction.Ignore).Where(h=>Obstacle(h.collider)).OrderBy(h=>h.distance).ToArray();
                    r.firstCollider=hits.Length==0?"none":hits[0].collider.name;r.referenceVisible=hits.Length>0&&hits[0].collider.GetComponentInParent<CQBSoldierOccupant>()==target;
                    r.sensorImage="sensor.png";Capture(sensor,Path.Combine(state,r.sensorImage));r.observationRecorded=r.success;
                    if(Live)
                    {
                        Narrate("Observación con la cámara",r.referenceVisible
                            ?"El robot gira su cámara hacia un ocupante y lo ve directamente (abajo a la derecha). La foto se guarda en el registro."
                            :r.inField?"El robot apunta su cámara hacia un ocupante, pero lo tapa "+Blocker(r.firstCollider)+". La foto se guarda como evidencia de esa oclusión."
                            :"El ocupante queda fuera del campo de visión de la cámara; la foto se guarda igualmente.");
                        yield return new WaitForSecondsRealtime(3.5f);
                    }
                }
                DrawRoute(r.path,new Color(.1f,.8f,.9f),"planned");DrawRoute(r.trajectory,new Color(.9f,.7f,.1f),"executed");
                r.overviewImage="overview.png";Overview(grid,Path.Combine(state,r.overviewImage));Save(r,state);
                Status="N01 · "+r.status+" · error "+r.goalError.ToString("0.000")+" m · colisiones "+r.lateralContacts;
                ClearRoutes();if(cancel)break;
            }
        }
        finally
        {
            if(controller!=null)controller.enabled=false;
            foreach(var pair in doors.Select((d,i)=>new{d,i}))if(pair.d!=null)pair.d.SetOpen(initial[pair.i],true);
            browser.enabled=browserEnabled;browser.SetEvaluationLock(locked);generator.DesktopProbeActive=probe;
            if(ui!=null)ui.enabled=uiEnabled;if(activity!=null)activity.enabled=activityEnabled;player.SetActive(playerActive);
            StopLive();
            if(sensor!=null)sensor.enabled=false;if(Robot!=null)Robot.SetActive(false);Running=false;ClearRoutes();
            if(Live&&closedEp!=null){showSummary=true;PanelVisible=true;}
        }
    }
    static Material Flat(Color c)
    {
        var sh=Shader.Find("Unlit/Color")??Shader.Find("Sprites/Default")??Shader.Find("Standard");
        var m=new Material(sh);m.color=c;return m;
    }
    static string Blocker(string n)
    {
        if(string.IsNullOrEmpty(n))return "un obstáculo";
        if(n.IndexOf("Door",StringComparison.OrdinalIgnoreCase)>=0)return "una puerta";
        if(n.IndexOf("Wall",StringComparison.OrdinalIgnoreCase)>=0)return "una pared";
        return "un objeto del escenario";
    }
    void Narrate(string title,string body){phaseTitle=title;phaseBody=body;Status="N01 · "+title;}
    static string Describe(Episode e)
    {
        if(e==null)return "no se ejecutó.";
        if(!e.endpointsFound)return "no hubo dos cuartos donde colocar al robot.";
        if(!e.pathFound)return "sin ruta: A* no encontró paso para el robot.";
        if(e.success)return "ruta de "+e.plannedLength.ToString("0.0")+" m; llegó en "+e.simulatedSeconds.ToString("0.0")+" s sin choques"+(e.referenceVisible?" y vio al ocupante.":"; su cámara registró la escena (el ocupante quedó tapado por "+Blocker(e.firstCollider)+").");
        return "ruta de "+e.plannedLength.ToString("0.0")+" m; se detuvo ("+e.status+").";
    }
    string Conclusion()
    {
        bool closedBlocked=closedEp!=null&&closedEp.endpointsFound&&!closedEp.pathFound,openOk=openEp!=null&&openEp.success;
        if(closedBlocked&&openOk)return "Las puertas del plano son las que conectan los cuartos: cerradas no hay paso y abiertas sí. Un robot de 0.40 m planifica la ruta, la recorre sin chocar y registra lo que ve. Es la utilidad del plano como entorno para agentes móviles simulados (OE7).";
        if(openOk)return "Con las puertas abiertas el robot planifica, recorre la ruta sin chocar y registra lo que ve; con las puertas cerradas también encontró paso, porque en este plano los cuartos elegidos están unidos por un espacio sin puerta.";
        return "En este plano el robot de 0.40 m no completó el recorrido; el registro indica en qué paso se detuvo. N02 estudia cómo cambia esto con el tamaño del robot.";
    }
    void StartLive(Grid grid)
    {
        liveRoot=new GameObject("N01_Live");
        liveHidden=FindObjectsOfType<Renderer>().Where(r=>r.name.IndexOf("Ceiling",StringComparison.OrdinalIgnoreCase)>=0||r.name.IndexOf("Roof",StringComparison.OrdinalIgnoreCase)>=0).ToArray();
        liveHiddenStates=liveHidden.Select(r=>r.enabled).ToArray();foreach(var r in liveHidden)r.enabled=false;
        var go=new GameObject("N01_LiveCamera");go.transform.SetParent(liveRoot.transform);live=go.AddComponent<Camera>();
        float aspect=(float)Screen.width/Mathf.Max(1,Screen.height);
        liveSize=Mathf.Max(grid.height*Cell/2+1.5f,(grid.width*Cell/2+1.5f)/aspect)*1.22f;
        live.orthographic=true;live.orthographicSize=liveSize;live.depth=99;live.clearFlags=CameraClearFlags.SolidColor;live.backgroundColor=new Color(.09f,.12f,.15f);
        live.transform.position=new Vector3(grid.x+grid.width*Cell/2,30,grid.z+grid.height*Cell/2+liveSize*.12f);live.transform.rotation=Quaternion.Euler(90,0,0);
        if(sensor!=null)sensor.rect=new Rect(.70f,.04f,.28f,.28f);
        robotMark=LiveSphere(new Vector3(-1000,BaseY,-1000),Color.white,Mathf.Max(.45f,liveSize*.03f),"robot_marker");robotMark.transform.SetParent(liveRoot.transform,true);
    }
    void LiveStateReset(){if(liveState!=null)Destroy(liveState);liveState=new GameObject("N01_LiveState");liveState.transform.SetParent(liveRoot.transform);trail=null;}
    GameObject LiveSphere(Vector3 p,Color c,float size,string n)
    {
        var g=GameObject.CreatePrimitive(PrimitiveType.Sphere);DestroyImmediate(g.GetComponent<Collider>());g.name=n;g.layer=LiveLayer;
        g.transform.SetParent((liveState??liveRoot).transform,true);g.transform.position=p+Vector3.up*.2f;g.transform.localScale=Vector3.one*size;
        g.GetComponent<Renderer>().sharedMaterial=Flat(c);return g;
    }
    LineRenderer LiveLine(List<Vector3> points,Color c,string n)
    {
        var go=new GameObject(n);go.layer=LiveLayer;go.transform.SetParent((liveState??liveRoot).transform);var line=go.AddComponent<LineRenderer>();
        line.sharedMaterial=Flat(c);line.startWidth=line.endWidth=Mathf.Max(.10f,liveSize*.012f);line.numCapVertices=4;line.numCornerVertices=2;
        line.positionCount=points.Count;line.SetPositions(points.Select(p=>p+Vector3.up*.06f).ToArray());return line;
    }
    void StopLive()
    {
        if(liveHidden!=null)for(int i=0;i<liveHidden.Length;i++)if(liveHidden[i]!=null)liveHidden[i].enabled=liveHiddenStates[i];
        liveHidden=null;if(liveRoot!=null)Destroy(liveRoot);liveRoot=liveState=robotMark=null;live=null;trail=null;
        if(sensor!=null)sensor.rect=new Rect(0,0,1,1);
    }
    void DrawLive()
    {
        float sw=Screen.width,sh=Screen.height,w=Mathf.Min(1000,sw-40);
        var title=new GUIStyle(GUI.skin.label){fontSize=24,fontStyle=FontStyle.Bold,wordWrap=true};title.normal.textColor=Color.white;
        var body=new GUIStyle(GUI.skin.label){fontSize=17,wordWrap=true};body.normal.textColor=new Color(.9f,.94f,.97f);
        float bh=body.CalcHeight(new GUIContent(phaseBody),w-32)+60;var box=new Rect(20,16,w,bh);
        var prior=GUI.color;GUI.color=new Color(.035f,.07f,.10f,1f);GUI.DrawTexture(box,Texture2D.whiteTexture);GUI.color=prior;
        GUI.Label(new Rect(36,24,w-32,34),"N01 · "+phaseTitle,title);GUI.Label(new Rect(36,58,w-32,bh-50),phaseBody,body);
        var hint=new GUIStyle(GUI.skin.label){fontSize=13,alignment=TextAnchor.UpperRight};hint.normal.textColor=new Color(.7f,.78f,.85f);GUI.Label(new Rect(36,24,w-32,20),"Esc detiene · F2 oculta el texto",hint);
        var small=new GUIStyle(GUI.skin.label){fontSize=15};small.normal.textColor=Color.white;
        var items=new[]{new KeyValuePair<Color,string>(Color.white,"Robot"),new KeyValuePair<Color,string>(new Color(.2f,.85f,.3f),"Inicio"),new KeyValuePair<Color,string>(new Color(.95f,.25f,.25f),"Meta"),new KeyValuePair<Color,string>(new Color(.1f,.8f,.9f),"Ruta planeada (A*)"),new KeyValuePair<Color,string>(new Color(1f,.75f,.1f),"Recorrido real")};
        var lg=new Rect(20,sh-46-items.Length*24,240,items.Length*24+26);GUI.color=new Color(.035f,.07f,.10f,.88f);GUI.DrawTexture(lg,Texture2D.whiteTexture);GUI.color=prior;
        for(int i=0;i<items.Length;i++){var y=lg.y+12+i*24;GUI.color=items[i].Key;GUI.DrawTexture(new Rect(34,y+4,14,14),Texture2D.whiteTexture);GUI.color=prior;GUI.Label(new Rect(56,y,200,24),items[i].Value,small);}
        if(sensor!=null&&sensor.enabled){var r=sensor.rect;float px=r.x*sw,py=sh-(r.y+r.height)*sh;GUI.color=new Color(.035f,.07f,.10f,.9f);GUI.DrawTexture(new Rect(px,py-26,r.width*sw,26),Texture2D.whiteTexture);GUI.color=prior;GUI.Label(new Rect(px+8,py-25,r.width*sw,24),"Cámara del robot",small);}
    }
    static void Save(Episode r,string folder)=>File.WriteAllText(Path.Combine(folder,"episode.json"),JsonUtility.ToJson(r,true));
    void ClearRoutes(){if(graphics==null)return;foreach(var child in graphics.transform.Cast<Transform>().ToArray())DestroyImmediate(child.gameObject);}
    void DrawRoute(List<Vector3> points,Color color,string name)
    {
        if(points.Count==0)return;var go=new GameObject(name);go.transform.SetParent(graphics.transform);var line=go.AddComponent<LineRenderer>();
        line.sharedMaterial=new Material(Shader.Find("Unlit/Color")){color=color};line.startWidth=line.endWidth=.035f;line.positionCount=points.Count;line.SetPositions(points.Select(p=>p+Vector3.up*.04f).ToArray());
    }
    public static void Capture(Camera cam,string path)
    {
        var prior=cam.targetTexture;var active=RenderTexture.active;float aspect=cam.aspect;var rect=cam.rect;cam.rect=new Rect(0,0,1,1);var rt=new RenderTexture(1280,720,24);var im=new Texture2D(1280,720,TextureFormat.RGB24,false);
        try{cam.aspect=16f/9;cam.targetTexture=rt;cam.Render();RenderTexture.active=rt;im.ReadPixels(new Rect(0,0,1280,720),0,0);im.Apply();File.WriteAllBytes(path,im.EncodeToPNG());}
        finally{cam.targetTexture=prior;cam.aspect=aspect;cam.rect=rect;RenderTexture.active=active;rt.Release();DestroyImmediate(rt);DestroyImmediate(im);}
    }
    void Overview(Grid grid,string path)
    {
        var hidden=FindObjectsOfType<Renderer>().Where(r=>r.name.IndexOf("Ceiling",StringComparison.OrdinalIgnoreCase)>=0||r.name.IndexOf("Roof",StringComparison.OrdinalIgnoreCase)>=0).ToArray();
        var states=hidden.Select(r=>r.enabled).ToArray();foreach(var r in hidden)r.enabled=false;
        var go=new GameObject("N01_Overview");var cam=go.AddComponent<Camera>();cam.enabled=false;cam.cullingMask&=~(1<<LiveLayer);cam.orthographic=true;cam.orthographicSize=Mathf.Max(grid.height*Cell/2+1,(grid.width*Cell/2+1)*9f/16);
        cam.transform.position=new Vector3(grid.x+grid.width*Cell/2,30,grid.z+grid.height*Cell/2);cam.transform.rotation=Quaternion.Euler(90,0,0);cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.09f,.12f,.15f);
        try{Capture(cam,path);}finally{for(int i=0;i<hidden.Length;i++)hidden[i].enabled=states[i];DestroyImmediate(go);}
    }
}

public sealed class CQBRobotBootstrap : MonoBehaviour
{
    void Update(){var g=FindObjectOfType<CQBLevelGenerator>();if(g==null)return;if(g.GetComponent<CQBRobotNavigation>()==null)g.gameObject.AddComponent<CQBRobotNavigation>();Destroy(gameObject);}
}
