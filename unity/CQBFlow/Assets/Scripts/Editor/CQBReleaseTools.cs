#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEditor.Build.Reporting;
using UnityEngine;

// Build/verification adapter for the portable delivery only.
[InitializeOnLoad]
public static class CQBReleaseTools
{
    const string ScenePath="Assets/Scenes/CQBFlow.unity";
    const string Pending="CQBPortable.BatchPending";
    static CQBReleaseTools(){EditorApplication.update+=Tick;}
    static string Arg(string key,string fallback)
    {var args=Environment.GetCommandLineArgs();for(int i=0;i+1<args.Length;i++)if(args[i]==key)return args[i+1];return fallback;}
    static void EnsureFolder(string name){if(!Directory.Exists(name))Directory.CreateDirectory(name);}
    static Material Material(string path,Color color)
    {
        var m=AssetDatabase.LoadAssetAtPath<Material>(path);
        if(m==null){m=new Material(Shader.Find("Standard"));AssetDatabase.CreateAsset(m,path);}
        m.color=color;m.SetFloat("_Glossiness",.12f);return m;
    }
    static void Part(Transform parent,string name,PrimitiveType type,Vector3 pos,Vector3 scale,Material mat)
    {
        var go=GameObject.CreatePrimitive(type);go.name=name;go.transform.SetParent(parent,false);
        go.transform.localPosition=pos;go.transform.localScale=scale;go.GetComponent<Renderer>().sharedMaterial=mat;
        UnityEngine.Object.DestroyImmediate(go.GetComponent<Collider>());
    }
    [MenuItem("Tools/CQB/Portable/Preparar escena")]
    public static void Prepare()
    {
        if(EditorApplication.isPlaying)throw new InvalidOperationException("Preparar fuera de Play.");
        EnsureFolder("Assets/Scenes");EnsureFolder("Assets/Materials");EnsureFolder("Assets/Resources");AssetDatabase.Refresh();
        var red=Material("Assets/Materials/PortableOccupant.mat",new Color(.45f,.12f,.13f));
        var dark=Material("Assets/Materials/PortableDark.mat",new Color(.18f,.22f,.25f));
        var actor=new GameObject("CQBSoldierOccupantVisual");
        try
        {
            var visual=new GameObject("SoldierVisual");visual.transform.SetParent(actor.transform,false);
            Part(visual.transform,"Torso",PrimitiveType.Capsule,new Vector3(0,.98f,0),new Vector3(.45f,.43f,.29f),red);
            Part(visual.transform,"Head",PrimitiveType.Sphere,new Vector3(0,1.58f,0),new Vector3(.30f,.34f,.30f),dark);
            foreach(float side in new[]{-1f,1f})
            {
                Part(visual.transform,"Leg",PrimitiveType.Cube,new Vector3(side*.12f,.39f,0),new Vector3(.18f,.78f,.22f),dark);
                Part(visual.transform,"Arm",PrimitiveType.Capsule,new Vector3(side*.27f,.96f,0),new Vector3(.13f,.30f,.13f),red);
            }
            actor.AddComponent<CQBSoldierOccupant>();var col=actor.AddComponent<CapsuleCollider>();
            col.radius=CQBSoldierPopulation.Radius;col.height=CQBSoldierPopulation.Height;col.center=Vector3.up*col.height*.5f;
            PrefabUtility.SaveAsPrefabAsset(actor,"Assets/Resources/CQBSoldierOccupantVisual.prefab");
        }
        finally{UnityEngine.Object.DestroyImmediate(actor);}
        var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        var light=new GameObject("Directional Light").AddComponent<Light>();light.type=LightType.Directional;light.transform.rotation=Quaternion.Euler(45,-30,0);
        var camera=new GameObject("Main Camera").AddComponent<Camera>();camera.tag="MainCamera";camera.transform.position=new Vector3(10,18,-8);camera.transform.rotation=Quaternion.Euler(45,0,0);camera.gameObject.AddComponent<AudioListener>();
        var g=new GameObject("LevelGenerator").AddComponent<CQBLevelGenerator>();
        g.enableLayoutBrowser=true;g.useOfflineFixture=true;g.offlineFixture=Resources.Load<TextAsset>("CQBDesktopFixtureActual");
        g.autoConfigureTrainingProfile=false;g.enableDesktopTrainingRig=true;g.finish3DScene=true;
        g.usePlayerPrefab=false;g.spawnTrainedAgent=false;g.showTacticalMarkersIn3D=false;g.showFunnelMarkersOnPlan=false;
        EditorSceneManager.SaveScene(scene,ScenePath);EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(ScenePath,true)};
        PlayerSettings.companyName="CQBResearchPortable";PlayerSettings.productName="CQBFlowPortable";
        AssetDatabase.SaveAssets();Debug.Log("[CQB_PORTABLE] Scene and procedural visual prepared.");
    }
    [MenuItem("Tools/CQB/Portable/Compilar escritorio")]
    public static void BuildDesktop()
    {
        Prepare();string path=Arg("-cqb-build",Path.GetFullPath("Builds/CQBFlow/CQBFlow.exe"));
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions{scenes=new[]{ScenePath},locationPathName=path,target=BuildTarget.StandaloneWindows64,options=BuildOptions.None});
        var result=new BuildResult{success=report.summary.result==UnityEditor.Build.Reporting.BuildResult.Succeeded,
            errors=report.summary.totalErrors,warnings=report.summary.totalWarnings,bytes=report.summary.totalSize};
        File.WriteAllText(Path.Combine(Path.GetDirectoryName(path),"build_result.json"),JsonUtility.ToJson(result,true));
        if(!result.success)throw new Exception("Build failed: "+report.summary.result);
    }
    [Serializable] class BuildResult {public bool success;public int errors,warnings;public ulong bytes;}
    public static void RunChecks()
    {
        if(!File.Exists(ScenePath)||AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Resources/CQBSoldierOccupantVisual.prefab")==null)
            throw new InvalidOperationException("Faltan escena o recursos de la entrega; ejecutar Prepare de forma explícita.");
        EditorSceneManager.OpenScene(ScenePath,OpenSceneMode.Single);
        SessionState.SetString("CQBPortable.Report",Arg("-cqb-report",Path.GetFullPath("verification_local/unity_editor.json")));
        SessionState.SetString("CQBPortable.Api",Arg("-cqb-api",""));SessionState.SetBool(Pending,true);SessionState.SetBool(Pending+"Started",false);
        EditorApplication.isPlaying=true;
    }
    static void Tick()
    {
        if(!SessionState.GetBool(Pending,false)||!EditorApplication.isPlaying||SessionState.GetBool(Pending+"Started",false))return;
        var g=UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();if(g==null)return;
        SessionState.SetBool(Pending+"Started",true);
        g.StartCoroutine(CQBPortableSmoke.Run(SessionState.GetString("CQBPortable.Report",""),SessionState.GetString("CQBPortable.Api",""),passed=>{
            SessionState.SetBool(Pending,false);EditorApplication.isPlaying=false;EditorApplication.Exit(passed?0:1);
        }));
    }
}
#endif
