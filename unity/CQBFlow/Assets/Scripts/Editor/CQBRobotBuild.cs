#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;
public static class CQBRobotBuild
{
    [Serializable] class Result {public bool success;public int errors,warnings;public ulong bytes;}
    public static void Run()
    {
        PlayerSettings.companyName="CQBResearch";PlayerSettings.productName="CQB_N01";
        string path=Environment.GetEnvironmentVariable("CQB_N01_BUILD");if(string.IsNullOrEmpty(path))throw new Exception("Missing CQB_N01_BUILD");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions{scenes=new[]{"Assets/Scenes/CQBFlow.unity"},locationPathName=path,target=BuildTarget.StandaloneWindows64,options=BuildOptions.None});
        var result=new Result{success=report.summary.result==BuildResult.Succeeded,errors=report.summary.totalErrors,warnings=report.summary.totalWarnings,bytes=report.summary.totalSize};
        File.WriteAllText(Path.Combine(Path.GetDirectoryName(path),"build_result.json"),JsonUtility.ToJson(result,true));if(!result.success)throw new Exception("Build failed");
    }
}
#endif
