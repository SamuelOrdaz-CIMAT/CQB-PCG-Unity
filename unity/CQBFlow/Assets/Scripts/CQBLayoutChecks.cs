using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

// Conservative desktop admission checks. They are not a CQB suitability score.
public static class CQBLayoutChecks
{
    [Serializable] public class DoorCheck
    {
        public string id;
        public float closedTravel, forwardTravel, reverseTravel;
        public bool passed;
    }
    [Serializable] public class Result
    {
        public string utc, mapId, sha256, phase, failure;
        public bool passed;
        public int floorChecks, apertureSamples, boundarySamples, ceilingSamples;
        public Vector3 spawn;
        public List<DoorCheck> doors = new List<DoorCheck>();
        public string scope = "Desktop input bounds, sampled geometry, capsule door passage and safe spawn. Not a complete schema/graph check, whole-route test, VR or tactical suitability.";
    }
    static bool Finite(float v) { return !float.IsNaN(v) && !float.IsInfinity(v); }
    static bool Box(float x,float z,float w,float h,float size)
    { return Finite(x)&&Finite(z)&&Finite(w)&&Finite(h)&&w>.01f&&h>.01f&&x>=-.001f&&z>=-.001f&&x+w<=size+.001f&&z+h<=size+.001f; }

    public static string Input(CQBLevelData d, CQBLevelGenerator g)
    {
        if(d==null||!d.ok||!d.generated||!d.accepted||d.stats==null||!d.stats.accepted) return "La respuesta no declara generación y aceptación completas.";
        if(d.evaluation_contract_version!="3.0"||d.schema_version!="1.3") return "Versión de contrato o esquema no compatible con este modo.";
        if(d.meta==null||string.IsNullOrWhiteSpace(d.meta.map_id)||d.@params==null) return "Faltan identidad o parámetros.";
        float size=d.@params.MAP_SIZE;
        if(!Finite(size)||size<5f||size>80f||!Finite(d.@params.DOOR_WIDTH)||d.@params.DOOR_WIDTH<.5f||d.@params.DOOR_WIDTH>2f) return "Dimensiones fuera del rango admitido por el prototipo.";
        if(d.rooms==null||d.rooms.Length==0||d.corridors==null||d.doors==null||d.doors.Length==0) return "Faltan habitaciones, corredores o puertas.";
        if(d.rooms.Length+d.corridors.Length>200||d.doors.Length>400) return "La entrada supera el límite de recursos de esta vista de escritorio.";
        if(d.rooms.Any(r=>r==null||!Box(r.x,r.y,r.w,r.h,size))||d.corridors.Any(c=>c==null||!Box(c.x,c.y,c.w,c.h,size))) return "Hay rectángulos inválidos o fuera del mapa.";
        if(d.rooms.Select(r=>r.id).Distinct().Count()!=d.rooms.Length) return "Identificadores de habitación repetidos.";
        var ids=new HashSet<string>();
        foreach(var door in d.doors)
        {
            if(door==null||string.IsNullOrWhiteSpace(door.id)||!ids.Add(door.id)) return "Identificadores de puerta ausentes o repetidos.";
            if(!Finite(door.x)||!Finite(door.y)||door.x<0f||door.y<0f||door.x>size||door.y>size) return "Puerta fuera del mapa.";
            if((door.axis!="x"&&door.axis!="y")||(door.axis=="x"&&door.wall!="top"&&door.wall!="bottom")||(door.axis=="y"&&door.wall!="left"&&door.wall!="right")) return "Eje o muro de puerta inválido.";
            if(!Finite(door.width)||!Finite(door.height)||Mathf.Abs(door.width-d.@params.DOOR_WIDTH)>.001f||door.height<1.95f||door.height>g.wallHeight) return "Dimensiones de puerta no compatibles con la extrusión actual.";
        }
        return null;
    }

    public static Result Scene(CQBLevelGenerator g,string hash)
    {
        var d=g.CurrentLevelData;
        var result=new Result{utc=DateTime.UtcNow.ToString("o"),mapId=d.meta.map_id,sha256=hash,phase="scene"};
        try
        {
            var root=GameObject.Find("CQB_Procedural_Level").transform;
            var walls=root.Find("Walls");var envelope=root.Find("Presentation/Envelope");
            var ceiling=root.Find("Presentation/Ceiling");
            if(walls==null||envelope==null||ceiling==null) throw new Exception("Falta cerramiento o techo.");
            var rects=d.rooms.Select(r=>new Rect(r.x,r.y,r.w,r.h)).Concat(d.corridors.Select(c=>new Rect(c.x,c.y,c.w,c.h))).ToArray();
            var floors=root.Find("Floors");
            var boxes=floors.GetComponentsInChildren<BoxCollider>();
            foreach(var r in rects)
            {
                if(!boxes.Any(b=>Vector3.Distance(b.bounds.center,new Vector3(r.center.x,.05f,r.center.y))<.002f&&Vector3.Distance(b.bounds.size,new Vector3(r.width,.1f,r.height))<.002f)) throw new Exception("El suelo no corresponde a los rectángulos del JSON.");
                result.floorChecks++;
                if(!Physics.RaycastAll(new Vector3(r.center.x,1.8f,r.center.y),Vector3.up,g.wallHeight,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider.transform==ceiling)) throw new Exception("Falta techo sobre un espacio.");
                result.ceilingSamples++;
            }
            var live=root.GetComponentsInChildren<CQBDoorInteractable>();
            if(live.Length!=d.doors.Length) throw new Exception("El número de puertas instanciadas no coincide con el JSON.");
            foreach(var door in d.doors)
            foreach(float offset in new[]{-.35f,0f,.35f})
            foreach(float height in new[]{.4f,1.1f,1.75f})
            {
                var normal=door.axis=="x"?Vector3.forward:Vector3.right;
                var tangent=door.axis=="x"?Vector3.right:Vector3.forward;
                var p=new Vector3(door.x,height,door.y)+tangent*door.width*offset;
                result.apertureSamples++;
                if(Physics.RaycastAll(p-normal*.35f,normal,.7f,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider.transform.IsChildOf(walls))) throw new Exception("Muro en la abertura: "+door.id);
            }
            float size=d.@params.MAP_SIZE;
            for(int edge=0;edge<4;edge++) for(float along=.25f;along<size;along+=.5f)
            {
                var outward=edge==0?Vector3.left:edge==1?Vector3.right:edge==2?Vector3.back:Vector3.forward;
                var p=edge<2?new Vector3(edge==0?0f:size,1.1f,along):new Vector3(along,1.1f,edge==2?0f:size);
                var inner=p-outward*.05f;
                if(!rects.Any(r=>r.Contains(new Vector2(inner.x,inner.z))))continue;
                if(d.doors.Any(x=>Vector2.Distance(new Vector2(x.x,x.y),new Vector2(p.x,p.z))<x.width*.5f+.02f))continue;
                result.boundarySamples++;
                if(!Physics.RaycastAll(p-outward*.35f,outward,.7f,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider.transform.IsChildOf(walls)||h.collider.transform.IsChildOf(envelope))) throw new Exception("Hueco no previsto en el perímetro.");
            }
            var actor=g.DesktopPlayer;var cc=actor.GetComponent<CharacterController>();
            if(cc==null) throw new Exception("Falta la cápsula de escritorio.");
            Vector3 saved=actor.position;
            try
            {
                foreach(var input in d.doors)
                {
                    var door=live.First(x=>x.doorId==input.id);
                    float sign=input.axis=="x"?(input.wall=="bottom"?1f:-1f):(input.wall=="left"?1f:-1f);
                    Vector3 normal=(input.axis=="x"?Vector3.forward:Vector3.right)*sign;
                    float offset=cc.radius+g.wallThickness+.35f,travel=offset*2f;
                    var start=new Vector3(input.x,.18f,input.y)-normal*offset;
                    var end=start+normal*travel;
                    var row=new DoorCheck{id=input.id};result.doors.Add(row);
                    bool wasOpen=door.IsOpen;
                    try
                    {
                        door.SetOpen(false,true);Place(cc,start);Sweep(cc,normal,travel);
                        row.closedTravel=Vector3.Dot(actor.position-start,normal);
                        bool solidClosed=door.PanelColliderBlocks;
                        door.SetOpen(true,true);Place(cc,start);Sweep(cc,normal,travel);
                        row.forwardTravel=Vector3.Dot(actor.position-start,normal);
                        Place(cc,end);Sweep(cc,-normal,travel);
                        row.reverseTravel=Vector3.Dot(end-actor.position,normal);
                        row.passed=solidClosed&&door.PanelColliderBlocks&&row.closedTravel<travel*.5f&&row.forwardTravel>=travel-.08f&&row.reverseTravel>=travel-.08f;
                        if(!row.passed)throw new Exception("No pasa la comprobación de cápsula: "+input.id);
                    }
                    finally {door.SetOpen(wasOpen,true);}
                }
                var candidates=new List<Vector3>{saved};
                candidates.AddRange(rects.OrderByDescending(r=>r.width*r.height).Select(r=>new Vector3(r.center.x,.18f,r.center.y)));
                bool found=false;
                foreach(var p in candidates)
                {
                    Place(cc,p);
                    if(SafeSpawn(cc,root)) {result.spawn=p;found=true;break;}
                }
                if(!found)throw new Exception("No se encontró una posición de inicio libre de obstáculos.");
                g.SetDesktopSpawn(result.spawn);
            }
            catch {Place(cc,saved);throw;}
            result.passed=true;
        }
        catch(Exception ex){result.failure=ex.Message;result.passed=false;}
        return result;
    }
    public static void Place(CharacterController cc,Vector3 p)
    {bool enabled=cc.enabled;cc.enabled=false;cc.transform.position=p;cc.enabled=enabled;Physics.SyncTransforms();}
    static void Sweep(CharacterController cc,Vector3 direction,float distance)
    {for(float moved=0f;moved<distance;){float step=Mathf.Min(.04f,distance-moved);cc.Move(direction*step);moved+=step;}}
    static bool SafeSpawn(CharacterController cc,Transform root)
    {
        var center=cc.transform.TransformPoint(cc.center);float r=cc.radius+.02f;
        var a=center+Vector3.up*(cc.height*.5f-cc.radius);var b=center-Vector3.up*(cc.height*.5f-cc.radius);
        foreach(var c in Physics.OverlapCapsule(a,b,r,~0,QueryTriggerInteraction.Ignore))
        {
            if(c==cc||!c.transform.IsChildOf(root)||c.transform.IsChildOf(root.Find("Floors")))continue;
            return false;
        }
        return Physics.RaycastAll(cc.transform.position+Vector3.up*.05f,Vector3.down,.4f,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider.transform.IsChildOf(root.Find("Floors")));
    }
}
