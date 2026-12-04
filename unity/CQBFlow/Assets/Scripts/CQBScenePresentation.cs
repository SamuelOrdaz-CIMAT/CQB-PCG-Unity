using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;

// Presentation/extrusion assumptions for the current Unity prototype, not PCG
// experiment data: matte finishes, union floor, ceiling and exterior enclosure.
public class CQBScenePresentation : MonoBehaviour
{
    readonly List<UnityEngine.Object> resources = new List<UnityEngine.Object>();
    Material wall, floor, ceiling, door, frame, metal, luminaire;
    Transform presentation;
    List<Rect> rectangles;
    float[] xs, zs;
    bool[,] covered;

    public void Build(CQBLevelData data, CQBLevelGenerator generator)
    {
        presentation = new GameObject("Presentation").transform; presentation.SetParent(transform, false);
        wall = Make("Wall_Matte", new Color32(203, 199, 188, 255), .12f);
        floor = Make("Floor_Matte", new Color32(99, 109, 117, 255), .10f);
        ceiling = Make("Ceiling_Matte", new Color32(224, 224, 217, 255), .05f);
        door = Make("Door_Finish", new Color32(111, 85, 65, 255), .18f);
        frame = Make("Frame_Finish", new Color32(73, 79, 84, 255), .20f);
        metal = Make("Handle_Metal", new Color32(170, 176, 181, 255), .35f, .55f);
        luminaire = Make("Luminaire", new Color32(233, 239, 240, 255), .1f);
        luminaire.EnableKeyword("_EMISSION"); luminaire.SetColor("_EmissionColor", new Color(1.1f,1.15f,1.18f));
        foreach (var renderer in transform.Find("Walls").GetComponentsInChildren<Renderer>()) renderer.sharedMaterial = wall;
        foreach (var renderer in transform.Find("Floors").GetComponentsInChildren<Renderer>()) renderer.enabled = false;

        rectangles = data.rooms.Select(r => new Rect(r.x,r.y,r.w,r.h)).Concat(data.corridors.Select(c => new Rect(c.x,c.y,c.w,c.h))).ToList();
        xs = rectangles.SelectMany(r => new[] {r.xMin,r.xMax}).Distinct().OrderBy(v => v).ToArray();
        zs = rectangles.SelectMany(r => new[] {r.yMin,r.yMax}).Distinct().OrderBy(v => v).ToArray();
        covered = new bool[xs.Length-1,zs.Length-1];
        for (int i=0;i<xs.Length-1;i++) for (int j=0;j<zs.Length-1;j++)
        {
            float x=(xs[i]+xs[i+1])*.5f,z=(zs[j]+zs[j+1])*.5f;
            covered[i,j]=rectangles.Any(r => x>=r.xMin && x<=r.xMax && z>=r.yMin && z<=r.yMax);
        }
        Surface("FinishFloor", .102f, false, floor, false);
        Surface("Ceiling", generator.wallHeight, true, ceiling, true);
        Envelope(data, generator);

        var frames = new GameObject("Frames").transform; frames.SetParent(presentation,false);
        var doors = transform.Find("Doors").GetComponentsInChildren<CQBDoorInteractable>();
        foreach (var live in doors)
        {
            var d=data.doors.FirstOrDefault(x=>x.id==live.doorId); if(d==null)continue;
            var panel=live.GetComponentsInChildren<Renderer>().First(r=>r.name.EndsWith("_Panel")); panel.sharedMaterial=door;
            float width=d.width>0f?d.width:generator.doorWidth;
            float height=d.height>0f?d.height:generator.doorHeight;
            bool horizontal=d.axis=="x";
            Vector3 tangent=horizontal?Vector3.right:Vector3.forward;
            Vector3 normal=horizontal?Vector3.forward:Vector3.right;
            Vector3 center=new Vector3(d.x,0f,d.y);
            Vector3 jambSize=horizontal?new Vector3(.06f,height+.08f,generator.wallThickness+.04f):new Vector3(generator.wallThickness+.04f,height+.08f,.06f);
            foreach(float side in new[]{-1f,1f})
                Box("Frame_"+d.id+"_"+side, center+tangent*side*(width*.5f+.045f)+Vector3.up*(height+.08f)*.5f,jambSize,frame,frames,false);
            Box("Header_"+d.id,center+Vector3.up*(height+.04f),horizontal?new Vector3(width+.15f,.06f,generator.wallThickness+.04f):new Vector3(generator.wallThickness+.04f,.06f,width+.15f),frame,frames,false);
            foreach(float side in new[]{-1f,1f})
            {
                Vector3 lever=horizontal?new Vector3(width*.78f,1.0f,side*(generator.doorPanelThickness*.5f+.035f)):new Vector3(side*(generator.doorPanelThickness*.5f+.035f),1.0f,width*.78f);
                Vector3 leverSize=horizontal?new Vector3(.13f,.025f,.035f):new Vector3(.035f,.025f,.13f);
                Box("Handle",lever,leverSize,metal,live.transform,false,true);
            }
        }
        var fixtures=new GameObject("CeilingFixtures").transform; fixtures.SetParent(presentation,false);
        foreach(var r in rectangles)
            Box("CeilingFixture",new Vector3(r.center.x,generator.wallHeight-.035f,r.center.y),new Vector3(Mathf.Min(.95f,r.width*.5f),.04f,.22f),luminaire,fixtures,false);

        // Fixed ambient lighting is a controlled visual convention, not calibrated
        // photometry. Emissive fixture models do not claim physically simulated light.
        RenderSettings.skybox=null; RenderSettings.ambientMode=AmbientMode.Flat;
        RenderSettings.ambientLight=new Color(.67f,.69f,.72f); RenderSettings.ambientIntensity=1f;
        RenderSettings.fog=false;
        foreach(var light in FindObjectsOfType<Light>())
            if(light.type==LightType.Directional){light.intensity=.7f;light.shadows=LightShadows.Soft;light.shadowStrength=.35f;}
        foreach(var camera in FindObjectsOfType<Camera>()) {camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.09f,.11f,.14f);}
        Physics.SyncTransforms();
        Debug.Log("[CQB_SCENE_FINISH] Matte materials, stable door appearance, union floor, ceiling and external envelope. Extrusion assumptions recorded separately from source JSON.");
    }

    Material Make(string name,Color color,float smoothness,float metallic=0f)
    {
        var shader=Shader.Find("Standard"); if(shader==null)throw new InvalidOperationException("Standard shader unavailable for this built-in-renderer scene.");
        var m=new Material(shader){name="CQB_"+name,color=color,enableInstancing=true};m.SetFloat("_Glossiness",smoothness);m.SetFloat("_Metallic",metallic);resources.Add(m);return m;
    }

    GameObject Box(string name,Vector3 center,Vector3 size,Material material,Transform parent,bool solid,bool local=false)
    {
        var obj=GameObject.CreatePrimitive(PrimitiveType.Cube);obj.name=name;obj.transform.SetParent(parent,false);
        if(local)obj.transform.localPosition=center;else obj.transform.position=center;
        obj.transform.localScale=size;
        obj.GetComponent<Renderer>().sharedMaterial=material;
        if(!solid){var collider=obj.GetComponent<Collider>();collider.enabled=false;Destroy(collider);}
        return obj;
    }

    void Surface(string name,float y,bool downward,Material material,bool solid)
    {
        var vertices=new List<Vector3>();var triangles=new List<int>();var uv=new List<Vector2>();
        for(int i=0;i<xs.Length-1;i++)for(int j=0;j<zs.Length-1;j++)
        {
            if(!covered[i,j])continue;
            int n=vertices.Count;
            vertices.AddRange(new[]{new Vector3(xs[i],y,zs[j]),new Vector3(xs[i],y,zs[j+1]),new Vector3(xs[i+1],y,zs[j+1]),new Vector3(xs[i+1],y,zs[j])});
            uv.AddRange(new[]{new Vector2(xs[i],zs[j]),new Vector2(xs[i],zs[j+1]),new Vector2(xs[i+1],zs[j+1]),new Vector2(xs[i+1],zs[j])});
            if(downward)triangles.AddRange(new[]{n,n+2,n+1,n,n+3,n+2});else triangles.AddRange(new[]{n,n+1,n+2,n,n+2,n+3});
        }
        var mesh=new Mesh{name="CQB_"+name};if(vertices.Count>65000)mesh.indexFormat=IndexFormat.UInt32;
        mesh.SetVertices(vertices);mesh.SetTriangles(triangles,0);mesh.SetUVs(0,uv);mesh.RecalculateNormals();mesh.RecalculateBounds();resources.Add(mesh);
        var obj=new GameObject(name);obj.transform.SetParent(presentation,false);obj.AddComponent<MeshFilter>().sharedMesh=mesh;
        var renderer=obj.AddComponent<MeshRenderer>();renderer.sharedMaterial=material;renderer.shadowCastingMode=ShadowCastingMode.TwoSided;
        if(solid)obj.AddComponent<MeshCollider>().sharedMesh=mesh;
    }

    void Envelope(CQBLevelData data,CQBLevelGenerator g)
    {
        var parent=new GameObject("Envelope").transform;parent.SetParent(presentation,false);
        var groups=new Dictionary<(bool h,float fixedValue,int outward),List<Vector2>>();
        void Edge(bool h,float fixedValue,int outward,float a,float b)
        {
            var key=(h,fixedValue,outward);if(!groups.ContainsKey(key))groups[key]=new List<Vector2>();groups[key].Add(new Vector2(a,b));
        }
        for(int i=0;i<xs.Length-1;i++)for(int j=0;j<zs.Length-1;j++)
        {
            if(!covered[i,j])continue;
            if(i==0||!covered[i-1,j])Edge(false,xs[i],-1,zs[j],zs[j+1]);
            if(i==xs.Length-2||!covered[i+1,j])Edge(false,xs[i+1],1,zs[j],zs[j+1]);
            if(j==0||!covered[i,j-1])Edge(true,zs[j],-1,xs[i],xs[i+1]);
            if(j==zs.Length-2||!covered[i,j+1])Edge(true,zs[j+1],1,xs[i],xs[i+1]);
        }
        foreach(var entry in groups)
        {
            var sorted=entry.Value.OrderBy(v=>v.x).ToArray();var merged=new List<Vector2>();
            foreach(var v in sorted)
            {
                if(merged.Count==0||v.x>merged[merged.Count-1].y+.0001f)merged.Add(v);
                else{var last=merged[merged.Count-1];last.y=Mathf.Max(last.y,v.y);merged[merged.Count-1]=last;}
            }
            foreach(var interval in merged)
            {
                var openings=data.doors.Where(d=>(d.axis=="x")==entry.Key.h && Mathf.Abs((entry.Key.h?d.y:d.x)-entry.Key.fixedValue)<.002f)
                    .Select(d=>new Vector2((entry.Key.h?d.x:d.y)-(d.width>0f?d.width:g.doorWidth)*.5f,(entry.Key.h?d.x:d.y)+(d.width>0f?d.width:g.doorWidth)*.5f)).Where(v=>v.y>interval.x&&v.x<interval.y).OrderBy(v=>v.x).ToArray();
                float cursor=interval.x;
                foreach(var opening in openings)
                {
                    float a=Mathf.Max(interval.x,opening.x),b=Mathf.Min(interval.y,opening.y);
                    Segment(entry.Key.h,entry.Key.fixedValue,entry.Key.outward,cursor,a,0f,g.wallHeight,g,parent);
                    Segment(entry.Key.h,entry.Key.fixedValue,entry.Key.outward,a,b,g.doorHeight,g.wallHeight-g.doorHeight,g,parent);
                    cursor=Mathf.Max(cursor,b);
                }
                Segment(entry.Key.h,entry.Key.fixedValue,entry.Key.outward,cursor,interval.y,0f,g.wallHeight,g,parent);
            }
        }
    }

    void Segment(bool horizontal,float fixedValue,int outward,float a,float b,float y,float height,CQBLevelGenerator g,Transform parent)
    {
        if(b-a<.0001f||height<=0f)return;
        float fixedCenter=fixedValue+outward*g.wallThickness*.5f;
        Vector3 center=horizontal?new Vector3((a+b)*.5f,y+height*.5f,fixedCenter):new Vector3(fixedCenter,y+height*.5f,(a+b)*.5f);
        Vector3 size=horizontal?new Vector3(b-a,height,g.wallThickness):new Vector3(g.wallThickness,height,b-a);
        Box("EnvelopeWall",center,size,wall,parent,true);
    }

    void OnDestroy(){foreach(var resource in resources)if(resource!=null)Destroy(resource);}
}
