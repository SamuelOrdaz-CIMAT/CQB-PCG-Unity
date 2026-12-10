using UnityEngine;
using UnityEngine.Networking;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Reflection;

// ==========================================
// 1) CLASES PARA DESERIALIZAR EL JSON API
// ==========================================

[System.Serializable]
public class CQBRoom
{
    public int id;
    public float x;
    public float y;
    public float w;
    public float h;
    public bool nested;
    public int host_id;
    public string room_type;
}

[System.Serializable]
public class CQBCorridor
{
    public float x;
    public float y;
    public float w;
    public float h;
    public string orientation;
    public string type;
}

[System.Serializable]
public class CQBDoor
{
    public string id;
    public int room_id;
    public string wall;
    public string axis;
    public float pos;
    public float x;
    public float y;
    public string type;
    public bool forced;
    public float width;
    public float height;
}

[System.Serializable]
public class CQBLevelData
{
    public bool ok;
    public bool request_completed;
    public bool generated;
    public bool accepted;
    public string schema_version;
    public string evaluation_contract_version;
    public string timestamp_utc;
    public string error;
    public CQBParams @params;
    public CQBStats stats;
    public CQBMetrics metrics;
    public CQBRadarAxes radar_axes;
    public CQBMeta meta;
    public CQBReferenceImage reference_image;
    public CQBRoom[] rooms;
    public CQBCorridor[] corridors;
    public CQBDoor[] doors;
    public CQBFunnelEvent[] funnel_events;
    public CQBFunnelSummary funnel_summary;
}

[System.Serializable]
public class CQBRadarAxes
{
    public float exposure_balance;
    public float topological_complexity;
    public float spatial_richness;
    public float corridor_coherence;
}

[System.Serializable]
public class CQBMeta
{
    public string algorithm;
    public string algo;
    public string map_id;
    public string title;
    public string source;
    public string source_path;
}

[System.Serializable]
public class CQBReferenceImage
{
    public string id;
    public string path;
    public string url;
    public string mime;
    public string base64;
}

[System.Serializable]
public class CQBFunnelEvent
{
    public string door;
    public int room;
    public string wall;
    public string axis;
    public float tx;
    public float ty;
    public float ex;
    public float ey;
    public float depth;
    public float dominated;
    public float severity;
    public float sentry_x;
    public float sentry_y;
    public bool on_enfilade;
    public float enfilade_len;
    public string enfilade_kind;
    public float enf_x1;
    public float enf_y1;
    public float enf_x2;
    public float enf_y2;
    public bool pertinent;
    public bool primary;
}

[System.Serializable]
public class CQBFunnelSummary
{
    public int doors_evaluated;
    public int pertinent_count;
    public int enfilade_cross;
    public int enfilade_through;
    public bool has_primary;
    public string primary_kind;
    public float max_severity;
}

[System.Serializable]
public class CQBPipelineRequest
{
    public string command;
    public string algo;
    public int count;
    public int base_seed;
    public bool strict;
    public float min_score;
    public int max_retries;
    public string instruction;
}

[System.Serializable]
public class CQBPipelineItem
{
    public int index;
    public string map_id;
    public long seed;
    public string json_path;
    public string image_path;
    public string image_url;
    public bool strict_pass;
    public float tactical_score;
}

[System.Serializable]
public class CQBPipelineResponse
{
    public bool ok;
    public string command;
    public string algo;
    public int count;
    public string output_root;
    public CQBPipelineItem[] items;
    public string error;
}

[System.Serializable]
public class CQBSavedMapItem
{
    public string path;
    public string algo;
    public string map_id;
    public string title;
    public long seed;
    public bool strict_pass;
    public float tactical_score;
    public string image_path;
    public string image_url;
}

[System.Serializable]
public class CQBSavedMapsResponse
{
    public bool ok;
    public int count;
    public CQBSavedMapItem[] items;
}

[System.Serializable]
public class CQBParams
{
    public float MAP_SIZE;
    public float MIN_ROOM_SIZE;
    public float MAX_ROOM_SIZE;
    public float CORRIDOR_WIDTH_TRUNK;
    public float CORRIDOR_WIDTH_BRANCH;
    public float DOOR_WIDTH;
    public bool strict;
    public float min_score;
    public int max_retries;
}

[System.Serializable]
public class CQBStats
{
    public int room_count;
    public int door_count;
    public int corridor_count;
    public long seed;
    public int attempts;
    public bool generated;
    public bool evaluable;
    public bool metrics_evaluable;
    public bool quality_evaluable;
    public bool valid_computational;
    public bool valid_scenario;
    public bool accepted;
    public bool is_valid_academic;
    public bool strict_pass;
    public bool scenario_pass;
    public CQBScenarioReport scenario_report;
    public float tactical_score;
    public string failure_reason;
}

[System.Serializable]
public class CQBScenarioReport
{
    public bool enabled;
    public string scenario;
    public string difficulty;
    public string funnel_kind;
    public int target_funnels;
    public int actual_funnels;
    public int total_pertinent_funnels;
    public bool pass;
    public string reason;
}

[System.Serializable]
public class CQBMetrics
{
    // Current API metrics.
    public float m_combat_exposure;
    public float m_topological_complexity;
    public float m_spatial_complexity;
    public float m_cycle_complexity;
    public float m_choke_pressure;
    public float m_repair_burden;
    public float e_space_ratio;
    public float e_corridor_coherence;
    public float m_funnel_exp;
    public float m_los_risk;
    public float m_room_elongation;
    public float m_cycles;
    public float _raw_funnel_exp;
    public float _raw_los_risk;
    public float _raw_elongation;
    public float _raw_mean_depth;
    public float _raw_between_max;
    public float _raw_choke_pressure_max;
    public int _raw_geo_choke_count;
    public int _raw_cycle_count;
    public float _raw_repair_burden;
    public float _raw_rejection_ratio;

    // Legacy fields kept so old JSON exports still deserialize.
    public float m_density;
    public float m_choke;
    public float m_funnel;
    public float m_nested;
    public float m_depth;
    public float m_mean_depth;
    public float m_between_max;
    public float m_dsi;
    public float e_useful;
    public float e_circulation;
    public float e_comp;
    public float e_area_cv;
    public float e_door_access;
    public int rooms;
    public int corridors;
    public int doors;
}


// ==========================================
// 2) GENERADOR PRINCIPAL
// ==========================================

public enum CQBAlgorithm
{
    // Legacy serialized values kept so old scenes do not lose data.
    BSP,
    Partition,
    Grammar
}

public class CQBLevelGenerator : MonoBehaviour
{
    [Header("ConexiÃ³n Python API")]
    public string healthUrl = "http://127.0.0.1:5000/health";
    public string apiUrl = "http://127.0.0.1:5000/generate";
    
    [Tooltip("Motor runtime fijo en Python: Shape Grammar")]
    public CQBAlgorithm selectedAlgorithm = CQBAlgorithm.Grammar;

    [Header("Prueba de escritorio sin API")]
    public bool useOfflineFixture = true;
    public bool enableLayoutBrowser = true;
    CQBLayoutBrowser layoutBrowser;
    public CQBLayoutBrowser LayoutBrowser => layoutBrowser;
    public TextAsset offlineFixture;
    string offlineFixtureSha256 = "";

    [Header("Opciones de Solicitud API")]
    public bool useStrictMode = true;
    [Range(0.0f, 1.0f)] public float strictMinScore = 0.40f;
    [Min(1)] public int strictMaxRetries = 80;
    public bool useFixedSeed = false;
    public int fixedSeed = 12345;
    [TextArea(2, 4)] public string generationInstruction = "";
    public bool useScenarioControl = false;
    [Min(20.0f)] public float scenarioMapSizeMeters = 20.0f;
    public string scenarioName = "fatal_funnel";
    [Min(0)] public int targetFunnelCount = 1;
    public string scenarioDifficulty = "novice";
    public string funnelKind = "cross";
    public bool requestReferenceImage = true;
    public bool requestImageAsBase64 = true;
    [Tooltip("Para Play Mode: fuerza requests rapidas sin strict largo y usa imagen por URL/path.")]
    public bool realtimePreviewMode = true;
    [Min(1)] public int realtimeRequestTimeoutSeconds = 75;

    [Header("Pipeline Command (batch export)")]
    public string pipelineUrl = "http://127.0.0.1:5000/pipeline/run";
    [Min(1)] public int pipelineBatchCount = 5;
    public bool pipelineUseBaseSeed = true;

    [Header("Saved Maps (catalog + load)")]
    public string mapsListUrl = "http://127.0.0.1:5000/maps";
    public string mapLoadUrl = "http://127.0.0.1:5000/maps/load";
    public string savedMapAlgoFilter = "all";
    public string selectedSavedMapPath = "";
    public bool startWithSavedMapIfSelected = false;

    [Header("Materiales (Opcional)")]
    public Material roomMaterial;
    public Material corridorMaterial;
    public Material doorMaterial;
    public Material wallMaterial;

    [Header("Acabado de la escena 3D")]
    public bool finish3DScene = true;

    [Header("Configuracion 3D")]
    public float wallHeight = 3.0f;
    public float wallThickness = 0.2f;
    public float doorWidth = 0.9f;
    public float doorHeight = 2.1f;
    public float doorPanelThickness = 0.08f;
    public float doorOpenAngle = 95.0f;

    [Header("Camara Runtime")]
    public bool frameCameraAfterGenerate = true;
    public Camera targetCamera;
    public bool useOrthographicRuntimeCamera = true;
    public float cameraPadding = 6.0f;
    public float cameraHeight = 75.0f;

    [Header("Modo Entrenamiento")]
    public bool autoConfigureTrainingProfile = true;
    public bool enableDesktopTrainingRig = true;
    public bool showTrainingHud = true;
    public KeyCode toggleTrainingHudKey = KeyCode.F1;
    public KeyCode recenterTrainingRigKey = KeyCode.R;
    public KeyCode generateNewMapKey = KeyCode.N;
    public KeyCode interactDoorKey = KeyCode.E;
    public float playerEyeHeight = 1.65f;
    public float playerMoveSpeed = 2.4f;
    public float playerMouseSensitivity = 2.2f;
    public bool lockCursorOnRightClick = true;
    public float doorInteractDistance = 2.2f;
    public bool showRuntimeButtons = true;

    [Header("Personajes / Prefabs")]
    public bool usePlayerPrefab = false;
    public GameObject playerPrefab;
    public bool usePlayerPrefabCamera = true;
    public Transform playerSpawnOverride;
    public bool spawnTrainedAgent = false;
    public GameObject trainedAgentPrefab;
    public Transform agentSpawnOverride;
    public bool forceAgentInferenceMode = true;
    public bool autoAssignAgentTarget = true;

    [Header("Debug")]
    public bool spawnDoorVisuals = true;
    public float eps = 0.001f;

    [Header("Logs / Reporte")]
    public bool verboseLogs = true;
    public bool logPerRoom = false;
    public bool logPerDoor = false;
    public bool logUnassignedDoors = true;

    [Header("Overlay Runtime")]
    public bool showRuntimeOverlay = false;
    public bool showExtendedMetrics = true;
    public KeyCode toggleOverlayKey = KeyCode.F3;

    [Header("Analysis Panels")]
    public bool showReferenceMinimap = false;
    public bool showPlayerOnMinimap = true;
    public bool useStyledNavigationMap = true;
    public bool showTacticalMarkersIn3D = false;
    public bool showFunnelMarkersOnPlan = true;
    public KeyCode toggleReferenceKey = KeyCode.F4;
    [Range(0.16f, 0.70f)] public float minimapScreenWidthRatio = 0.24f;

    CQBNavigationMap navigationMap;
    public CQBLevelData CurrentLevelData => lastLevelData;
    public Transform DesktopPlayer => playerRig != null ? playerRig.transform : null;
    public string OfflineFixtureSha256 => offlineFixtureSha256;
    public bool DesktopProbeActive { get; set; }

    CQBLevelData lastLevelData;
    string lastOverlayText = "No level generated yet.";
    Texture2D referenceMinimapTexture;
    Material funnelLineMaterial;
    Material funnelDoorMaterial;
    Material funnelSentryMaterial;
    GameObject playerRig;
    GameObject spawnedPlayer;
    GameObject spawnedAgent;
    Camera trainingCamera;
    CharacterController trainingController;
    CQBDoorInteractable focusedDoor;
    float trainingYaw;
    float trainingPitch;
    Vector3 trainingSpawnPosition;
    Quaternion trainingSpawnRotation = Quaternion.identity;
    bool hasTrainingSpawn;
    Vector3 agentSpawnPosition;
    Quaternion agentSpawnRotation = Quaternion.identity;
    bool hasAgentSpawn;
    bool usingPlayerPrefabRuntime;
    bool levelRequestInFlight;
    int generatedMapRequestIndex;

    // Counters
    int wallSegmentsCreated = 0;
    int lintelsCreated = 0;

    void OnDestroy()
    {
        if (navigationMap != null) navigationMap.Dispose();
    }

    void Start()
    {
        if (enableLayoutBrowser)
        {
            layoutBrowser = GetComponent<CQBLayoutBrowser>();
            if (layoutBrowser == null) layoutBrowser = gameObject.AddComponent<CQBLayoutBrowser>();
            if (GetComponent<CQBDesktopActivity>() == null) gameObject.AddComponent<CQBDesktopActivity>();
            layoutBrowser.Initialize(this);
            var desktopInterface=GetComponent<CQBDesktopInterface>();
            if(desktopInterface==null)desktopInterface=gameObject.AddComponent<CQBDesktopInterface>();
            desktopInterface.Initialize(this);
            return;
        }
        if (useOfflineFixture)
        {
            // Isolate the geometry/door test from live generation and learned agents.
            autoConfigureTrainingProfile = false;
            usePlayerPrefab = false;
            spawnTrainedAgent = false;
            enableDesktopTrainingRig = true;
            showTacticalMarkersIn3D = false;
            showFunnelMarkersOnPlan = false;
            showReferenceMinimap = true;
            showRuntimeOverlay = false;
            showRuntimeButtons = false;
            LoadOfflineFixture();
            return;
        }

        if (autoConfigureTrainingProfile)
            ConfigureFatalFunnelNoviceScenario();

        if (startWithSavedMapIfSelected && !string.IsNullOrWhiteSpace(selectedSavedMapPath))
        {
            StartCoroutine(RequestSavedMapFromAPI(selectedSavedMapPath));
            return;
        }

        StartCoroutine(RequestLevelFromAPI(BuildRequestUrl(selectedAlgorithm)));
    }

    public void LoadOfflineFixture()
    {
        if (layoutBrowser != null && !layoutBrowser.AcceptingLoad) { layoutBrowser.ReloadActive(); return; }
        if (!Application.isPlaying)
        {
            Debug.LogWarning("La carga de prueba se realiza en Play Mode.");
            return;
        }
        TextAsset source = offlineFixture != null
            ? offlineFixture : Resources.Load<TextAsset>("CQBDesktopFixtureActual");
        if (source == null)
        {
            Debug.LogError("Falta Resources/CQBDesktopFixtureActual.json. No se solicitara un mapa a la API.");
            return;
        }
        using (var sha = System.Security.Cryptography.SHA256.Create())
            offlineFixtureSha256 = BitConverter.ToString(sha.ComputeHash(source.bytes)).Replace("-", "").ToLowerInvariant();
        Debug.Log($"[CQB_DESKTOP_FIXTURE] Archivo={source.name} SHA256={offlineFixtureSha256}. Entrada conservada, no generacion nueva ni caso CQB validado.");
        GenerateLevelFromJSON(source.text);
    }

    public void LoadDesktopJson(byte[] bytes)
    {
        offlineFixtureSha256 = CQBLayoutBrowser.Hash(bytes);
        GenerateLevelFromJSON(System.Text.Encoding.UTF8.GetString(bytes));
    }

    public void SetDesktopSpawn(Vector3 position)
    {
        trainingSpawnPosition = position;
        hasTrainingSpawn = true;
        if (navigationMap != null) navigationMap.Invalidate();
    }

    string AlgorithmToApiParam(CQBAlgorithm algorithm)
    {
        return "shape_grammar";
    }

    string BuildRequestUrl(CQBAlgorithm algorithm)
    {
        string algoParam = AlgorithmToApiParam(algorithm);
        bool strictForRequest = useStrictMode && !realtimePreviewMode;
        bool base64ForRequest = requestImageAsBase64 && !realtimePreviewMode;
        var query = new List<string>
        {
            $"algo={algoParam}"
        };

        if (strictForRequest)
        {
            query.Add("strict=true");
            query.Add($"min_score={strictMinScore.ToString(System.Globalization.CultureInfo.InvariantCulture)}");
            query.Add($"max_retries={Mathf.Max(1, strictMaxRetries)}");
        }
        else if (useScenarioControl)
        {
            query.Add($"max_retries={Mathf.Max(1, strictMaxRetries)}");
        }

        if (useFixedSeed)
        {
            query.Add($"seed={fixedSeed}");
        }

        if (useScenarioControl && scenarioMapSizeMeters > 0.0f)
        {
            query.Add($"map_size={scenarioMapSizeMeters.ToString(System.Globalization.CultureInfo.InvariantCulture)}");
        }

        if (!string.IsNullOrWhiteSpace(generationInstruction))
        {
            query.Add($"instruction={UnityWebRequest.EscapeURL(generationInstruction)}");
        }

        if (useScenarioControl)
        {
            query.Add($"scenario={UnityWebRequest.EscapeURL(scenarioName)}");
            query.Add($"target_funnels={Mathf.Max(0, targetFunnelCount)}");
            query.Add($"difficulty={UnityWebRequest.EscapeURL(scenarioDifficulty)}");
            query.Add($"funnel_kind={UnityWebRequest.EscapeURL(funnelKind)}");
        }

        if (requestReferenceImage)
        {
            query.Add("include_image=true");
            query.Add($"image_mode={(base64ForRequest ? "base64" : "path")}");
        }

        return $"{apiUrl}?{string.Join("&", query.ToArray())}";
    }

    public void GenerateMapWithAlgorithm(CQBAlgorithm algorithm)
    {
        selectedAlgorithm = CQBAlgorithm.Grammar;

        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para generar mapas desde el editor.");
            return;
        }

        StartCoroutine(RequestLevelFromAPI(BuildRequestUrl(selectedAlgorithm)));
    }

    public void RegenerateCurrentMap()
    {
        GenerateMapWithAlgorithm(selectedAlgorithm);
    }

    public void ConfigureFatalFunnelNoviceScenario()
    {
        healthUrl = "http://127.0.0.1:5000/health";
        apiUrl = "http://127.0.0.1:5000/generate";
        pipelineUrl = "http://127.0.0.1:5000/pipeline/run";
        mapsListUrl = "http://127.0.0.1:5000/maps";
        mapLoadUrl = "http://127.0.0.1:5000/maps/load";
        selectedAlgorithm = CQBAlgorithm.Grammar;
        useScenarioControl = true;
        scenarioMapSizeMeters = 20.0f;
        scenarioName = "fatal_funnel";
        targetFunnelCount = 1;
        scenarioDifficulty = "novice";
        funnelKind = "cross";
        generationInstruction = "";
        useStrictMode = false;
        strictMaxRetries = 120;
        useFixedSeed = true;
        fixedSeed = 1000;
        requestReferenceImage = true;
        requestImageAsBase64 = false;
        realtimePreviewMode = true;
        savedMapAlgoFilter = "shape_grammar";
        enableDesktopTrainingRig = true;
        showTrainingHud = true;
        showRuntimeOverlay = false;
        showReferenceMinimap = false;
        showTacticalMarkersIn3D = false;
        showFunnelMarkersOnPlan = true;
        useOrthographicRuntimeCamera = false;
    }

    public void GenerateFatalFunnelNoviceMap()
    {
        if (levelRequestInFlight)
        {
            Debug.LogWarning("Ya hay una solicitud de mapa en curso.");
            return;
        }

        ConfigureFatalFunnelNoviceScenario();

        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para generar el escenario Fatal Funnel Novatos.");
            return;
        }

        StartCoroutine(RequestLevelFromAPI(BuildRequestUrl(selectedAlgorithm)));
    }

    public void GenerateAnotherTrainingMap()
    {
        if (layoutBrowser != null) { layoutBrowser.GenerateNext(); return; }
        if (useOfflineFixture)
        {
            LoadOfflineFixture();
            return;
        }
        if (levelRequestInFlight)
        {
            Debug.LogWarning("Ya hay una solicitud de mapa en curso.");
            return;
        }

        bool keepReferencePlanVisible = showReferenceMinimap;
        ConfigureFatalFunnelNoviceScenario();
        showReferenceMinimap = keepReferencePlanVisible;
        generatedMapRequestIndex++;
        fixedSeed = 1000 + (generatedMapRequestIndex * 1000);

        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para generar otro mapa.");
            return;
        }

        StartCoroutine(RequestLevelFromAPI(BuildRequestUrl(selectedAlgorithm)));
    }

    public void ToggleReferencePlan()
    {
        showReferenceMinimap = !showReferenceMinimap;
    }

    public void RunFatalFunnelNoviceBatch()
    {
        ConfigureFatalFunnelNoviceScenario();

        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para ejecutar el batch Fatal Funnel Novatos.");
            return;
        }

        StartCoroutine(RequestBatchPipelineCommand());
    }

    public void TestApiConnection()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para probar la conexion con la API.");
            return;
        }

        StartCoroutine(RequestApiHealth());
    }

    public void RunBatchPipelineCommand()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para ejecutar el pipeline por comando.");
            return;
        }

        StartCoroutine(RequestBatchPipelineCommand());
    }

    public void ListSavedMaps()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para listar mapas guardados.");
            return;
        }

        StartCoroutine(RequestSavedMapsList());
    }

    public void LoadSelectedSavedMap()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Debes estar en Play Mode para cargar un mapa guardado.");
            return;
        }

        if (string.IsNullOrWhiteSpace(selectedSavedMapPath))
        {
            Debug.LogWarning("selectedSavedMapPath esta vacio. Primero lista mapas y copia una ruta.");
            return;
        }

        StartCoroutine(RequestSavedMapFromAPI(selectedSavedMapPath));
    }

    void Update()
    {
        var desktopInterface=GetComponent<CQBDesktopInterface>();
        if(desktopInterface!=null&&desktopInterface.BlocksNavigation)return;
        if (DesktopProbeActive || (layoutBrowser != null && !layoutBrowser.CanWalk)) return;
        if (Input.GetKeyDown(KeyCode.M))
        {
            if (layoutBrowser != null) layoutBrowser.CollapseControls();
            showReferenceMinimap = true;
            if (navigationMap == null) navigationMap = new CQBNavigationMap();
            navigationMap.ToggleExpanded();
        }

        if (desktopInterface==null&&Input.GetKeyDown(toggleTrainingHudKey))
            showTrainingHud = !showTrainingHud;

        if (desktopInterface==null&&Input.GetKeyDown(toggleOverlayKey))
            showRuntimeOverlay = !showRuntimeOverlay;

        if (desktopInterface==null&&Input.GetKeyDown(toggleReferenceKey))
            showReferenceMinimap = !showReferenceMinimap;

        if (Input.GetKeyDown(recenterTrainingRigKey))
        {
            var activity=GetComponent<CQBDesktopActivity>();
            if(activity!=null&&activity.Running)activity.ResetCase("R_pressed_during_case");
            else RecenterTrainingRig();
        }

        if (Input.GetKeyDown(generateNewMapKey))
            GenerateAnotherTrainingMap();

        HandleDesktopTrainingRig();
        HandleDoorInteraction();
    }

    void OnGUI()
    {
        var desktopInterface=GetComponent<CQBDesktopInterface>();
        if(desktopInterface!=null&&desktopInterface.Hidden)return;
        if(desktopInterface!=null&&desktopInterface.BlocksNavigation)return;
        if (enableDesktopTrainingRig && trainingCamera != null && (desktopInterface==null||desktopInterface.DrawScenePrompts))
            DrawCrosshair();

        if (showTrainingHud&&desktopInterface==null)
            DrawTrainingHud();

        if (showRuntimeButtons)
            DrawRuntimeButtons();

        if (focusedDoor != null && (desktopInterface==null||desktopInterface.DrawScenePrompts))
            DrawDoorPrompt();

        if (showRuntimeOverlay&&(desktopInterface==null||desktopInterface.DrawDiagnostics))
        {
            float boxW = Mathf.Min(520f, Screen.width - 20f);
            float boxH = showExtendedMetrics ? 190f : 120f;
            GUI.color = new Color(0f, 0f, 0f, 0.58f);
            GUI.Box(new Rect(10, Screen.height - boxH - 10, boxW, boxH), "");
            GUI.color = Color.white;

            GUI.Label(new Rect(20, Screen.height - boxH, boxW - 20, boxH - 20), lastOverlayText);
        }

        if (showReferenceMinimap && (desktopInterface==null||desktopInterface.DrawMap) && (layoutBrowser == null || !layoutBrowser.HideNavigationForControls))
            DrawReferenceMinimap();
    }

    void DrawTrainingHud()
    {
        if (useOfflineFixture && useStyledNavigationMap)
        {
            if (navigationMap == null) navigationMap = new CQBNavigationMap();
            navigationMap.DrawControls(layoutBrowser!=null&&layoutBrowser.EvaluationLocked);
            return;
        }

        float boxW = Mathf.Min(430f, Screen.width - 20f);
        float boxH = 112f;
        Rect box = new Rect(10f, 10f, boxW, boxH);
        GUI.color = new Color(0f, 0f, 0f, 0.56f);
        GUI.Box(box, "");
        GUI.color = Color.white;

        string seed = lastLevelData != null && lastLevelData.stats != null ? lastLevelData.stats.seed.ToString() : "?";
        string funnel = lastLevelData != null && lastLevelData.funnel_summary != null
            ? $"{lastLevelData.funnel_summary.enfilade_cross} cross"
            : "?";
        GUI.Label(
            new Rect(20f, 20f, boxW - 20f, boxH - 16f),
            (useOfflineFixture ? "Prueba de escritorio: JSON guardado\n" : "Entrenamiento: Fatal Funnel Novatos\n") +
            $"Seed {seed} | Objetivo: {funnel}\n" +
            $"Puerta {interactDoorKey} | {(useOfflineFixture ? "Recargar" : "Nuevo mapa")} {generateNewMapKey} | Plano {toggleReferenceKey}\n" +
            $"R reiniciar | F1 HUD | F3 diagnostico"
        );
    }

    void DrawRuntimeButtons()
    {
        float buttonW = 138f;
        float buttonH = 32f;
        float gap = 8f;
        float x = 10f;
        float y = Screen.height - buttonH - 12f;

        bool previousEnabled = GUI.enabled;
        GUI.enabled = previousEnabled && !levelRequestInFlight;
        if (GUI.Button(new Rect(x, y, buttonW, buttonH), levelRequestInFlight ? "Generando..." : (useOfflineFixture ? "Recargar JSON" : "Nuevo mapa")))
            GenerateAnotherTrainingMap();

        GUI.enabled = previousEnabled;
        x += buttonW + gap;
        if (GUI.Button(new Rect(x, y, buttonW, buttonH), showReferenceMinimap ? "Ocultar plano" : "Ver plano"))
            ToggleReferencePlan();

        x += buttonW + gap;
        if (GUI.Button(new Rect(x, y, buttonW, buttonH), "Reiniciar"))
            RecenterTrainingRig();

        GUI.enabled = previousEnabled;
    }

    void DrawDoorPrompt()
    {
        if (useOfflineFixture && useStyledNavigationMap)
        {
            if (navigationMap == null) navigationMap = new CQBNavigationMap();
            var activity=GetComponent<CQBDesktopActivity>();
            string doorName=activity!=null&&activity.PreparedForActiveInput&&activity.TargetDoor==focusedDoor?"puerta D":"puerta";
            bool keep=activity!=null&&activity.ActiveCondition!=null&&activity.TargetDoor==focusedDoor&&!focusedDoor.IsAnimating&&focusedDoor.IsOpen==activity.ActiveCondition.doorOpen;
            navigationMap.DrawDoorPrompt(keep?(focusedDoor.IsOpen?"D abierta · Mantener":"D cerrada · Mantener"):$"{interactDoorKey}   {(focusedDoor.IsObstructed ? "Reintentar "+doorName : focusedDoor.IsAnimating ? "Puerta en movimiento" : focusedDoor.IsOpen ? "Cerrar "+doorName : "Abrir "+doorName)}");
            return;
        }
        float w = 180f;
        float h = 28f;
        Rect r = new Rect((Screen.width - w) * 0.5f, Screen.height * 0.62f, w, h);
        GUI.color = new Color(0f, 0f, 0f, 0.62f);
        GUI.Box(r, "");
        GUI.color = Color.white;
        string action = focusedDoor.IsOpen ? "cerrar" : "abrir";
        GUI.Label(new Rect(r.x + 10f, r.y + 5f, r.width - 20f, r.height - 8f), $"{interactDoorKey} {action} puerta");
    }

    void DrawCrosshair()
    {
        float cx = Screen.width * 0.5f;
        float cy = Screen.height * 0.5f;
        GUI.color = new Color(1f, 1f, 1f, 0.72f);
        GUI.DrawTexture(new Rect(cx - 8f, cy, 16f, 1f), Texture2D.whiteTexture);
        GUI.DrawTexture(new Rect(cx, cy - 8f, 1f, 16f), Texture2D.whiteTexture);
        GUI.color = Color.white;
    }

    public void SetDesktopView(float yaw,float pitch)
    {
        trainingYaw=yaw;trainingPitch=Mathf.Clamp(pitch,-70f,70f);
        if(playerRig!=null)playerRig.transform.rotation=Quaternion.Euler(0f,trainingYaw,0f);
        if(trainingCamera!=null)trainingCamera.transform.localRotation=Quaternion.Euler(trainingPitch,0f,0f);
    }

    void HandleDesktopTrainingRig()
    {
        if (usingPlayerPrefabRuntime)
            return;

        if (!enableDesktopTrainingRig || playerRig == null || trainingCamera == null)
            return;

        if (lockCursorOnRightClick && Input.GetMouseButtonDown(1))
            Cursor.lockState = CursorLockMode.Locked;
        if (Input.GetKeyDown(KeyCode.Escape))
            Cursor.lockState = CursorLockMode.None;

        bool canLook = !lockCursorOnRightClick || Cursor.lockState == CursorLockMode.Locked || Input.GetMouseButton(1);
        if (canLook)
        {
            trainingYaw += Input.GetAxis("Mouse X") * playerMouseSensitivity;
            trainingPitch -= Input.GetAxis("Mouse Y") * playerMouseSensitivity;
            trainingPitch = Mathf.Clamp(trainingPitch, -70f, 70f);
            playerRig.transform.rotation = Quaternion.Euler(0f, trainingYaw, 0f);
            trainingCamera.transform.localRotation = Quaternion.Euler(trainingPitch, 0f, 0f);
        }

        float strafe = 0f;
        float forward = 0f;
        if (Input.GetKey(KeyCode.A)) strafe -= 1f;
        if (Input.GetKey(KeyCode.D)) strafe += 1f;
        if (Input.GetKey(KeyCode.W)) forward += 1f;
        if (Input.GetKey(KeyCode.S)) forward -= 1f;

        Vector3 move = (playerRig.transform.forward * forward + playerRig.transform.right * strafe);
        if (move.sqrMagnitude > 1f)
            move.Normalize();
        move *= playerMoveSpeed * Time.deltaTime;
        move += Vector3.down * 2.5f * Time.deltaTime;

        if (trainingController != null)
            trainingController.Move(move);
        else
            playerRig.transform.position += move;
    }

    void RecenterTrainingRig()
    {
        if (!hasTrainingSpawn || playerRig == null)
            return;

        playerRig.transform.position = trainingSpawnPosition;
        playerRig.transform.rotation = trainingSpawnRotation;
        ResetActorPhysics(playerRig);
        trainingYaw = trainingSpawnRotation.eulerAngles.y;
        trainingPitch = 0f;
        if (trainingCamera != null)
            trainingCamera.transform.localRotation = Quaternion.identity;

        if (hasAgentSpawn && spawnedAgent != null)
        {
            spawnedAgent.transform.position = agentSpawnPosition;
            spawnedAgent.transform.rotation = agentSpawnRotation;
            ResetActorPhysics(spawnedAgent);
            spawnedAgent.BroadcastMessage("OnCQBTrainingSpawned", SendMessageOptions.DontRequireReceiver);
        }
    }

    void HandleDoorInteraction()
    {
        focusedDoor = null;

        if (usingPlayerPrefabRuntime)
            return;

        Camera cam = trainingCamera != null ? trainingCamera : Camera.main;
        if (cam == null)
            return;

        Ray ray = cam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        if (!Physics.Raycast(ray, out RaycastHit hit, doorInteractDistance, ~0, QueryTriggerInteraction.Collide))
            return;

        focusedDoor = hit.collider.GetComponentInParent<CQBDoorInteractable>();
        if (focusedDoor == null)
            return;

        if (Input.GetKeyDown(interactDoorKey))
            focusedDoor.Toggle();
    }

    void DrawReferenceMinimap()
    {
        if (useStyledNavigationMap)
        {
            if (navigationMap == null) navigationMap = new CQBNavigationMap();
            if (navigationMap.Draw(lastLevelData, playerRig != null ? playerRig.transform : null, trainingCamera, focusedDoor, showPlayerOnMinimap,layoutBrowser!=null&&layoutBrowser.EvaluationLocked,OfflineFixtureSha256,GetComponent<CQBDesktopActivity>()))
            {
                showReferenceMinimap = false;
                GetComponent<CQBDesktopInterface>()?.ClosePanels();
            }
            return;
        }
        DrawReferenceMinimapLegacy();
    }

    void DrawReferenceMinimapLegacy()
    {
        if (lastLevelData == null || lastLevelData.rooms == null || lastLevelData.rooms.Length == 0) return;

        float availableSide = Mathf.Max(100f, Mathf.Min(Screen.width - 30f, Screen.height - 100f));
        float panelW = Mathf.Min(Mathf.Clamp(Screen.width * minimapScreenWidthRatio, 260f, 600f), availableSide);
        float panelH = panelW;
        float panelX = Screen.width - panelW - 15f;
        float panelY = 15f;

        Rect panel = new Rect(panelX, panelY, panelW, panelH + 60f);
        GUI.color = new Color(0f, 0f, 0f, 0.70f);
        GUI.Box(panel, "");
        GUI.color = Color.white;

        GUI.Label(new Rect(panelX + 10, panelY + 8, panelW - 20, 20), $"Plano y tu posicion ({toggleReferenceKey})");

        Rect mapRect = new Rect(panelX + 10, panelY + 28, panelW - 20, panelH - 20);
        // Navigation uses JSON geometry; a plotted image may contain unknown margins.
        if (referenceMinimapTexture != null && !showPlayerOnMinimap)
        {
            GUI.color = Color.white;
            GUI.DrawTexture(mapRect, referenceMinimapTexture, ScaleMode.ScaleToFit, true);
            GUI.color = new Color(1f, 1f, 1f, 0.85f);
            GUI.Label(new Rect(mapRect.x + 6f, mapRect.y + 6f, mapRect.width - 12f, 18f), "Plano generado por la API");
            GUI.color = Color.white;
            return;
        }

        GUI.color = new Color(0.10f, 0.10f, 0.10f, 1f);
        GUI.DrawTexture(mapRect, Texture2D.whiteTexture);

        float mapSize = (lastLevelData.@params != null && lastLevelData.@params.MAP_SIZE > 0.01f)
            ? lastLevelData.@params.MAP_SIZE
            : 50f;

        // Draw corridors first
        if (lastLevelData.corridors != null)
        {
            foreach (var c in lastLevelData.corridors)
            {
                Rect r = WorldRectToMiniRect(c.x, c.y, c.w, c.h, mapSize, mapRect);
                GUI.color = c.type == "trunk" ? new Color(0.42f, 0.46f, 0.55f, 1f) : new Color(0.58f, 0.62f, 0.66f, 1f);
                GUI.DrawTexture(r, Texture2D.whiteTexture);
            }
        }

        // Then rooms
        var labelStyle = new GUIStyle(GUI.skin.label)
        {
            alignment = TextAnchor.MiddleCenter,
            fontSize = 10,
            normal = { textColor = Color.black }
        };

        foreach (var room in lastLevelData.rooms)
        {
            Rect r = WorldRectToMiniRect(room.x, room.y, room.w, room.h, mapSize, mapRect);
            Color fill = Color.white;
            if (room.room_type == "dominant") fill = new Color(0.95f, 0.90f, 0.55f, 1f);
            else if (room.nested) fill = new Color(0.72f, 0.87f, 0.95f, 1f);

            GUI.color = fill;
            GUI.DrawTexture(r, Texture2D.whiteTexture);

            // Border
            GUI.color = new Color(0f, 0f, 0f, 0.8f);
            GUI.DrawTexture(new Rect(r.x, r.y, r.width, 1f), Texture2D.whiteTexture);
            GUI.DrawTexture(new Rect(r.x, r.yMax - 1f, r.width, 1f), Texture2D.whiteTexture);
            GUI.DrawTexture(new Rect(r.x, r.y, 1f, r.height), Texture2D.whiteTexture);
            GUI.DrawTexture(new Rect(r.xMax - 1f, r.y, 1f, r.height), Texture2D.whiteTexture);

            // Room ID + medidas dentro del mini mapa (solo si hay espacio visual)
            if (r.width > 46f && r.height > 20f)
            {
                string prefix = room.room_type == "dominant" ? "D" : "R";
                string txt = $"{prefix}{room.id}\n{room.w:F1}x{room.h:F1}m";
                GUI.Label(new Rect(r.x + 2f, r.y + 1f, r.width - 4f, r.height - 2f), txt, labelStyle);
            }
        }

        // Doors as tiny points
        if (lastLevelData.doors != null)
        {
            GUI.color = new Color(0.10f, 0.80f, 0.35f, 1f);
            foreach (var d in lastLevelData.doors)
            {
                Rect p = WorldRectToMiniRect(d.x - 0.10f, d.y - 0.10f, 0.20f, 0.20f, mapSize, mapRect);
                GUI.DrawTexture(p, Texture2D.whiteTexture);
            }
        }

        if (showFunnelMarkersOnPlan)
            DrawPlanFunnelMarker(mapSize, mapRect);

        if (showPlayerOnMinimap)
            DrawPlayerMapNavigation(mapSize, mapRect);

        GUI.color = Color.white;
    }

    void DrawPlayerMapNavigation(float mapSize, Rect mapRect)
    {
        if (playerRig == null || mapSize <= 0f)
            return;

        Color previousColor = GUI.color;
        Vector3 position = playerRig.transform.position;
        Vector3 forward = trainingCamera != null
            ? trainingCamera.transform.forward : playerRig.transform.forward;
        forward.y = 0f;
        if (forward.sqrMagnitude < 0.0001f)
        {
            forward = playerRig.transform.forward;
            forward.y = 0f;
        }
        if (forward.sqrMagnitude < 0.0001f)
            forward = Vector3.forward;
        forward.Normalize();

        bool withinMap = position.x >= 0f && position.x <= mapSize && position.z >= 0f && position.z <= mapSize;
        if (withinMap)
        {
            Vector2 point = WorldPointToMiniPoint(position.x, position.z, mapSize, mapRect);
            // Plan y corresponds to Unity z; GUI y grows downward.
            Vector2 direction = new Vector2(forward.x, -forward.z).normalized;
            Vector2 side = new Vector2(-direction.y, direction.x);
            Vector2 tip = point + direction * 15f;
            Vector2 tail = point - direction * 5f;
            Vector2 left = point + direction * 5f + side * 6f;
            Vector2 right = point + direction * 5f - side * 6f;
            Color marker = new Color(0.05f, 0.85f, 1f, 1f);
            DrawGuiLine(tail, tip, Color.black, 6f);
            DrawGuiLine(left, tip, Color.black, 6f);
            DrawGuiLine(right, tip, Color.black, 6f);
            DrawGuiLine(tail, tip, marker, 3f);
            DrawGuiLine(left, tip, marker, 3f);
            DrawGuiLine(right, tip, marker, 3f);
            DrawMiniMarker(point, Color.black, 9f);
            DrawMiniMarker(point, marker, 5f);
        }

        GUI.color = Color.white;
        string area = withinMap ? GetPlayerMapArea(position.x, position.z) : "Fuera del plano";
        GUI.Label(new Rect(mapRect.x, mapRect.yMax + 4f, mapRect.width, 20f),
            $"Tu: {area} | x={position.x:F1}, z={position.z:F1} m");
        GUI.Label(new Rect(mapRect.x, mapRect.yMax + 22f, mapRect.width, 20f),
            "Flecha azul: direccion de la camara");
        GUI.color = previousColor;
    }

    string GetPlayerMapArea(float x, float z)
    {
        CQBRoom containingRoom = null;
        foreach (CQBRoom room in lastLevelData.rooms)
        {
            if (room == null || x < room.x || x > room.x + room.w || z < room.y || z > room.y + room.h)
                continue;
            // A nested room is reported before its larger containing room.
            if (containingRoom == null || room.w * room.h < containingRoom.w * containingRoom.h)
                containingRoom = room;
        }
        if (containingRoom != null)
            return $"R{containingRoom.id}";
        if (lastLevelData.corridors != null)
        {
            foreach (CQBCorridor corridor in lastLevelData.corridors)
                if (corridor != null && x >= corridor.x && x <= corridor.x + corridor.w && z >= corridor.y && z <= corridor.y + corridor.h)
                    return "Corredor";
        }
        return "Entre espacios";
    }

    Rect WorldRectToMiniRect(float x, float y, float w, float h, float mapSize, Rect target)
    {
        float px = target.x + (x / mapSize) * target.width;
        float py = target.y + (1f - ((y + h) / mapSize)) * target.height;
        float pw = (w / mapSize) * target.width;
        float ph = (h / mapSize) * target.height;
        return new Rect(px, py, Mathf.Max(1f, pw), Mathf.Max(1f, ph));
    }

    void DrawPlanFunnelMarker(float mapSize, Rect mapRect)
    {
        CQBFunnelEvent ev = GetPrimaryFunnelEvent();
        if (ev == null)
            return;

        bool hasEnfiladeLine = ev.on_enfilade && Mathf.Abs(ev.enf_x1 - ev.enf_x2) + Mathf.Abs(ev.enf_y1 - ev.enf_y2) > eps;
        float x1 = hasEnfiladeLine ? ev.enf_x1 : ev.tx;
        float y1 = hasEnfiladeLine ? ev.enf_y1 : ev.ty;
        float x2 = hasEnfiladeLine ? ev.enf_x2 : ev.sentry_x;
        float y2 = hasEnfiladeLine ? ev.enf_y2 : ev.sentry_y;

        Vector2 a = WorldPointToMiniPoint(x1, y1, mapSize, mapRect);
        Vector2 b = WorldPointToMiniPoint(x2, y2, mapSize, mapRect);
        DrawGuiLine(a, b, new Color(0.95f, 0.05f, 0.15f, 0.95f), 4f);
        DrawMiniMarker(a, new Color(1.0f, 0.18f, 0.22f, 1f), 8f);
        DrawMiniMarker(b, new Color(0.45f, 0.0f, 0.05f, 1f), 8f);
    }

    CQBFunnelEvent GetPrimaryFunnelEvent()
    {
        if (lastLevelData == null || lastLevelData.funnel_events == null)
            return null;

        CQBFunnelEvent ev = lastLevelData.funnel_events.FirstOrDefault(e => e != null && e.primary);
        if (ev != null)
            return ev;

        return lastLevelData.funnel_events.FirstOrDefault(e => e != null && e.pertinent);
    }

    Vector2 WorldPointToMiniPoint(float x, float y, float mapSize, Rect target)
    {
        return new Vector2(
            target.x + (x / mapSize) * target.width,
            target.y + (1f - (y / mapSize)) * target.height
        );
    }

    void DrawMiniMarker(Vector2 p, Color color, float size)
    {
        GUI.color = color;
        GUI.DrawTexture(new Rect(p.x - size * 0.5f, p.y - size * 0.5f, size, size), Texture2D.whiteTexture);
    }

    void DrawGuiLine(Vector2 a, Vector2 b, Color color, float thickness)
    {
        Vector2 delta = b - a;
        float length = delta.magnitude;
        if (length <= 0.01f)
            return;

        Matrix4x4 oldMatrix = GUI.matrix;
        Color oldColor = GUI.color;
        float angle = Mathf.Atan2(delta.y, delta.x) * Mathf.Rad2Deg;
        GUI.color = color;
        GUIUtility.RotateAroundPivot(angle, a);
        GUI.DrawTexture(new Rect(a.x, a.y - thickness * 0.5f, length, thickness), Texture2D.whiteTexture);
        GUI.matrix = oldMatrix;
        GUI.color = oldColor;
    }

    IEnumerator RequestApiHealth()
    {
        if (verboseLogs) Debug.Log($"Probando conexion API: {healthUrl}");

        using (UnityWebRequest webRequest = UnityWebRequest.Get(healthUrl))
        {
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                string body = webRequest.downloadHandler != null ? webRequest.downloadHandler.text : "<empty body>";
                Debug.LogError($"API no disponible: {webRequest.error} | HTTP={(int)webRequest.responseCode}\nBody: {body}");
                yield break;
            }

            Debug.Log($"API disponible: {webRequest.downloadHandler.text}");
        }
    }

    IEnumerator RequestLevelFromAPI(string url)
    {
        if (levelRequestInFlight)
        {
            if (verboseLogs) Debug.LogWarning("Ya hay una solicitud de mapa en curso.");
            yield break;
        }

        levelRequestInFlight = true;
        if (verboseLogs) Debug.Log($"Solicitando nuevo nivel a {url} ...");
        lastOverlayText =
            "CQB Runtime Overlay\n" +
            "Solicitando mapa a la API...\n" +
            "Si usas strict con muchos retries, puede tardar bastante.";

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            webRequest.timeout = Mathf.Max(1, realtimeRequestTimeoutSeconds);

            // Esperamos la respuesta
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                string body = webRequest.downloadHandler != null ? webRequest.downloadHandler.text : "<empty body>";
                Debug.LogError($"Error de conexiÃ³n con Python: {webRequest.error} | HTTP={(int)webRequest.responseCode}\nBody: {body}");
                lastOverlayText =
                    "CQB Runtime Overlay\n" +
                    $"Error API: {webRequest.error}\n" +
                    $"HTTP={(int)webRequest.responseCode}\n" +
                    "Prueba realtimePreviewMode o baja strictMaxRetries.";
            }
            else
            {
                string jsonResponse = webRequest.downloadHandler.text;
                if (verboseLogs) Debug.Log($"Respuesta API recibida: {jsonResponse.Length} chars");
                try
                {
                    GenerateLevelFromJSON(jsonResponse);
                }
                catch (Exception ex)
                {
                    Debug.LogError($"Error construyendo el nivel en Unity: {ex.Message}\n{ex.StackTrace}");
                    lastOverlayText =
                        "CQB Runtime Overlay\n" +
                        "Error construyendo el nivel en Unity.\n" +
                        ex.Message;
                }
            }
        }

        levelRequestInFlight = false;
    }

    IEnumerator RequestBatchPipelineCommand()
    {
        string algoParam = AlgorithmToApiParam(selectedAlgorithm);
        string json = BuildPipelineRequestJson(algoParam);
        byte[] bodyRaw = System.Text.Encoding.UTF8.GetBytes(json);

        if (verboseLogs) Debug.Log($"Ejecutando pipeline batch en {pipelineUrl} ...");

        using (var webRequest = new UnityWebRequest(pipelineUrl, "POST"))
        {
            webRequest.uploadHandler = new UploadHandlerRaw(bodyRaw);
            webRequest.downloadHandler = new DownloadHandlerBuffer();
            webRequest.SetRequestHeader("Content-Type", "application/json");

            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                string body = webRequest.downloadHandler != null ? webRequest.downloadHandler.text : "<empty body>";
                Debug.LogError($"Error ejecutando pipeline command: {webRequest.error} | HTTP={(int)webRequest.responseCode}\nBody: {body}");
                yield break;
            }

            string jsonResponse = webRequest.downloadHandler.text;
            var resp = JsonUtility.FromJson<CQBPipelineResponse>(jsonResponse);

            if (resp == null)
            {
                Debug.LogWarning("Pipeline command respondiÃ³, pero no se pudo parsear el JSON. Revisa respuesta raw en logs.");
                Debug.Log(jsonResponse);
                yield break;
            }

            if (!resp.ok)
            {
                Debug.LogWarning($"Pipeline command devolviÃ³ error: {resp.error}");
                yield break;
            }

            int itemCount = resp.items != null ? resp.items.Length : 0;
            Debug.Log($"Pipeline batch completado: algo={resp.algo}, count={resp.count}, items={itemCount}, output={resp.output_root}");
            if (itemCount > 0)
            {
                var first = resp.items[0];
                Debug.Log($"Primer plano -> map_id={first.map_id}, json={first.json_path}, image={first.image_path}, image_url={first.image_url}");
            }
        }
    }

    string BuildPipelineRequestJson(string algoParam)
    {
        var fields = new List<string>
        {
            "\"command\":\"generate_batch\"",
            $"\"algo\":\"{JsonEscape(algoParam)}\"",
            $"\"count\":{Mathf.Max(1, pipelineBatchCount)}",
            $"\"strict\":{(useStrictMode ? "true" : "false")}",
            $"\"min_score\":{strictMinScore.ToString(System.Globalization.CultureInfo.InvariantCulture)}",
            $"\"max_retries\":{Mathf.Max(1, strictMaxRetries)}",
            $"\"instruction\":\"{JsonEscape(generationInstruction ?? "")}\""
        };

        if (useScenarioControl)
        {
            fields.Add($"\"map_size\":{scenarioMapSizeMeters.ToString(System.Globalization.CultureInfo.InvariantCulture)}");
            fields.Add($"\"scenario\":\"{JsonEscape(scenarioName ?? "")}\"");
            fields.Add($"\"target_funnels\":{Mathf.Max(0, targetFunnelCount)}");
            fields.Add($"\"difficulty\":\"{JsonEscape(scenarioDifficulty ?? "")}\"");
            fields.Add($"\"funnel_kind\":\"{JsonEscape(funnelKind ?? "")}\"");
        }

        if (pipelineUseBaseSeed)
            fields.Add($"\"base_seed\":{fixedSeed}");

        return "{" + string.Join(",", fields.ToArray()) + "}";
    }

    string JsonEscape(string value)
    {
        if (string.IsNullOrEmpty(value)) return "";
        return value
            .Replace("\\", "\\\\")
            .Replace("\"", "\\\"")
            .Replace("\r", "\\r")
            .Replace("\n", "\\n")
            .Replace("\t", "\\t");
    }

    IEnumerator RequestSavedMapsList()
    {
        string algo = string.IsNullOrWhiteSpace(savedMapAlgoFilter) ? "all" : savedMapAlgoFilter.Trim().ToLower();
        string url = $"{mapsListUrl}?algo={UnityWebRequest.EscapeURL(algo)}&limit=200";

        if (verboseLogs) Debug.Log($"Listando mapas guardados: {url}");

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                string body = webRequest.downloadHandler != null ? webRequest.downloadHandler.text : "<empty body>";
                Debug.LogError($"Error listando mapas guardados: {webRequest.error} | HTTP={(int)webRequest.responseCode}\nBody: {body}");
                yield break;
            }

            string jsonResponse = webRequest.downloadHandler.text;
            var resp = JsonUtility.FromJson<CQBSavedMapsResponse>(jsonResponse);
            if (resp == null || !resp.ok)
            {
                Debug.LogWarning("No se pudo parsear el catalogo de mapas guardados.");
                Debug.Log(jsonResponse);
                yield break;
            }

            int itemCount = resp.items != null ? resp.items.Length : 0;
            Debug.Log($"Catalogo cargado: {itemCount} mapas (algo={algo}).");
            if (itemCount > 0)
            {
                selectedSavedMapPath = resp.items[0].path;
                int top = Mathf.Min(10, itemCount);
                for (int i = 0; i < top; i++)
                {
                    var it = resp.items[i];
                    Debug.Log($"[{i}] algo={it.algo} seed={it.seed} score={it.tactical_score:F3} path={it.path} image_url={it.image_url}");
                }
                Debug.Log($"selectedSavedMapPath actualizado a: {selectedSavedMapPath}");
            }
        }
    }

    IEnumerator RequestSavedMapFromAPI(string savedPath)
    {
        string url = $"{mapLoadUrl}?path={UnityWebRequest.EscapeURL(savedPath)}";
        if (requestReferenceImage)
        {
            url += "&include_image=true";
            url += $"&image_mode={(requestImageAsBase64 ? "base64" : "path")}";
        }

        if (verboseLogs) Debug.Log($"Cargando mapa guardado: {url}");

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                string body = webRequest.downloadHandler != null ? webRequest.downloadHandler.text : "<empty body>";
                Debug.LogError($"Error cargando mapa guardado: {webRequest.error} | HTTP={(int)webRequest.responseCode}\nBody: {body}");
                yield break;
            }

            string jsonResponse = webRequest.downloadHandler.text;
            GenerateLevelFromJSON(jsonResponse);
        }
    }

    public void GenerateLevelFromJSON(string jsonContent)
    {
        if (layoutBrowser != null && !layoutBrowser.AcceptingLoad)
        {
            Debug.LogWarning("Usa el selector de planos para conservar comprobaciones y bloqueo de evaluación.");
            return;
        }
        CQBLevelData levelData = JsonUtility.FromJson<CQBLevelData>(jsonContent);
        if (levelData == null)
        {
            Debug.LogError("Error deserializando el JSON del mapa.");
            return;
        }

        if (!levelData.ok)
        {
            string failure = !string.IsNullOrEmpty(levelData.error)
                ? levelData.error
                : (levelData.stats != null ? levelData.stats.failure_reason : "Respuesta no aceptada.");
            Debug.LogError($"La API devolvio una distribucion no aceptada: {failure}");
            return;
        }

        if (!string.IsNullOrEmpty(levelData.evaluation_contract_version) &&
            levelData.stats != null && !levelData.stats.accepted)
        {
            Debug.LogError("La distribucion no cumple el contrato de evaluacion activo.");
            return;
        }

        lastLevelData = levelData;
        TryLoadReferenceImage(levelData);

        if (levelData.@params != null && levelData.@params.DOOR_WIDTH > 0.01f)
        {
            doorWidth = levelData.@params.DOOR_WIDTH;
        }

        GameObject oldRoot = GameObject.Find("CQB_Procedural_Level");
        if (oldRoot != null)
        {
            oldRoot.SetActive(false);
            oldRoot.name = "CQB_Retired_" + Guid.NewGuid().ToString("N");
            Destroy(oldRoot);
        }
        focusedDoor = null;
        if (navigationMap != null) navigationMap.Invalidate();

        GameObject root = new GameObject("CQB_Procedural_Level");

        Transform floorsRoot = new GameObject("Floors").transform; floorsRoot.SetParent(root.transform);
        Transform roomsRoot = new GameObject("Rooms").transform; roomsRoot.SetParent(floorsRoot);
        Transform corrsRoot = new GameObject("Corridors").transform; corrsRoot.SetParent(floorsRoot);

        Transform wallsRoot = new GameObject("Walls").transform; wallsRoot.SetParent(root.transform);
        Transform doorsRoot = new GameObject("Doors").transform; doorsRoot.SetParent(root.transform);
        Transform markersRoot = null;
        if (showTacticalMarkersIn3D)
        {
            markersRoot = new GameObject("TacticalMarkers").transform;
            markersRoot.SetParent(root.transform);
        }

        if (levelData.rooms != null)
        {
            foreach (CQBRoom room in levelData.rooms)
            {
                CreateBlock($"Room_{room.id}_{(room.room_type == "dominant" ? "_Dominant" : "")}",
                            room.x, room.y, room.w, room.h, 0.0f, 0.1f, roomMaterial, roomsRoot);
            }
        }

        if (levelData.corridors != null)
        {
            for (int i = 0; i < levelData.corridors.Length; i++)
            {
                var c = levelData.corridors[i];
                CreateBlock($"Corridor_{i}_{c.type}", c.x, c.y, c.w, c.h, 0.0f, 0.1f, corridorMaterial, corrsRoot);
            }
        }

        int doorsRemoved = 0;
        List<CQBDoor> doorsUnique = DedupeDoors(levelData.doors, out doorsRemoved);

        wallSegmentsCreated = 0;
        lintelsCreated = 0;

        int unassignedDoors = GenerateWallsWithDoorHoles(levelData.rooms, doorsUnique, wallsRoot);

        if (spawnDoorVisuals)
        {
            SpawnDoorVisuals(doorsUnique, doorsRoot);
        }

        if (showTacticalMarkersIn3D && markersRoot != null)
            SpawnFunnelMarkers(levelData, markersRoot);
        SetupTrainingActors(levelData, root.transform);

        EnsureRuntimeLight();
        if (finish3DScene) root.AddComponent<CQBScenePresentation>().Build(levelData, this);
        FrameRuntimeCamera(levelData);
        if (enableDesktopTrainingRig && !usingPlayerPrefabRuntime && playerRig != null && trainingCamera != null)
        {
            CQBDesktopPlayerVisual.Attach(playerRig.transform, trainingCamera);
            if (GetComponent<CQBTargetPractice>() == null) gameObject.AddComponent<CQBTargetPractice>();
        }

        if (verboseLogs)
            PrintReport(levelData, doorsUnique, doorsRemoved, unassignedDoors);

        Debug.Log($"Nivel CQB generado ({GetAlgorithmLabel(levelData)}) | Seed: {(levelData.stats != null ? levelData.stats.seed.ToString() : "?")}");
    }

    void TryLoadReferenceImage(CQBLevelData levelData)
    {
        // The local desktop check does not request optional images over HTTP.
        if (useOfflineFixture)
            return;
        if (referenceMinimapTexture != null)
        {
            Destroy(referenceMinimapTexture);
            referenceMinimapTexture = null;
        }

        if (levelData == null || levelData.reference_image == null)
            return;

        var img = levelData.reference_image;

        if (!string.IsNullOrEmpty(img.base64))
        {
            try
            {
                byte[] bytes = Convert.FromBase64String(img.base64);
                var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false);
                if (tex.LoadImage(bytes))
                {
                    referenceMinimapTexture = tex;
                    if (verboseLogs) Debug.Log($"Reference image loaded from base64: {img.id}");
                    return;
                }
                Destroy(tex);
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"Could not decode reference image base64: {ex.Message}");
            }
        }

        if (!string.IsNullOrEmpty(img.url))
        {
            string resolvedUrl = ResolveApiUrl(img.url);
            StartCoroutine(RequestReferenceImageTexture(resolvedUrl));
            return;
        }

        if (!string.IsNullOrEmpty(img.path))
        {
            foreach (var candidate in ResolveCandidatePaths(img.path))
            {
                try
                {
                    if (!File.Exists(candidate)) continue;

                    byte[] bytes = File.ReadAllBytes(candidate);
                    var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false);
                    if (tex.LoadImage(bytes))
                    {
                        referenceMinimapTexture = tex;
                        if (verboseLogs) Debug.Log($"Reference image loaded from path: {candidate}");
                        return;
                    }
                    Destroy(tex);
                }
                catch (Exception ex)
                {
                    Debug.LogWarning($"Could not load reference image from '{candidate}': {ex.Message}");
                }
            }
        }
    }

    IEnumerator RequestReferenceImageTexture(string imageUrl)
    {
        if (verboseLogs) Debug.Log($"Loading reference image from API URL: {imageUrl}");

        using (UnityWebRequest webRequest = UnityWebRequestTexture.GetTexture(imageUrl))
        {
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.ConnectionError ||
                webRequest.result == UnityWebRequest.Result.ProtocolError)
            {
                Debug.LogWarning($"Could not load reference image URL: {webRequest.error} | HTTP={(int)webRequest.responseCode}");
                yield break;
            }

            Texture2D tex = DownloadHandlerTexture.GetContent(webRequest);
            if (tex != null)
            {
                if (referenceMinimapTexture != null && referenceMinimapTexture != tex)
                    Destroy(referenceMinimapTexture);

                referenceMinimapTexture = tex;
                if (verboseLogs) Debug.Log("Reference image loaded from API URL.");
            }
        }
    }

    string ResolveApiUrl(string relativeOrAbsoluteUrl)
    {
        if (string.IsNullOrWhiteSpace(relativeOrAbsoluteUrl))
            return relativeOrAbsoluteUrl;

        if (Uri.TryCreate(relativeOrAbsoluteUrl, UriKind.Absolute, out Uri absoluteUri))
            return absoluteUri.ToString();

        Uri baseUri = new Uri(apiUrl);
        return new Uri(baseUri, relativeOrAbsoluteUrl).ToString();
    }

    IEnumerable<string> ResolveCandidatePaths(string relativeOrAbsolutePath)
    {
        if (string.IsNullOrWhiteSpace(relativeOrAbsolutePath))
            yield break;

        string normalized = relativeOrAbsolutePath.Replace('\\', '/');

        if (Path.IsPathRooted(normalized))
            yield return normalized;

        string projectRoot = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
        yield return Path.GetFullPath(Path.Combine(projectRoot, normalized));

        string cwd = Directory.GetCurrentDirectory();
        yield return Path.GetFullPath(Path.Combine(cwd, normalized));

        yield return normalized;
    }

    void PrintReport(CQBLevelData levelData, List<CQBDoor> doorsUnique, int doorsRemoved, int unassignedDoors)
    {
        string F(float v) => v.ToString("F3");
        string algorithmLabel = GetAlgorithmLabel(levelData);

        string metricsText = "Metrics: not present in JSON.";
        if (levelData.metrics != null)
        {
            metricsText =
                $"Metrics -> " +
                $"combat={F(levelData.metrics.m_combat_exposure)}, " +
                $"repair_burden={F(levelData.metrics.m_repair_burden)}, " +
                $"topological={F(levelData.metrics.m_topological_complexity)}, " +
                $"spatial={F(levelData.metrics.m_spatial_complexity)}, " +
                $"e_coherence={F(levelData.metrics.e_corridor_coherence)}";
        }

        string radarText = "Radar axes: not present in JSON.";
        if (levelData.radar_axes != null)
        {
            radarText =
                $"Radar axes -> " +
                $"exposure_balance={F(levelData.radar_axes.exposure_balance)}, " +
                $"topological={F(levelData.radar_axes.topological_complexity)}, " +
                $"spatial_richness={F(levelData.radar_axes.spatial_richness)}, " +
                $"corridor_coherence={F(levelData.radar_axes.corridor_coherence)}";
        }

        Debug.Log(
            $"<color=#7fd3ff>===== CQB Level Report =====</color>\n" +
            $"Algorithm: {algorithmLabel} | MapId: {(levelData.meta != null ? levelData.meta.map_id : "?")}\n" +
            $"Rooms: {levelData.rooms?.Length ?? 0} | Corridors: {levelData.corridors?.Length ?? 0} | Doors: {doorsUnique?.Count ?? 0}\n" +
            $"StrictPass: {(levelData.stats != null ? levelData.stats.strict_pass.ToString() : "?")} | ScenarioPass: {(levelData.stats != null ? levelData.stats.scenario_pass.ToString() : "?")} | Score: {(levelData.stats != null ? F(levelData.stats.tactical_score) : "?")}\n" +
            radarText + "\n" +
            metricsText
        );

        string overlay =
            $"CQB Runtime Overlay  [{algorithmLabel}]  (Toggle: {toggleOverlayKey})\n" +
            $"Seed: {(levelData.stats != null ? levelData.stats.seed.ToString() : "?")} | Attempts: {(levelData.stats != null ? levelData.stats.attempts.ToString() : "?")}\n" +
            $"Rooms: {levelData.rooms?.Length ?? 0}  Corridors: {levelData.corridors?.Length ?? 0}  Doors: {doorsUnique?.Count ?? 0}\n" +
            $"StrictPass: {(levelData.stats != null ? levelData.stats.strict_pass.ToString() : "?")}  ScenarioPass: {(levelData.stats != null ? levelData.stats.scenario_pass.ToString() : "?")}  Score: {(levelData.stats != null ? F(levelData.stats.tactical_score) : "?")}\n";

        if (levelData.stats != null && levelData.stats.scenario_report != null && levelData.stats.scenario_report.enabled)
        {
            var sr = levelData.stats.scenario_report;
            overlay +=
                $"Scenario: {sr.scenario}  difficulty={sr.difficulty}  funnels={sr.actual_funnels}/{sr.target_funnels}  kind={sr.funnel_kind}\n";
        }

        if (levelData.radar_axes != null)
        {
            overlay +=
                $"Radar axes: exposure_balance={F(levelData.radar_axes.exposure_balance)}  topological={F(levelData.radar_axes.topological_complexity)}\n" +
                $"spatial_richness={F(levelData.radar_axes.spatial_richness)}  corridor_coherence={F(levelData.radar_axes.corridor_coherence)}\n";

            if (showExtendedMetrics && levelData.metrics != null)
            {
                overlay +=
                    $"Base: repair={F(levelData.metrics.m_repair_burden)}  combat={F(levelData.metrics.m_combat_exposure)}  topo={F(levelData.metrics.m_topological_complexity)}\n" +
                    $"spatial={F(levelData.metrics.m_spatial_complexity)}  coherence={F(levelData.metrics.e_corridor_coherence)}\n";
            }
        }
        else if (levelData.metrics != null)
        {
            overlay +=
                $"Base: repair={F(levelData.metrics.m_repair_burden)}  combat={F(levelData.metrics.m_combat_exposure)}  topo={F(levelData.metrics.m_topological_complexity)}\n" +
                $"spatial={F(levelData.metrics.m_spatial_complexity)}  coherence={F(levelData.metrics.e_corridor_coherence)}\n";
        }
        else
        {
            overlay += "Metrics: not present in JSON\n";
        }

        lastOverlayText = overlay;
    }

    void SpawnFunnelMarkers(CQBLevelData levelData, Transform parent)
    {
        if (levelData == null || levelData.funnel_events == null || levelData.funnel_events.Length == 0)
            return;

        CQBFunnelEvent ev = levelData.funnel_events.FirstOrDefault(e => e != null && e.primary);
        if (ev == null)
            ev = levelData.funnel_events.FirstOrDefault(e => e != null && e.pertinent);
        if (ev == null)
            return;

        EnsureFunnelMaterials();

        bool hasEnfiladeLine = ev.on_enfilade && Mathf.Abs(ev.enf_x1 - ev.enf_x2) + Mathf.Abs(ev.enf_y1 - ev.enf_y2) > eps;
        Vector3 a = hasEnfiladeLine
            ? new Vector3(ev.enf_x1, 0.18f, ev.enf_y1)
            : new Vector3(ev.tx, 0.18f, ev.ty);
        Vector3 b = hasEnfiladeLine
            ? new Vector3(ev.enf_x2, 0.18f, ev.enf_y2)
            : new Vector3(ev.sentry_x, 0.18f, ev.sentry_y);

        Vector3 delta = b - a;
        float length = new Vector2(delta.x, delta.z).magnitude;

        if (length > eps)
        {
            GameObject line = GameObject.CreatePrimitive(PrimitiveType.Cube);
            line.name = $"Enfilade_{ev.enfilade_kind}_sev_{ev.severity:F2}";
            line.transform.SetParent(parent);
            line.transform.position = a + delta * 0.5f + Vector3.up * 0.05f;
            line.transform.localScale = new Vector3(0.18f, 0.08f, length);
            float angle = Mathf.Atan2(delta.x, delta.z) * Mathf.Rad2Deg;
            line.transform.rotation = Quaternion.Euler(0f, angle, 0f);
            line.GetComponent<Renderer>().material = funnelLineMaterial;
        }

        GameObject doorMarker = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        doorMarker.name = "Enfilade_ThresholdA";
        doorMarker.transform.SetParent(parent);
        doorMarker.transform.position = a + Vector3.up * 0.08f;
        doorMarker.transform.localScale = new Vector3(0.55f, 0.06f, 0.55f);
        doorMarker.GetComponent<Renderer>().material = funnelDoorMaterial;

        GameObject sentryMarker = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        sentryMarker.name = "Enfilade_ThresholdB";
        sentryMarker.transform.SetParent(parent);
        sentryMarker.transform.position = b + Vector3.up * 0.32f;
        sentryMarker.transform.localScale = new Vector3(0.45f, 0.45f, 0.45f);
        sentryMarker.GetComponent<Renderer>().material = funnelSentryMaterial;

        if (verboseLogs)
        {
            Debug.Log(
                $"Enfilada objetivo marcada: kind={ev.enfilade_kind}, door={ev.door}, room={ev.room}, " +
                $"severity={ev.severity:F2}, a=({a.x:F2},{a.z:F2}), b=({b.x:F2},{b.z:F2})"
            );
        }
    }

    void SetupTrainingActors(CQBLevelData levelData, Transform parent)
    {
        usingPlayerPrefabRuntime = false;
        focusedDoor = null;
        trainingCamera = null;
        trainingController = null;
        hasTrainingSpawn = false;
        hasAgentSpawn = false;

        GameObject previousRig = playerRig;
        if (spawnedPlayer != null)
            Destroy(spawnedPlayer);
        if (previousRig != null && previousRig != spawnedPlayer)
            Destroy(previousRig);
        if (spawnedAgent != null)
            Destroy(spawnedAgent);

        playerRig = null;
        spawnedPlayer = null;
        spawnedAgent = null;

        if (usePlayerPrefab && playerPrefab != null)
            SetupPlayerPrefab(levelData, parent);
        else
            SetupTrainingRig(levelData, parent);

        if (spawnTrainedAgent && trainedAgentPrefab != null)
            SetupTrainedAgentPrefab(levelData, parent);
    }

    void SetupPlayerPrefab(CQBLevelData levelData, Transform parent)
    {
        Vector3 spawn;
        Vector3 lookAt;
        ComputeTrainingSpawn(levelData, out spawn, out lookAt);

        if (playerSpawnOverride != null)
        {
            spawn = playerSpawnOverride.position;
            lookAt = spawn + playerSpawnOverride.forward;
        }

        Quaternion rotation = FlatLookRotation(spawn, lookAt);
        spawnedPlayer = Instantiate(playerPrefab, spawn, rotation, parent);
        spawnedPlayer.name = $"{playerPrefab.name}_CQBPlayer";
        TrySetTag(spawnedPlayer, "Player");

        playerRig = spawnedPlayer;
        usingPlayerPrefabRuntime = true;
        trainingSpawnPosition = spawn;
        trainingSpawnRotation = rotation;
        trainingYaw = rotation.eulerAngles.y;
        trainingPitch = 0f;
        hasTrainingSpawn = true;
        trainingController = spawnedPlayer.GetComponentInChildren<CharacterController>();
        ResetActorPhysics(spawnedPlayer);

        Camera actorCamera = usePlayerPrefabCamera ? FindActorCamera(spawnedPlayer) : null;
        if (actorCamera == null)
            actorCamera = CreateFallbackPlayerCamera(spawnedPlayer);

        if (actorCamera != null)
            MakeActiveTrainingCamera(actorCamera);
        else
            trainingCamera = targetCamera != null ? targetCamera : Camera.main;

        spawnedPlayer.BroadcastMessage("OnCQBTrainingSpawned", SendMessageOptions.DontRequireReceiver);

        if (verboseLogs)
            Debug.Log($"Player prefab listo: spawn=({spawn.x:F2},{spawn.z:F2}), prefab={playerPrefab.name}");
    }

    void SetupTrainedAgentPrefab(CQBLevelData levelData, Transform parent)
    {
        Vector3 spawn;
        Vector3 lookAt;
        ComputeAgentSpawn(levelData, out spawn, out lookAt);

        if (agentSpawnOverride != null)
        {
            spawn = agentSpawnOverride.position;
            lookAt = spawn + agentSpawnOverride.forward;
        }

        Quaternion rotation = FlatLookRotation(spawn, lookAt);
        spawnedAgent = Instantiate(trainedAgentPrefab, spawn, rotation, parent);
        spawnedAgent.name = $"{trainedAgentPrefab.name}_CQBAgent";
        agentSpawnPosition = spawn;
        agentSpawnRotation = rotation;
        hasAgentSpawn = true;
        ResetActorPhysics(spawnedAgent);
        ConfigureSpawnedAgent(spawnedAgent, playerRig != null ? playerRig.transform : null);
        spawnedAgent.BroadcastMessage("OnCQBTrainingSpawned", SendMessageOptions.DontRequireReceiver);

        if (verboseLogs)
            Debug.Log($"Agente entrenado listo: spawn=({spawn.x:F2},{spawn.z:F2}), prefab={trainedAgentPrefab.name}");
    }

    void ComputeAgentSpawn(CQBLevelData levelData, out Vector3 spawn, out Vector3 lookAt)
    {
        Vector3 reference = hasTrainingSpawn ? trainingSpawnPosition : Vector3.zero;
        CQBRoom bestRoom = null;
        float bestDist = -1f;

        if (levelData != null && levelData.rooms != null)
        {
            foreach (CQBRoom room in levelData.rooms)
            {
                if (room == null)
                    continue;

                Vector3 center = new Vector3(room.x + room.w * 0.5f, 0.16f, room.y + room.h * 0.5f);
                float dist = (center - reference).sqrMagnitude;
                if (dist > bestDist)
                {
                    bestDist = dist;
                    bestRoom = room;
                }
            }
        }

        if (bestRoom != null)
        {
            spawn = new Vector3(bestRoom.x + bestRoom.w * 0.5f, 0.16f, bestRoom.y + bestRoom.h * 0.5f);
            lookAt = hasTrainingSpawn ? new Vector3(reference.x, playerEyeHeight, reference.z) : spawn + Vector3.forward;
            return;
        }

        spawn = reference + new Vector3(2.0f, 0.16f, 2.0f);
        lookAt = reference;
    }

    Quaternion FlatLookRotation(Vector3 origin, Vector3 lookAt)
    {
        Vector3 look = lookAt - origin;
        look.y = 0f;
        if (look.sqrMagnitude < eps)
            look = Vector3.forward;
        return Quaternion.LookRotation(look.normalized, Vector3.up);
    }

    Camera FindActorCamera(GameObject actor)
    {
        if (actor == null)
            return null;

        Camera[] cameras = actor.GetComponentsInChildren<Camera>(true);
        if (cameras == null || cameras.Length == 0)
            return null;

        Camera enabledCamera = cameras.FirstOrDefault(c => c != null && c.enabled);
        return enabledCamera != null ? enabledCamera : cameras[0];
    }

    Camera CreateFallbackPlayerCamera(GameObject actor)
    {
        if (actor == null)
            return null;

        GameObject cameraGo = new GameObject("CQB_PlayerFallbackCamera");
        cameraGo.transform.SetParent(actor.transform, false);
        cameraGo.transform.localPosition = new Vector3(0f, playerEyeHeight, 0.18f);
        cameraGo.transform.localRotation = Quaternion.identity;

        Camera cam = cameraGo.AddComponent<Camera>();
        TrySetTag(cameraGo, "MainCamera");
        cam.fieldOfView = 72f;
        cam.nearClipPlane = 0.03f;
        cam.farClipPlane = 250f;

        return cam;
    }

    void MakeActiveTrainingCamera(Camera camera)
    {
        if (camera == null)
            return;

        EnsureActiveInHierarchy(camera.transform);

        foreach (Camera other in FindObjectsOfType<Camera>())
        {
            if (other != camera)
                other.enabled = false;
        }

        camera.enabled = true;
        camera.orthographic = false;
        targetCamera = camera;
        trainingCamera = camera;
        EnsureSingleAudioListener(camera);
    }

    void ConfigureSpawnedAgent(GameObject agent, Transform target)
    {
        if (agent == null)
            return;

        MonoBehaviour[] behaviours = agent.GetComponentsInChildren<MonoBehaviour>(true);

        if (autoAssignAgentTarget && target != null)
        {
            foreach (MonoBehaviour behaviour in behaviours)
            {
                if (behaviour == null)
                    continue;

                FieldInfo targetField = behaviour.GetType().GetField(
                    "_target",
                    BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic
                );

                if (targetField != null && typeof(Transform).IsAssignableFrom(targetField.FieldType))
                    targetField.SetValue(behaviour, target);
            }
        }

        if (forceAgentInferenceMode)
        {
            foreach (MonoBehaviour behaviour in behaviours)
            {
                if (behaviour == null || behaviour.GetType().Name != "BehaviorParameters")
                    continue;

                SetEnumPropertyOrField(behaviour, "BehaviorType", "InferenceOnly");
            }
        }
    }

    void SetEnumPropertyOrField(object instance, string memberName, string enumValue)
    {
        Type type = instance.GetType();
        PropertyInfo property = type.GetProperty(memberName, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
        if (property != null && property.PropertyType.IsEnum && property.CanWrite)
        {
            property.SetValue(instance, Enum.Parse(property.PropertyType, enumValue));
            return;
        }

        FieldInfo field = type.GetField(memberName, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
        if (field != null && field.FieldType.IsEnum)
            field.SetValue(instance, Enum.Parse(field.FieldType, enumValue));
    }

    void TrySetTag(GameObject go, string tag)
    {
        if (go == null)
            return;

        try
        {
            go.tag = tag;
        }
        catch (UnityException)
        {
            if (verboseLogs)
                Debug.LogWarning($"Tag '{tag}' no existe en este proyecto; se omite asignacion automatica.");
        }
    }

    void EnsureSingleAudioListener(Camera activeCamera)
    {
        if (activeCamera == null)
            return;

        AudioListener activeListener = activeCamera.GetComponent<AudioListener>();
        if (activeListener == null)
            activeListener = activeCamera.gameObject.AddComponent<AudioListener>();

        foreach (AudioListener listener in FindObjectsOfType<AudioListener>())
        {
            if (listener != activeListener)
                listener.enabled = false;
        }

        activeListener.enabled = true;
    }

    void EnsureActiveInHierarchy(Transform transform)
    {
        while (transform != null)
        {
            if (!transform.gameObject.activeSelf)
                transform.gameObject.SetActive(true);
            transform = transform.parent;
        }
    }

    void ResetActorPhysics(GameObject actor)
    {
        if (actor == null)
            return;

        foreach (Rigidbody rb in actor.GetComponentsInChildren<Rigidbody>(true))
        {
            rb.velocity = Vector3.zero;
            rb.angularVelocity = Vector3.zero;
            rb.Sleep();
        }
    }

    void SetupTrainingRig(CQBLevelData levelData, Transform parent)
    {
        if (!enableDesktopTrainingRig || levelData == null)
            return;

        if (playerRig != null)
            Destroy(playerRig);

        Vector3 spawn;
        Vector3 lookAt;
        ComputeTrainingSpawn(levelData, out spawn, out lookAt);

        playerRig = new GameObject("CQB_TrainingRig_DesktopPreview");
        playerRig.transform.SetParent(parent);
        playerRig.transform.position = spawn;

        Vector3 look = lookAt - spawn;
        look.y = 0f;
        if (look.sqrMagnitude < eps)
            look = Vector3.forward;
        trainingYaw = Mathf.Atan2(look.x, look.z) * Mathf.Rad2Deg;
        trainingPitch = 0f;
        trainingSpawnRotation = Quaternion.Euler(0f, trainingYaw, 0f);
        playerRig.transform.rotation = trainingSpawnRotation;
        trainingSpawnPosition = spawn;
        hasTrainingSpawn = true;

        trainingController = playerRig.AddComponent<CharacterController>();
        trainingController.height = 1.70f;
        trainingController.radius = 0.24f;
        trainingController.center = new Vector3(0f, 0.85f, 0f);
        trainingController.stepOffset = 0.28f;

        Camera cam = targetCamera;
        if (cam == null)
        {
            GameObject camGo = new GameObject("TrainingCamera");
            cam = camGo.AddComponent<Camera>();
            camGo.tag = "MainCamera";
        }

        foreach (Camera other in FindObjectsOfType<Camera>())
        {
            if (other != cam)
                other.enabled = false;
        }

        trainingCamera = cam;
        trainingCamera.enabled = true;
        trainingCamera.transform.SetParent(playerRig.transform);
        trainingCamera.transform.localPosition = new Vector3(0f, playerEyeHeight, 0f);
        trainingCamera.transform.localRotation = Quaternion.identity;
        trainingCamera.orthographic = false;
        trainingCamera.fieldOfView = 72f;
        trainingCamera.nearClipPlane = 0.03f;
        trainingCamera.farClipPlane = 250f;
        EnsureSingleAudioListener(trainingCamera);

        if (verboseLogs)
            Debug.Log($"Training rig listo: spawn=({spawn.x:F2},{spawn.z:F2}), lookAt=({lookAt.x:F2},{lookAt.z:F2})");
    }

    void ComputeTrainingSpawn(CQBLevelData levelData, out Vector3 spawn, out Vector3 lookAt)
    {
        CQBFunnelEvent ev = null;
        if (levelData.funnel_events != null)
        {
            ev = levelData.funnel_events.FirstOrDefault(e => e != null && e.primary);
            if (ev == null)
                ev = levelData.funnel_events.FirstOrDefault(e => e != null && e.pertinent);
        }

        if (ev != null)
        {
            Vector2 threshold = new Vector2(ev.tx, ev.ty);
            Vector2 inside = new Vector2(ev.ex, ev.ey);
            Vector2 dir = inside - threshold;
            if (dir.sqrMagnitude < 0.01f)
            {
                Vector2 other = new Vector2(ev.enf_x2, ev.enf_y2);
                dir = threshold - other;
            }
            if (dir.sqrMagnitude < 0.01f)
                dir = Vector2.up;
            dir.Normalize();

            float distance = Mathf.Clamp(ev.depth * 0.35f, 1.8f, 2.8f);
            Vector2 start = threshold + dir * distance;
            spawn = new Vector3(start.x, 0.16f, start.y);
            lookAt = new Vector3(threshold.x, playerEyeHeight, threshold.y);
            return;
        }

        CQBRoom room = null;
        if (levelData.rooms != null && levelData.rooms.Length > 0)
        {
            room = levelData.rooms.FirstOrDefault(r => r != null && r.room_type == "dominant");
            if (room == null)
                room = levelData.rooms[0];
        }

        if (room != null)
        {
            spawn = new Vector3(room.x + room.w * 0.5f, 0.16f, room.y + room.h * 0.5f);
            lookAt = spawn + Vector3.forward;
            return;
        }

        spawn = new Vector3(2f, 0.16f, 2f);
        lookAt = new Vector3(4f, playerEyeHeight, 4f);
    }

    void EnsureFunnelMaterials()
    {
        if (funnelLineMaterial == null)
            funnelLineMaterial = RuntimeMaterial(new Color(0.95f, 0.05f, 0.18f, 1f));
        if (funnelDoorMaterial == null)
            funnelDoorMaterial = RuntimeMaterial(new Color(1.0f, 0.16f, 0.26f, 1f));
        if (funnelSentryMaterial == null)
            funnelSentryMaterial = RuntimeMaterial(new Color(0.42f, 0.02f, 0.08f, 1f));
    }

    Material RuntimeMaterial(Color color)
    {
        Material mat = new Material(Shader.Find("Standard"));
        mat.color = color;
        return mat;
    }

    string GetAlgorithmLabel(CQBLevelData levelData)
    {
        if (levelData != null && levelData.meta != null)
        {
            if (!string.IsNullOrEmpty(levelData.meta.algorithm)) return levelData.meta.algorithm;
            if (!string.IsNullOrEmpty(levelData.meta.algo)) return levelData.meta.algo;
        }

        return AlgorithmToApiParam(selectedAlgorithm);
    }

    (float minX, float minY, float maxX, float maxY) ComputeBounds(CQBRoom[] rooms, CQBCorridor[] corridors)
    {
        float minX = float.PositiveInfinity, minY = float.PositiveInfinity;
        float maxX = float.NegativeInfinity, maxY = float.NegativeInfinity;
        void AddRect(float x, float y, float w, float h) { minX = Mathf.Min(minX, x); minY = Mathf.Min(minY, y); maxX = Mathf.Max(maxX, x + w); maxY = Mathf.Max(maxY, y + h); }
        if (rooms != null) foreach (var r in rooms) AddRect(r.x, r.y, r.w, r.h);
        if (corridors != null) foreach (var c in corridors) AddRect(c.x, c.y, c.w, c.h);
        if (float.IsInfinity(minX)) return (0, 0, 0, 0);
        return (minX, minY, maxX, maxY);
    }

    void EnsureRuntimeLight()
    {
        if (FindObjectOfType<Light>() != null)
            return;

        GameObject lightGo = new GameObject("CQB_Runtime_Directional_Light");
        Light light = lightGo.AddComponent<Light>();
        light.type = LightType.Directional;
        light.intensity = 1.15f;
        lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
    }

    void FrameRuntimeCamera(CQBLevelData levelData)
    {
        if (enableDesktopTrainingRig || usingPlayerPrefabRuntime)
            return;

        if (!frameCameraAfterGenerate || levelData == null)
            return;

        var bounds = ComputeBounds(levelData.rooms, levelData.corridors);
        float width = bounds.maxX - bounds.minX;
        float depth = bounds.maxY - bounds.minY;
        if (width <= eps || depth <= eps)
            return;

        Camera cam = targetCamera != null ? targetCamera : Camera.main;
        if (cam == null)
            cam = FindObjectOfType<Camera>();

        if (cam == null)
        {
            GameObject camGo = new GameObject("CQB_Runtime_Camera");
            cam = camGo.AddComponent<Camera>();
            camGo.tag = "MainCamera";
        }

        float centerX = (bounds.minX + bounds.maxX) * 0.5f;
        float centerZ = (bounds.minY + bounds.maxY) * 0.5f;
        float maxDim = Mathf.Max(width, depth);
        float y = Mathf.Max(cameraHeight, maxDim + cameraPadding);

        cam.transform.position = new Vector3(centerX, y, centerZ);
        cam.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
        cam.nearClipPlane = 0.1f;
        cam.farClipPlane = Mathf.Max(500f, y + wallHeight + 100f);

        if (useOrthographicRuntimeCamera)
        {
            cam.orthographic = true;
            cam.orthographicSize = (maxDim * 0.5f) + Mathf.Max(0f, cameraPadding);
        }

        if (verboseLogs)
            Debug.Log($"Camara encuadrada en mapa CQB: center=({centerX:F1}, {centerZ:F1}), size={maxDim:F1}");
    }

    List<CQBDoor> DedupeDoors(CQBDoor[] doors, out int removed)
    {
        removed = 0;
        var result = new List<CQBDoor>();
        if (doors == null) return result;
        var seen = new HashSet<string>();
        foreach (var d in doors)
        {
            if (d == null) continue;
            if (d.type != "normal" && d.type != "forced" && d.type != "interior" && d.type != "repair" && d.type != "loop" && d.type != "loop_guarantee") continue;
            string key = !string.IsNullOrEmpty(d.id) ? d.id : DoorKey(d);
            if (!seen.Add(key)) { removed++; continue; }
            result.Add(d);
        }
        return result;
    }

    string DoorKey(CQBDoor d)
    {
        float rx = Mathf.Round(d.x * 1000f) / 1000f; float ry = Mathf.Round(d.y * 1000f) / 1000f;
        return $"{d.axis}:{rx:F3}:{ry:F3}:{d.type}";
    }

    void SpawnDoorVisuals(List<CQBDoor> doors, Transform parent)
    {
        int i = 0;
        foreach (var door in doors)
        {
            float width = door.width > eps ? door.width : doorWidth;
            float height = door.height > eps ? door.height : doorHeight;
            CreateHingedDoor(door, i, width, height, parent);
            i++;
        }
    }

    GameObject CreateHingedDoor(CQBDoor door, int index, float width, float height, Transform parent)
    {
        bool horizontal = door.axis == "x";
        float panelThickness = Mathf.Clamp(doorPanelThickness, 0.035f, Mathf.Max(0.04f, wallThickness * 0.75f));
        string name = $"Door_{index}_Room{door.room_id}_{door.type}";

        float hingeX;
        float hingeZ;
        Vector3 panelLocalPosition;
        Vector3 panelScale;
        float openAngle;

        if (horizontal)
        {
            hingeX = door.x - (width * 0.5f);
            hingeZ = door.y;
            panelLocalPosition = new Vector3(width * 0.5f, height * 0.5f, 0f);
            panelScale = new Vector3(width, height, panelThickness);
            openAngle = door.wall == "bottom" ? -doorOpenAngle : doorOpenAngle;
        }
        else
        {
            hingeX = door.x;
            hingeZ = door.y - (width * 0.5f);
            panelLocalPosition = new Vector3(0f, height * 0.5f, width * 0.5f);
            panelScale = new Vector3(panelThickness, height, width);
            openAngle = door.wall == "left" ? doorOpenAngle : -doorOpenAngle;
        }

        GameObject hinge = new GameObject(name + "_Hinge");
        hinge.transform.SetParent(parent);
        hinge.transform.position = new Vector3(hingeX, 0f, hingeZ);
        hinge.transform.rotation = Quaternion.identity;

        GameObject panel = GameObject.CreatePrimitive(PrimitiveType.Cube);
        panel.name = name + "_Panel";
        panel.transform.SetParent(hinge.transform, false);
        panel.transform.localPosition = panelLocalPosition;
        panel.transform.localRotation = Quaternion.identity;
        panel.transform.localScale = panelScale;

        Renderer renderer = panel.GetComponent<Renderer>();
        if (doorMaterial != null)
            renderer.material = doorMaterial;
        else
            renderer.material.color = FallbackColorForBlock(name);

        CQBDoorInteractable interactable = hinge.AddComponent<CQBDoorInteractable>();
        interactable.Initialize(door, panel.GetComponent<Collider>(), renderer, openAngle);

        return hinge;
    }

    struct EdgeKey : IEquatable<EdgeKey> { public bool horizontal; public float fixedCoord, a0, a1; public bool Equals(EdgeKey o) { return horizontal == o.horizontal && Mathf.Abs(fixedCoord - o.fixedCoord) < 0.0005f && Mathf.Abs(a0 - o.a0) < 0.0005f && Mathf.Abs(a1 - o.a1) < 0.0005f; } public override int GetHashCode() { return (horizontal ? 1 : 0, Mathf.RoundToInt(fixedCoord * 1000f), Mathf.RoundToInt(a0 * 1000f), Mathf.RoundToInt(a1 * 1000f)).GetHashCode(); } }

    int GenerateWallsWithDoorHoles(CQBRoom[] rooms, List<CQBDoor> doors, Transform parent)
    {
        if (rooms == null) return 0;
        var edgeToDoors = new Dictionary<EdgeKey, List<float>>();
        var edgeMeta = new Dictionary<EdgeKey, (string name, bool horizontal, float fixedCoord, float a0, float a1)>();

        foreach (var r in rooms)
        {
            AddEdge(r, "bottom", ref edgeToDoors, ref edgeMeta); AddEdge(r, "top", ref edgeToDoors, ref edgeMeta);
            AddEdge(r, "left", ref edgeToDoors, ref edgeMeta); AddEdge(r, "right", ref edgeToDoors, ref edgeMeta);
        }

        int unassigned = 0;
        foreach (var d in doors)
        {
            if (!TryAddDoorOpeningByGeometry(d, edgeToDoors, edgeMeta))
                unassigned++;
        }

        int wid = 0;
        foreach (var kv in edgeToDoors)
        {
            var ek = kv.Key; var openings = kv.Value; var meta = edgeMeta[ek];
            openings.Sort(); openings = openings.Select(v => Mathf.Round(v * 1000f) / 1000f).Distinct().ToList();
            GenerateWallSegmentsWithOpenings(wid++, meta.name, meta.horizontal, meta.fixedCoord, meta.a0, meta.a1, openings, parent);
        }
        return unassigned;
    }

    void AddEdge(CQBRoom r, string wall, ref Dictionary<EdgeKey, List<float>> edgeToDoors, ref Dictionary<EdgeKey, (string name, bool horizontal, float fixedCoord, float a0, float a1)> edgeMeta) { bool h = (wall == "top" || wall == "bottom"); float fc = h ? (wall == "bottom" ? r.y : r.y + r.h) : (wall == "left" ? r.x : r.x + r.w); float a0 = h ? r.x : r.y; float a1 = h ? (r.x + r.w) : (r.y + r.h); EdgeKey ek = new EdgeKey { horizontal = h, fixedCoord = Mathf.Round(fc * 1000f) / 1000f, a0 = Mathf.Round(a0 * 1000f) / 1000f, a1 = Mathf.Round(a1 * 1000f) / 1000f }; if (!edgeToDoors.ContainsKey(ek)) { edgeToDoors[ek] = new List<float>(); edgeMeta[ek] = ($"Wall_{wall}_edge_{ek.fixedCoord:F3}", h, ek.fixedCoord, ek.a0, ek.a1); } }

    bool TryAddDoorOpeningByGeometry(CQBDoor d, Dictionary<EdgeKey, List<float>> edgeToDoors, Dictionary<EdgeKey, (string name, bool horizontal, float fixedCoord, float a0, float a1)> edgeMeta)
    {
        bool doorHorizontal = d.axis == "x";
        float fixedCoord = doorHorizontal ? d.y : d.x;
        float openingPos = doorHorizontal ? d.x : d.y;
        float width = d.width > eps ? d.width : doorWidth;
        float tolerance = Mathf.Max(0.25f, wallThickness * 1.5f);
        bool added = false;

        foreach (var kv in edgeMeta)
        {
            var meta = kv.Value;
            if (meta.horizontal != doorHorizontal)
                continue;

            if (Mathf.Abs(meta.fixedCoord - fixedCoord) > tolerance)
                continue;

            if (openingPos < meta.a0 - width * 0.5f - tolerance || openingPos > meta.a1 + width * 0.5f + tolerance)
                continue;

            edgeToDoors[kv.Key].Add(Mathf.Clamp(openingPos, meta.a0, meta.a1));
            added = true;
        }

        return added;
    }

    void GenerateWallSegmentsWithOpenings(int id, string baseName, bool horizontal, float fixedCoord, float a0, float a1, List<float> openings, Transform parent)
    {
        if (openings == null || openings.Count == 0) { CreateWallSegment(id, baseName, horizontal, fixedCoord, a0, a1, 0.0f, wallHeight, parent); return; }
        float cursor = a0;
        foreach (float pos in openings)
        {
            float openStart = Mathf.Max(pos - (doorWidth / 2f), a0); float openEnd = Mathf.Min(pos + (doorWidth / 2f), a1);
            if (openStart > cursor + eps) CreateWallSegment(id, baseName, horizontal, fixedCoord, cursor, openStart, 0.0f, wallHeight, parent);
            if (wallHeight > doorHeight + eps && openEnd > openStart + eps) CreateWallSegment(id, baseName + "_Lintel", horizontal, fixedCoord, openStart, openEnd, doorHeight, wallHeight - doorHeight, parent);
            cursor = openEnd;
        }
        if (a1 > cursor + eps) CreateWallSegment(id, baseName, horizontal, fixedCoord, cursor, a1, 0.0f, wallHeight, parent);
    }

    void CreateWallSegment(int id, string baseName, bool horizontal, float fixedCoord, float seg0, float seg1, float yOffset, float height, Transform parent)
    {
        float len = seg1 - seg0; if (len <= eps) return;
        wallSegmentsCreated++; if (baseName.Contains("_Lintel")) lintelsCreated++;
        string name = $"{baseName}_{id}_{(horizontal ? "H" : "V")}_{seg0:F2}_{seg1:F2}";
        float x = horizontal ? seg0 : fixedCoord - (wallThickness / 2f); float y = horizontal ? fixedCoord - (wallThickness / 2f) : seg0;
        CreateBlock(name, x, y, horizontal ? len : wallThickness, horizontal ? wallThickness : len, yOffset, height, wallMaterial, parent);
    }

    GameObject CreateBlock(string name, float x, float y, float w, float h, float yOffset, float height, Material mat, Transform parent)
    {
        GameObject cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
        cube.name = name;
        cube.transform.SetParent(parent);
        cube.transform.localScale = new Vector3(w, height, h);
        cube.transform.position = new Vector3(x + (w / 2.0f), yOffset + (height / 2.0f), y + (h / 2.0f));

        Renderer renderer = cube.GetComponent<Renderer>();
        if (mat != null)
            renderer.material = mat;
        else
            renderer.material.color = FallbackColorForBlock(name);

        return cube;
    }

    Color FallbackColorForBlock(string name)
    {
        if (name.StartsWith("Wall_"))
            return new Color(0.18f, 0.19f, 0.21f, 1f);
        if (name.StartsWith("Door_"))
            return new Color(0.06f, 0.65f, 0.28f, 1f);
        if (name.StartsWith("Corridor_"))
            return new Color(0.48f, 0.52f, 0.57f, 1f);
        if (name.Contains("_Dominant"))
            return new Color(0.95f, 0.84f, 0.33f, 1f);
        if (name.StartsWith("Room_"))
            return new Color(0.78f, 0.88f, 0.82f, 1f);
        return Color.white;
    }
}

public class CQBDoorInteractable : MonoBehaviour
{
    public string doorId;
    public int roomId;
    public bool IsOpen => isOpen;
    public bool IsAnimating => animationRoutine != null;
    public bool IsObstructed => obstructed;
    public bool PanelColliderBlocks => panelCollider != null && panelCollider.enabled && !panelCollider.isTrigger;

    bool isOpen, targetOpen, obstructed;
    Quaternion closedLocalRotation, openLocalRotation;
    Collider panelCollider;
    Coroutine animationRoutine;
    const float ToggleSeconds = .32f;

    public void Initialize(CQBDoor door, Collider blockingCollider, Renderer renderer, float openAngle)
    {
        doorId = !string.IsNullOrEmpty(door.id) ? door.id : gameObject.name;
        roomId = door.room_id;
        closedLocalRotation = transform.localRotation;
        openLocalRotation = closedLocalRotation * Quaternion.Euler(0f, openAngle, 0f);
        panelCollider = blockingCollider;
        SetOpen(false, true);
    }

    public void Toggle()
    {
        SetOpen(obstructed ? targetOpen : animationRoutine != null ? !targetOpen : !isOpen, false);
    }

    public void SetOpen(bool open, bool instant)
    {
        if (animationRoutine != null) { StopCoroutine(animationRoutine); animationRoutine = null; }
        targetOpen = open; obstructed = false;
        if (instant)
        {
            transform.localRotation = open ? openLocalRotation : closedLocalRotation;
            isOpen = open; ApplyPhysicalState(); return;
        }
        Quaternion goal = open ? openLocalRotation : closedLocalRotation;
        if (ActorInSweep(transform.localRotation, goal))
        {
            obstructed = true;
            Debug.Log("[CQB_DOOR_OBSTRUCTED] Despeja el recorrido de la puerta: " + doorId);
            return;
        }
        animationRoutine = StartCoroutine(AnimateDoor(open));
    }

    bool ActorInSweep(Quaternion from, Quaternion to)
    {
        var box = panelCollider as BoxCollider;
        if (box == null) return false;
        Vector3 localCenter = transform.InverseTransformPoint(box.transform.TransformPoint(box.center));
        Vector3 half = Vector3.Scale(box.size, box.transform.lossyScale) * .5f;
        half = new Vector3(Mathf.Max(.005f, half.x-.005f), Mathf.Max(.005f, half.y-.005f), Mathf.Max(.005f, half.z-.005f));
        int samples = Mathf.Max(1, Mathf.CeilToInt(Quaternion.Angle(from,to)/8f));
        for (int i=1;i<=samples;i++)
        {
            Quaternion localPose=Quaternion.Slerp(from,to,i/(float)samples);
            Quaternion worldPose=transform.parent!=null?transform.parent.rotation*localPose:localPose;
            Vector3 center=transform.position+worldPose*localCenter;
            foreach(var other in Physics.OverlapBox(center,half,worldPose,~0,QueryTriggerInteraction.Ignore))
                if(other.GetComponentInParent<CharacterController>()!=null || other.attachedRigidbody!=null)
                    return true;
        }
        return false;
    }

    IEnumerator AnimateDoor(bool open)
    {
        Quaternion from=transform.localRotation;
        Quaternion goal=open?openLocalRotation:closedLocalRotation;
        float elapsed=0f;
        ApplyPhysicalState();
        while(elapsed<ToggleSeconds)
        {
            elapsed+=Time.deltaTime;
            float t=Mathf.Clamp01(elapsed/ToggleSeconds);t=t*t*(3f-2f*t);
            Quaternion next=Quaternion.Slerp(from,goal,t);
            if(ActorInSweep(transform.localRotation,next))
            {
                obstructed=true;animationRoutine=null;
                Debug.Log("[CQB_DOOR_OBSTRUCTED] Movimiento detenido: " + doorId);
                yield break;
            }
            transform.localRotation=next;Physics.SyncTransforms();
            yield return null;
        }
        transform.localRotation=goal;isOpen=open;ApplyPhysicalState();animationRoutine=null;
    }

    void ApplyPhysicalState()
    {
        // A real open leaf remains solid; passage depends on its rotated position.
        if(panelCollider!=null){panelCollider.enabled=true;panelCollider.isTrigger=false;}
        Physics.SyncTransforms();
        // The surface material is intentionally independent of logical door state.
    }
}
