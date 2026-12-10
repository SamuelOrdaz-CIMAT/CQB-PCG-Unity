using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

// Explicit command-line adapter; normal launches never run a batch or quit.
public sealed class CQBRobotBatch : MonoBehaviour
{
    [Serializable] public class Entry {public string caseId,path,input_sha256,algorithm;public int seed;}
    [Serializable] public class Inputs {public Entry[] cases;}
    [Serializable] public class Result {public string revision=CQBRobotNavigation.Revision,error,utc=DateTime.UtcNow.ToString("o");public bool completed;public int requests,pairedRecords,openSuccesses,closedSuccesses;}
    string root,output;bool started;float until;
    public static string Argument(string key)
    {var args=Environment.GetCommandLineArgs();for(int i=0;i+1<args.Length;i++)if(args[i]==key)return args[i+1];return null;}
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Install(){if(!string.IsNullOrEmpty(Argument("--n01-root")))new GameObject("N01_ExplicitBatch").AddComponent<CQBRobotBatch>();}
    void Start(){root=Argument("--n01-root");output=Argument("--n01-output");until=Time.realtimeSinceStartup+180;if(string.IsNullOrEmpty(output))throw new ArgumentException("--n01-output is required");Directory.CreateDirectory(output);}
    void Update()
    {
        if(started)return;var g=FindObjectOfType<CQBLevelGenerator>();
        if(g!=null&&g.LayoutBrowser!=null&&!g.LayoutBrowser.Busy&&g.LayoutBrowser.Active!=null){started=true;StartCoroutine(Guard(Run(g)));}
        else if(Time.realtimeSinceStartup>until){File.WriteAllText(Path.Combine(output,"batch.json"),JsonUtility.ToJson(new Result{error="Initialization timeout"},true));Application.Quit(2);started=true;}
    }
    IEnumerator Guard(IEnumerator routine)
    {
        var stack=new Stack<IEnumerator>();stack.Push(routine);
        while(stack.Count>0)
        {
            bool next=false;object value=null;
            try{next=stack.Peek().MoveNext();if(next)value=stack.Peek().Current;}
            catch(Exception e){File.WriteAllText(Path.Combine(output,"batch.json"),JsonUtility.ToJson(new Result{error=e.ToString()},true));Application.Quit(2);yield break;}
            if(!next){stack.Pop();continue;}var nested=value as IEnumerator;if(nested!=null)stack.Push(nested);else yield return value;
        }
    }
    IEnumerator Run(CQBLevelGenerator g)
    {
        var result=new Result();var robot=g.GetComponent<CQBRobotNavigation>();if(robot==null)robot=g.gameObject.AddComponent<CQBRobotNavigation>();robot.FastExecution=true;
        var inputs=JsonUtility.FromJson<Inputs>(File.ReadAllText(Path.Combine(root,"inputs.json")));
        foreach(var entry in inputs.cases)
        {
            result.requests++;var bytes=File.ReadAllBytes(Path.Combine(root,entry.path));if(CQBLayoutBrowser.Hash(bytes)!=entry.input_sha256)throw new Exception("Input hash: "+entry.caseId);
            g.LayoutBrowser.SetEvaluationLock(false);yield return g.LayoutBrowser.Load(bytes,"N01_explicit_batch",false);yield return null;
            if(g.LayoutBrowser.Active==null||g.LayoutBrowser.Active.hash!=entry.input_sha256)throw new Exception("Input not admitted: "+entry.caseId);
            string folder=Path.Combine(output,entry.caseId);yield return robot.Evaluate(folder,entry.caseId);
            var open=JsonUtility.FromJson<CQBRobotNavigation.Episode>(File.ReadAllText(Path.Combine(folder,"open/episode.json")));
            var closed=JsonUtility.FromJson<CQBRobotNavigation.Episode>(File.ReadAllText(Path.Combine(folder,"closed/episode.json")));
            result.pairedRecords++;if(open.success)result.openSuccesses++;if(closed.success)result.closedSuccesses++;
            File.WriteAllText(Path.Combine(output,"batch.json"),JsonUtility.ToJson(result,true));
        }
        result.completed=true;File.WriteAllText(Path.Combine(output,"batch.json"),JsonUtility.ToJson(result,true));Application.Quit(0);
    }
}
