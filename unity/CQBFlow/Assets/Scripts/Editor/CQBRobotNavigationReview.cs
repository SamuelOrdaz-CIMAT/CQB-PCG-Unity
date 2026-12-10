#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

// Isolated instrument. Calibration is run before any retained study input.
[InitializeOnLoad]
public static class CQBRobotNavigationReview
{
    [Serializable] public class Item {public string caseId,algorithm,path,input_sha256;public int seed;}
    [Serializable] public class Inputs {public Item[] cases;}
    [Serializable] public class Check {public string id,detail;public bool passed;}
    [Serializable] public class Case {public string caseId,algorithm,status;public int seed;public string hash;}
    [Serializable] public class Report
    {public string revision=CQBRobotNavigation.Revision,utc=DateTime.UtcNow.ToString("o"),failure;public bool completed;public List<Check> checks=new List<Check>();public List<Case> cases=new List<Case>();}
    static string Output=>Environment.GetEnvironmentVariable("CQB_N01_OUTPUT");
    static string Root=>Environment.GetEnvironmentVariable("CQB_N01_ROOT");
    static bool started;static double deadline;static Report report;
    static CQBRobotNavigationReview(){EditorApplication.update+=Tick;}
    public static void Run(){PlayerSettings.companyName="CQBResearch";PlayerSettings.productName="CQB_N01_IsolatedPilot";SessionState.SetBool("N01Review",true);EditorSceneManager.OpenScene("Assets/Scenes/CQBFlow.unity");EditorApplication.isPlaying=true;}
    static void Tick()
    {
        if(started){if(EditorApplication.timeSinceStartup>deadline){report.failure="Watchdog timeout";Save();EditorApplication.Exit(3);}return;}
        if(!SessionState.GetBool("N01Review",false)||!EditorApplication.isPlaying)return;
        if(deadline==0)deadline=EditorApplication.timeSinceStartup+900;
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if(g!=null&&g.LayoutBrowser!=null&&!g.LayoutBrowser.Busy&&g.LayoutBrowser.Active!=null)
        {started=true;SessionState.SetBool("N01Review",false);Directory.CreateDirectory(Output);report=new Report();g.StartCoroutine(Guard(Review(g)));}
    }
    // Flatten child enumerators so an error in any layer is retained, not silently skipped.
    static IEnumerator Guard(IEnumerator root)
    {
        var stack=new Stack<IEnumerator>();stack.Push(root);
        while(stack.Count>0)
        {
            bool more=false;object current=null;
            try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){report.failure=e.ToString();Save();EditorApplication.Exit(2);yield break;}
            if(!more){stack.Pop();continue;}var nested=current as IEnumerator;if(nested!=null)stack.Push(nested);else yield return current;
        }
    }
    static void Save()=>File.WriteAllText(Path.Combine(Output,"review.json"),JsonUtility.ToJson(report,true));
    static void CheckIt(string id,bool pass,string detail)
    {report.checks.Add(new Check{id=id,passed=pass,detail=detail});Save();if(!pass)throw new Exception(id+": "+detail);}
    static float Length(CQBRobotNavigation.Grid grid,List<int> path)
    {float n=0;for(int i=1;i<path.Count;i++)n+=Vector3.Distance(grid.Point(path[i-1]),grid.Point(path[i]));return n;}
    // Independent Dijkstra: dense O(V^2) selection, explicit adjacency, no heuristic or shared queue.
    static float Dijkstra(CQBRobotNavigation.Grid g,int source,int target)
    {
        var d=Enumerable.Repeat(float.PositiveInfinity,g.free.Length).ToArray();var closed=new bool[g.free.Length];d[source]=0;
        for(int k=0;k<g.free.Length;k++)
        {
            int u=-1;for(int i=0;i<d.Length;i++)if(!closed[i]&&g.free[i]&&(u<0||d[i]<d[u]))u=i;
            if(u<0||float.IsPositiveInfinity(d[u]))break;if(u==target)return d[u];closed[u]=true;
            for(int v=0;v<d.Length;v++)
            {
                int dx=Math.Abs(u%g.width-v%g.width),dz=Math.Abs(u/g.width-v/g.width);
                if(v==u||!g.free[v]||dx>1||dz>1)continue;
                if(dx==1&&dz==1&&(!g.free[(u/g.width)*g.width+v%g.width]||!g.free[(v/g.width)*g.width+u%g.width]))continue;
                d[v]=Mathf.Min(d[v],d[u]+g.cell*Mathf.Sqrt(dx*dx+dz*dz));
            }
        }
        return float.PositiveInfinity;
    }
    static void Calibration(CQBRobotNavigation robot)
    {
        int expanded;
        var g=new CQBRobotNavigation.Grid{width=4,height=3,cell=1,free=Enumerable.Repeat(true,12).ToArray()};
        var p=CQBRobotNavigation.Search(g,0,11,null,out expanded);
        CheckIt("open_grid_analytic_cost",Mathf.Abs(Length(g,p)-(2*Mathf.Sqrt(2)+1))<1e-5,"Two diagonals and one axial edge.");
        var corner=new CQBRobotNavigation.Grid{width=2,height=2,cell=1,free=new[]{true,false,false,true}};
        CheckIt("diagonal_no_corner_cut",CQBRobotNavigation.Search(corner,0,3,null,out expanded).Count==0,"Diagonal corner crossing is forbidden.");
        g.free[0]=false;CheckIt("blocked_start",CQBRobotNavigation.Search(g,0,11,null,out expanded).Count==0,"Occupied endpoint is not moved to a convenient alternative.");
        var random=new System.Random(271828);
        for(int n=0;n<30;n++)
        {
            var small=new CQBRobotNavigation.Grid{width=7,height=6,cell=.2f,free=Enumerable.Range(0,42).Select(i=>random.NextDouble()>.25).ToArray()};small.free[0]=small.free[41]=true;
            var route=CQBRobotNavigation.Search(small,0,41,null,out expanded);float expected=Dijkstra(small,0,41);
            CheckIt("dijkstra_cost_"+n,float.IsPositiveInfinity(expected)?route.Count==0:route.Count>0&&Mathf.Abs(Length(small,route)-expected)<1e-5,"Seeded known-grid graph; independent dense shortest-path implementation.");
        }
        var wall=GameObject.CreatePrimitive(PrimitiveType.Cube);wall.transform.position=new Vector3(500,.5f,500);wall.transform.localScale=new Vector3(.1f,1,3);Physics.SyncTransforms();
        CheckIt("capsule_wall_occupancy",robot.Occupied(new Vector3(500,.13f,500),.23f),"Known box blocks a volume sample.");
        CheckIt("capsule_empty_occupancy",!robot.Occupied(new Vector3(502,.13f,500),.23f),"Known empty space outside scene.");
        var floor=GameObject.CreatePrimitive(PrimitiveType.Cube);floor.transform.position=new Vector3(500,0,500);floor.transform.localScale=new Vector3(8,.2f,8);Physics.SyncTransforms();
        // EdgeFree uses scene floor support; test the sweep directly in the isolated fixture.
        bool sweep=Physics.CapsuleCastAll(new Vector3(499,.36f,500),new Vector3(499,.60f,500),.23f,Vector3.right,2,~0,QueryTriggerInteraction.Ignore).Any(h=>h.collider==wall.GetComponent<Collider>());
        CheckIt("swept_volume_known_wall",sweep,"A two-meter segment must hit the known wall.");
        var agent=new GameObject("Calibration_KinematicAgent");agent.transform.position=new Vector3(499,.13f,500);
        var cc=agent.AddComponent<CharacterController>();cc.radius=.20f;cc.height=.70f;cc.center=Vector3.up*.35f;cc.skinWidth=.002f;cc.stepOffset=0;cc.minMoveDistance=0;
        Physics.SyncTransforms();var flags=cc.Move(Vector3.right*2);Physics.SyncTransforms();
        CheckIt("controller_blocks_known_wall",(flags&CollisionFlags.Sides)!=0&&agent.transform.position.x<499.76f&&agent.transform.position.x>499.70f,"Measured stop before wall, not a teleported goal.");
        cc.enabled=false;agent.transform.position=new Vector3(497,.13f,500);cc.enabled=true;Physics.SyncTransforms();flags=cc.Move(Vector3.forward*.4f);Physics.SyncTransforms();
        CheckIt("controller_executes_free_motion",Mathf.Abs(agent.transform.position.z-500.4f)<.002f&&(flags&CollisionFlags.Sides)==0,"Known free segment and expected final position.");
        UnityEngine.Object.DestroyImmediate(agent);
        UnityEngine.Object.DestroyImmediate(floor);UnityEngine.Object.DestroyImmediate(wall);Physics.SyncTransforms();
    }
    static IEnumerator Review(CQBLevelGenerator generator)
    {
        var robot=generator.GetComponent<CQBRobotNavigation>();if(robot==null)robot=generator.gameObject.AddComponent<CQBRobotNavigation>();robot.FastExecution=true;
        Calibration(robot);
        var inputs=JsonUtility.FromJson<Inputs>(File.ReadAllText(Path.Combine(Root,"inputs.json")));
        foreach(var item in inputs.cases)
        {
            string folder=Path.Combine(Output,item.caseId);Directory.CreateDirectory(folder);
            var record=new Case{caseId=item.caseId,algorithm=item.algorithm,seed=item.seed,hash=item.input_sha256,status="loading"};report.cases.Add(record);Save();
            var bytes=File.ReadAllBytes(Path.Combine(Root,item.path));CheckIt("input_hash_"+item.caseId,CQBLayoutBrowser.Hash(bytes)==item.input_sha256,"Prespecified retained response.");
            generator.LayoutBrowser.SetEvaluationLock(false);yield return generator.LayoutBrowser.Load(bytes,"N01_prespecified_retained_input",false);yield return null;
            bool admitted=generator.LayoutBrowser.Active!=null&&generator.LayoutBrowser.Active.hash==item.input_sha256;
            if(!admitted){record.status="input_rejected";File.WriteAllText(Path.Combine(folder,"rejection.json"),JsonUtility.ToJson(record,true));Save();continue;}
            yield return robot.Evaluate(folder,item.caseId);
            record.status=robot.Last!=null?robot.Last.status:"instrument_no_result";Save();
            // Postconditions protect the existing desktop rig and protocols.
            CheckIt("state_restored_"+item.caseId,!robot.Running&&!generator.DesktopProbeActive&&generator.DesktopPlayer.gameObject.activeSelf,"Original player restored after both states.");
            CheckIt("paired_records_"+item.caseId,File.Exists(Path.Combine(folder,"closed/episode.json"))&&File.Exists(Path.Combine(folder,"open/episode.json")),"Both states retained, including no-path or execution failures.");
        }
        report.completed=true;Save();EditorApplication.Exit(0);
    }
}
#endif
