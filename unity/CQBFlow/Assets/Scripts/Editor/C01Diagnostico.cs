#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

// Diagnóstico posterior (12 dic 2026) de la búsqueda finita de C01.
// No modifica CQBDesktopActivity ni el estudio C01: repite su búsqueda fija con contadores por etapa
// y prueba una búsqueda ampliada con los mismos criterios V1-V4 (puerta cerrada oculta a A,
// abierta lo revela, B visible con la puerta en ambos estados).
[InitializeOnLoad]
public static class C01Diagnostico
{
    const string Flag="C01DiagnosticoRun";
    static readonly float[] DistFija={.85f,1.15f,1.45f};
    static readonly float[] AngFijo={0f};
    static readonly Vector3[] OffFijo={new Vector3(1.6f,0,0),new Vector3(-1.6f,0,0),new Vector3(0,0,1.6f),new Vector3(0,0,-1.6f)};
    static float[] DistAmpliada=>Enumerable.Range(0,17).Select(i=>.6f+.15f*i).ToArray();          // 0.60-3.00 m
    static readonly float[] AngAmpliado={0f,-10f,10f,-20f,20f,-30f,30f,-40f,40f};
    static Vector3[] OffAmpliado=>new[]{1.0f,1.3f,1.6f,2.0f,2.5f,3.0f}
        .SelectMany(r=>Enumerable.Range(0,8).Select(k=>new Vector3(Mathf.Cos(k*Mathf.PI/4)*r,0,Mathf.Sin(k*Mathf.PI/4)*r))).ToArray();

    [Serializable] public class Etapas { public int puertas,posiciones,libres,cerradaVisible,noCruzaVano,otroObstaculo,ocultaPorPuerta,abiertaNoRevela,revelaA,sinControlB; }
    [Serializable] public class Hallazgo { public bool encontrado; public string puerta; public float distancia,angulo,radioB,direccionB; public Vector3 p1,p2; }
    [Serializable] public class Caso
    {
        public string caseId,algorithm,inputSha256,estado,etapaFija,etapaAmpliada;
        public int seed,puertasPlano,salaA,salaB,puertasSalaA,puertasSalaB;
        public float salaAAncho,salaAFondo,distanciaAB;
        public Vector3 ocupanteA,ocupanteB;
        public bool admitido,preparadoActividad,preparadoReplica;
        public List<string> obstaculos=new List<string>();
        public Etapas fija=new Etapas(),ampliada=new Etapas();
        public Hallazgo hallazgoFijo=new Hallazgo(),hallazgoAmpliado=new Hallazgo();
    }
    [Serializable] public class Informe
    {
        public string utc,revision="c01_diagnostico_posterior_20261212",
            alcance="Análisis posterior de la búsqueda de colocación; no sustituye el resultado prospectivo de C01.",
            busquedaFija="CQBDesktopActivity.Prepare: distancias 0.85/1.15/1.45 m en la recta ocupante A-puerta; B con 4 desplazamientos de 1.6 m.",
            busquedaAmpliada="Distancias 0.60-3.00 m cada 0.15 m, giros de -40 a 40 grados cada 10; B con radios 1.0-3.0 m en 8 direcciones. Mismos criterios.";
        public bool completo; public string fallo;
        public List<Caso> casos=new List<Caso>();
    }
    static Informe informe;static bool iniciado;static double limite;
    static string Salida=>Environment.GetEnvironmentVariable("CQB_DIAG_OUTPUT");
    static string Entradas=>Environment.GetEnvironmentVariable("CQB_DIAG_INPUTS");
    static C01Diagnostico(){EditorApplication.update+=Tick;}

    public static void Run()
    {SessionState.SetBool(Flag,true);EditorSceneManager.OpenScene("Assets/Scenes/CQBFlow.unity");EditorApplication.isPlaying=true;}
    static void Tick()
    {
        if(iniciado){if(EditorApplication.timeSinceStartup>limite){informe.fallo="tiempo agotado";Guardar();EditorApplication.Exit(3);}return;}
        if(!SessionState.GetBool(Flag,false)||!EditorApplication.isPlaying)return;
        if(limite==0)limite=EditorApplication.timeSinceStartup+3000;
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(g!=null&&g.LayoutBrowser!=null&&!g.LayoutBrowser.Busy&&g.LayoutBrowser.Active!=null)
        {iniciado=true;SessionState.SetBool(Flag,false);g.StartCoroutine(Todo(g));}
    }
    static void Guardar(){Directory.CreateDirectory(Salida);File.WriteAllText(Path.Combine(Salida,"diagnostico.json"),JsonUtility.ToJson(informe,true));}

    static IEnumerator Todo(CQBLevelGenerator g)
    {
        informe=new Informe{utc=DateTime.UtcNow.ToString("o")};
        foreach(var dir in Directory.GetDirectories(Entradas).OrderBy(d=>d))
        {
            IEnumerator caso=Caso1(g,dir);
            while(true)
            {
                object actual;
                try{if(!caso.MoveNext())break;actual=caso.Current;}
                catch(Exception e){var c=informe.casos.LastOrDefault();if(c!=null){c.estado="excepcion";c.etapaAmpliada=e.Message;}break;}
                yield return actual;
            }
            Guardar();
        }
        informe.completo=true;Guardar();Debug.Log("[C01_DIAG] casos="+informe.casos.Count);EditorApplication.Exit(0);
    }

    static IEnumerator Caso1(CQBLevelGenerator g,string dir)
    {
        var browser=g.LayoutBrowser;var act=g.GetComponent<CQBDesktopActivity>();
        string id=Path.GetFileName(dir);int corte=id.LastIndexOf('_');
        var c=new Caso{caseId=id,algorithm=id.Substring(0,corte),seed=int.Parse(id.Substring(corte+1)),estado="iniciado"};informe.casos.Add(c);
        byte[] bytes=File.ReadAllBytes(Path.Combine(dir,"response.json"));c.inputSha256=CQBLayoutBrowser.Hash(bytes);
        browser.SetEvaluationLock(false);
        yield return browser.Load(bytes,"c01_diagnostico_posterior",false);yield return null;
        c.admitido=browser.Active!=null&&browser.Active.hash==c.inputSha256&&browser.Active.sessionVerified;
        if(!c.admitido){c.estado="no_admitido";yield break;}
        // 1) Resultado de la actividad tal como está (debe coincidir con el estudio).
        yield return act.Prepare();c.preparadoActividad=act.PreparedForActiveInput;
        if(act.Running)act.Abort("diagnostico");
        // 2) Datos del plano y de los ocupantes.
        var data=g.CurrentLevelData;var occ=UnityEngine.Object.FindObjectsOfType<CQBSoldierOccupant>();
        var a=occ.FirstOrDefault(o=>o.occupantId=="A");var b=occ.FirstOrDefault(o=>o.occupantId=="B");
        if(a==null||b==null){c.estado="sin_ocupantes";yield break;}
        c.puertasPlano=data.doors.Count();c.salaA=a.roomId;c.salaB=b.roomId;c.ocupanteA=a.transform.position;c.ocupanteB=b.transform.position;
        c.distanciaAB=Vector3.Distance(a.transform.position,b.transform.position);
        var ra=data.rooms.FirstOrDefault(r=>r.id==a.roomId);if(ra!=null){c.salaAAncho=ra.w;c.salaAFondo=ra.h;}
        c.puertasSalaA=data.doors.Count(d=>d.room_id==a.roomId);c.puertasSalaB=data.doors.Count(d=>d.room_id==b.roomId);
        // 3) Réplica de la búsqueda fija con contadores y 4) búsqueda ampliada.
        var previo=g.DesktopPlayer.position;var obst=new HashSet<string>();string etapa;
        c.hallazgoFijo=Buscar(g,act,a,b,DistFija,AngFijo,OffFijo,c.fija,obst,out etapa);c.etapaFija=etapa;c.preparadoReplica=c.hallazgoFijo.encontrado;
        c.hallazgoAmpliado=Buscar(g,act,a,b,DistAmpliada,AngAmpliado,OffAmpliado,c.ampliada,obst,out etapa);c.etapaAmpliada=etapa;
        c.obstaculos=obst.Take(10).ToList();
        foreach(var d in UnityEngine.Object.FindObjectsOfType<CQBDoorInteractable>())d.SetOpen(false,true);
        act.Pose(previo,previo+Vector3.forward*3+Vector3.up*1.65f);Physics.SyncTransforms();
        c.estado="completo";yield return null;
    }

    static Hallazgo Buscar(CQBLevelGenerator g,CQBDesktopActivity act,CQBSoldierOccupant a,CQBSoldierOccupant b,float[] dists,float[] angs,Vector3[] offs,Etapas e,HashSet<string> obst,out string etapa)
    {
        var data=g.CurrentLevelData;float y=g.DesktopPlayer.position.y;var cam=g.DesktopPlayer.GetComponentInChildren<Camera>();
        var doors=UnityEngine.Object.FindObjectsOfType<CQBDoorInteractable>().OrderBy(d=>d.doorId).ToArray();
        foreach(var d in doors)d.SetOpen(false,true);Physics.SyncTransforms();
        int nivel=0;
        foreach(var door in doors)
        {
            var raw=data.doors.FirstOrDefault(x=>x.id==door.doorId);if(raw==null)continue;
            Vector3 center=new Vector3(raw.x,y,raw.y);var away=center-a.transform.position;away.y=0;if(away.sqrMagnitude<.1f)continue;away.Normalize();e.puertas++;
            foreach(float ang in angs)foreach(float dist in dists)
            {
                var p=center+(Quaternion.Euler(0,ang,0)*away)*dist;p.y=y;e.posiciones++;
                if(!Free(g,p))continue;e.libres++;nivel=Math.Max(nivel,1);
                act.Pose(p,a.ReferencePoint);Physics.SyncTransforms();
                string blocked;bool closed=act.Visible(a,out blocked);
                bool crosses=CQBDesktopActivity.DoorOpeningIntersection(cam.transform.position,a.ReferencePoint,raw);
                if(closed){e.cerradaVisible++;continue;}
                if(!crosses){e.noCruzaVano++;continue;}
                if(!blocked.Contains(door.gameObject.name)){e.otroObstaculo++;obst.Add("cerrada:"+blocked);continue;}
                e.ocultaPorPuerta++;nivel=Math.Max(nivel,2);
                door.SetOpen(true,true);Physics.SyncTransforms();string hit;bool opened=act.Visible(a,out hit);door.SetOpen(false,true);Physics.SyncTransforms();
                if(!opened){e.abiertaNoRevela++;obst.Add("abierta:"+hit);continue;}
                e.revelaA++;nivel=Math.Max(nivel,3);
                foreach(var off in offs)
                {
                    var q=b.transform.position+off;q.y=y;if(!Free(g,q))continue;
                    act.Pose(q,b.ReferencePoint);Physics.SyncTransforms();string col;bool cc=act.Visible(b,out col);
                    door.SetOpen(true,true);Physics.SyncTransforms();bool co=act.Visible(b,out col);door.SetOpen(false,true);Physics.SyncTransforms();
                    if(cc&&co){etapa="encontrado";return new Hallazgo{encontrado=true,puerta=door.doorId,distancia=dist,angulo=ang,radioB=off.magnitude,direccionB=Mathf.Atan2(off.z,off.x)*Mathf.Rad2Deg,p1=p,p2=q};}
                }
                e.sinControlB++;
            }
        }
        etapa=new[]{"sin_posicion_libre","puerta_no_oculta_a_A","abierta_no_revela_A","sin_control_B"}[nivel];
        return new Hallazgo();
    }
    // Igual que CQBDesktopActivity.Free (privado).
    static bool Free(CQBLevelGenerator g,Vector3 p)
    {
        var data=g.CurrentLevelData;
        bool floor=data.rooms.Any(r=>p.x>r.x+.32f&&p.x<r.x+r.w-.32f&&p.z>r.y+.32f&&p.z<r.y+r.h-.32f)
            ||data.corridors.Any(c=>p.x>c.x+.32f&&p.x<c.x+c.w-.32f&&p.z>c.y+.32f&&p.z<c.y+c.h-.32f);
        if(!floor)return false;
        return !Physics.OverlapCapsule(p+Vector3.up*.35f,p+Vector3.up*1.45f,.28f,~0,QueryTriggerInteraction.Ignore)
            .Any(col=>col.GetComponentInParent<CharacterController>()==null);
    }
}
#endif
