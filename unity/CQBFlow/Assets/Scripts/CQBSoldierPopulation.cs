using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

// Populate only an admitted scene. Fixed order, fixed candidates, no combat policy.
public static class CQBSoldierPopulation
{
    [Serializable] public class Placement
    { public string id; public int room; public Vector3 position; public float yaw; }
    [Serializable] public class Record
    {
        public string utc,mapId,inputSha256,source,scope;
        public int requested=2,created;
        public string status;
        public List<Placement> occupants=new List<Placement>();
    }
    public const float Radius=.28f, Height=1.75f, DoorClearance=1.6f;
    public static Record LastRecord { get; private set; }

    public static void Rebuild(CQBLevelGenerator generator)
    {
        var root=GameObject.Find("CQB_Procedural_Level");
        var data=generator.CurrentLevelData;
        if(root==null||data==null||data.rooms==null)return;
        var previous=root.transform.Find("CQB_Soldier_Occupants");
        if(previous!=null){previous.gameObject.SetActive(false);UnityEngine.Object.Destroy(previous.gameObject);}
        var record=new Record{utc=DateTime.UtcNow.ToString("o"),mapId=data.meta.map_id,
            inputSha256=generator.OfflineFixtureSha256,source="portable_procedural_occupant_r2_20261208",
            scope="Two stationary deterministic occupants, later desktop revision. Not a formal VR case, learned behavior or CQB suitability."};
        var prefab=Resources.Load<GameObject>("CQBSoldierOccupantVisual");
        if(prefab==null){record.status="missing_visual_prefab";Save(record);return;}
        var population=new GameObject("CQB_Soldier_Occupants");
        population.transform.SetParent(root.transform,false);
        var usedRooms=new HashSet<int>();
        Physics.SyncTransforms();
        foreach(var room in data.rooms.Where(r=>r!=null).OrderBy(r=>r.id))
        {
            if(record.created>=record.requested)break;
            if(room.w<2.4f||room.h<2.4f||usedRooms.Contains(room.id))continue;
            foreach(var fraction in CandidateFractions())
            {
                Vector3 position=new Vector3(room.x+room.w*fraction.x,.1f,room.y+room.h*fraction.y);
                if(!FreePosition(generator,room,position))continue;
                var actor=UnityEngine.Object.Instantiate(prefab,population.transform);
                actor.name="Soldier_"+(record.created==0?"A":"B");
                actor.transform.position=position;
                Vector3 reference=generator.DesktopPlayer!=null?generator.DesktopPlayer.transform.position:position+Vector3.forward;
                var look=reference-position;look.y=0;
                actor.transform.rotation=look.sqrMagnitude>.01f?Quaternion.LookRotation(look):Quaternion.identity;
                var occupant=actor.GetComponent<CQBSoldierOccupant>();
                occupant.Initialize(record.created==0?"A":"B",room.id,record.mapId,record.inputSha256);
                actor.SetActive(true);
                foreach(var animator in actor.GetComponentsInChildren<Animator>())
                {animator.applyRootMotion=false;animator.Update(0f);animator.speed=0;animator.enabled=false;}
                FreezeBodyMesh(occupant);
                FitMeshToFloor(occupant);
                record.occupants.Add(new Placement{id=occupant.occupantId,room=room.id,position=position,yaw=actor.transform.eulerAngles.y});
                record.created++;usedRooms.Add(room.id);Physics.SyncTransforms();break;
            }
        }
        record.status=record.created==record.requested?"placed":"insufficient_free_positions";
        Save(record);
    }
    static IEnumerable<Vector2> CandidateFractions()
    {
        yield return new Vector2(.5f,.5f);
        yield return new Vector2(.3f,.3f);yield return new Vector2(.7f,.3f);
        yield return new Vector2(.3f,.7f);yield return new Vector2(.7f,.7f);
    }
    public static Bounds MeshBounds(CQBSoldierOccupant actor)
    {
        var bounds=new Bounds();bool first=true;
        foreach(var filter in actor.GetComponentsInChildren<MeshFilter>().Where(f=>f.name.StartsWith("FrozenSoldierBody_")))
        {
            foreach(var vertex in filter.sharedMesh.vertices)
            {
                var world=filter.transform.TransformPoint(vertex);
                if(first){bounds=new Bounds(world,Vector3.zero);first=false;}else bounds.Encapsulate(world);
            }
        }
        return bounds;
    }
    static void FreezeBodyMesh(CQBSoldierOccupant actor)
    {
        var source=actor.transform.Find("SoldierVisual");
        var frozen=new GameObject("FrozenVisual");frozen.transform.SetParent(actor.transform,false);
        int index=0;
        foreach(var skinned in actor.GetComponentsInChildren<SkinnedMeshRenderer>())
        {
            var mesh=new Mesh();skinned.BakeMesh(mesh,true);
            FreezeMesh(actor,frozen.transform,skinned,mesh,"FrozenSoldierBody_"+index++);
            skinned.enabled=false;
        }
        foreach(var renderer in source.GetComponentsInChildren<MeshRenderer>())
        {
            var filter=renderer.GetComponent<MeshFilter>();if(filter==null||filter.sharedMesh==null)continue;
            var go=new GameObject("FrozenSoldierBody_"+index++);go.transform.SetParent(frozen.transform,false);
            go.transform.SetPositionAndRotation(renderer.transform.position,renderer.transform.rotation);
            go.transform.localScale=renderer.transform.lossyScale;
            go.AddComponent<MeshFilter>().sharedMesh=filter.sharedMesh;
            var prop=go.AddComponent<MeshRenderer>();prop.sharedMaterials=renderer.sharedMaterials;
            prop.shadowCastingMode=renderer.shadowCastingMode;prop.receiveShadows=renderer.receiveShadows;
        }
        source.gameObject.SetActive(false);
    }
    static void FreezeMesh(CQBSoldierOccupant actor,Transform parent,Renderer source,Mesh mesh,string name)
    {
        var vertices=mesh.vertices;
        for(int i=0;i<vertices.Length;i++)vertices[i]=actor.transform.InverseTransformPoint(source.transform.TransformPoint(vertices[i]));
        mesh.vertices=vertices;mesh.RecalculateNormals();mesh.RecalculateBounds();actor.OwnMesh(mesh);
        var go=new GameObject(name);go.transform.SetParent(parent,false);
        go.AddComponent<MeshFilter>().sharedMesh=mesh;
        var renderer=go.AddComponent<MeshRenderer>();renderer.sharedMaterials=source.sharedMaterials;
        renderer.shadowCastingMode=source.shadowCastingMode;renderer.receiveShadows=source.receiveShadows;
    }
    static void FitMeshToFloor(CQBSoldierOccupant actor)
    {
        var visual=actor.transform.Find("FrozenVisual");
        var bounds=MeshBounds(actor);
        if(visual==null||bounds.size.y<=.01f)return;
        visual.localScale*=Height/bounds.size.y;
        bounds=MeshBounds(actor);
        visual.position+=new Vector3(actor.transform.position.x-bounds.center.x,
            actor.transform.position.y-bounds.min.y,actor.transform.position.z-bounds.center.z);
    }
    public static bool FreePosition(CQBLevelGenerator generator,CQBRoom room,Vector3 position)
    {
        float margin=Radius+.25f;
        if(position.x<room.x+margin||position.x>room.x+room.w-margin||position.z<room.y+margin||position.z>room.y+room.h-margin)return false;
        if(generator.CurrentLevelData.doors.Any(d=>d!=null&&Vector2.Distance(new Vector2(position.x,position.z),new Vector2(d.x,d.y))<DoorClearance))return false;
        if(generator.DesktopPlayer!=null&&Vector3.Distance(position,generator.DesktopPlayer.transform.position)<2f)return false;
        // Keep the population out of corridor footprints, including nested rectangles.
        if(generator.CurrentLevelData.corridors.Any(c=>position.x>=c.x-Radius&&position.x<=c.x+c.w+Radius&&position.z>=c.y-Radius&&position.z<=c.y+c.h+Radius))return false;
        Vector3 low=position+Vector3.up*(Radius+.03f),high=position+Vector3.up*(Height-Radius);
        return !Physics.CheckCapsule(low,high,Radius,~0,QueryTriggerInteraction.Ignore);
    }
    static void Save(Record record)
    {
        LastRecord=record;
        string folder=Path.Combine(Application.persistentDataPath,"CQBPlans_UnityCaso","Occupants");Directory.CreateDirectory(folder);
        File.WriteAllText(Path.Combine(folder,Guid.NewGuid().ToString("N")+".json"),JsonUtility.ToJson(record,true));
        Debug.Log("[CQB_SOLDIERS] "+record.status+" count="+record.created+" map="+record.mapId);
    }
}
