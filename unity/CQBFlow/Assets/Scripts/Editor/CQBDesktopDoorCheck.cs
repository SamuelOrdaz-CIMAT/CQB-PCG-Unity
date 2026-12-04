#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

// A controlled CharacterController aperture check, not a human-navigation trial.
public static class CQBDesktopDoorCheck
{
    [Serializable] public class State
    {
        public string phase;
        public bool isOpen;
        public bool animating;
        public bool panelBlocks;
        public Quaternion localRotation;
        public Vector3 playerPosition;
        public Color surfaceColor;
    }
    [Serializable] public class Report
    {
        public string utc, sessionId, mapId, fixtureSha256, consumerSha256, probeSha256, doorId;
        public string method = "v3: solid leaf in open and closed poses; stable surface color; incremental forward and reverse capsule sweeps at <=0.04 m per Move. Single-move diagnostics retained. Not human-input or VR validation.";
        public string status = "in_progress", failure;
        public bool completed, passed;
        public float requestedTravel, closedTravel, openTravel, expectedAngle, measuredOpenAngle, measuredClosedAngle;
        public Vector3 start, end;
        public float capsuleRadius, capsuleHeight;
        public float capsuleCenterY, capsuleStepOffset, singleClosedTravel, singleOpenTravel, maximumMoveIncrement = .04f;
        public bool closedBlocked, openPassed, openStateCorrect, closedStateCorrect;
        public bool reversePassed, materialColorStable;
        public float reverseTravel;
        public int closedCollisionFlags, openCollisionFlags;
        public State closed, open, closedAgain;
        public CQBDesktopContactRecorder.Contact[] closedContacts, openContacts;
        public CQBDesktopContactRecorder.Contact[] singleClosedContacts, singleOpenContacts;
    }
    static CQBLevelGenerator generator;
    static CQBDoorInteractable door;
    static CharacterController controller;
    static CQBDesktopContactRecorder contacts;
    static Vector3 savedPosition;
    static Quaternion savedRotation;
    static bool savedOpen;
    static Vector3 normal;
    static double since;
    static int stage;
    static Report report;
    static System.Collections.Generic.Queue<string> batchQueue;
    static System.Collections.Generic.List<Report> batchResults;
    static string batchId;

    [MenuItem("Tools/CQB/Comprobar puerta y paso %#k")]
    public static void Begin()
    {
        BeginForDoor(null);
    }

    [MenuItem("Tools/CQB/Comprobar todas las puertas %#l")]
    public static void BeginAll()
    {
        if (report != null || batchQueue != null) { Debug.LogWarning("Hay una comprobacion activa."); return; }
        var g = UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if (!EditorApplication.isPlaying || g == null || g.CurrentLevelData == null) return;
        batchQueue = new System.Collections.Generic.Queue<string>(g.CurrentLevelData.doors.Select(d => d.id).Distinct());
        batchResults = new System.Collections.Generic.List<Report>(); batchId = Guid.NewGuid().ToString("N");
        RunNext();
    }

    [Serializable] class BatchReport
    {
        public string id, utc;
        public bool allPassed;
        public Report[] doors;
    }

    static void RunNext()
    {
        if (batchQueue.Count == 0)
        {
            var result = new BatchReport { id = batchId, utc = DateTime.UtcNow.ToString("o"), doors = batchResults.ToArray(), allPassed = batchResults.Count > 0 && batchResults.All(r => r.completed && r.passed) };
            string directory = Path.GetFullPath(Path.Combine(Application.dataPath, "../DesktopEvidence")); Directory.CreateDirectory(directory);
            string path = Path.Combine(directory, "door_batch_" + batchId + ".json"); File.WriteAllText(path, JsonUtility.ToJson(result,true));
            Debug.Log("[CQB_DOOR_BATCH] " + result.doors.Length + " allPassed=" + result.allPassed + " | " + path);
            batchQueue = null; batchResults = null; if (generator != null) generator.DesktopProbeActive = false;
            return;
        }
        string id = batchQueue.Dequeue(); BeginForDoor(id);
        if (report == null)
        {
            batchResults.Add(new Report { doorId = id, status = "could_not_start", completed = false, passed = false });
            EditorApplication.delayCall += RunNext;
        }
    }

    static void BeginForDoor(string requestedId)
    {
        if (report != null) { Debug.LogWarning("Ya existe una comprobacion de puerta activa."); return; }
        if (!EditorApplication.isPlaying || EditorApplication.isPaused) { Debug.LogWarning("La comprobacion requiere Play activo sin pausa."); return; }
        generator = UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if (generator == null || !generator.useOfflineFixture || generator.DesktopPlayer == null)
        { Debug.LogWarning("Se requiere la prueba de escritorio con JSON guardado y jugador disponible."); return; }
        var data = generator.CurrentLevelData;
        var primary = data.funnel_events == null ? null : data.funnel_events.FirstOrDefault(e => e != null && e.primary);
        var target = requestedId != null ? data.doors.FirstOrDefault(d => d.id == requestedId) : primary != null ? data.doors.FirstOrDefault(d => d.id == primary.door) : data.doors.FirstOrDefault();
        if (target == null) { Debug.LogError("La entrada de prueba no identifica la puerta de control esperada."); return; }
        door = UnityEngine.Object.FindObjectsOfType<CQBDoorInteractable>().FirstOrDefault(d => d.doorId == target.id);
        controller = generator.DesktopPlayer.GetComponent<CharacterController>();
        if (door == null || controller == null) { Debug.LogError("Falta la puerta o la capsula de escritorio."); return; }
        contacts = controller.gameObject.AddComponent<CQBDesktopContactRecorder>();
        savedPosition = controller.transform.position; savedRotation = controller.transform.rotation; savedOpen = door.IsOpen;
        float swingSign = target.axis == "x" ? (target.wall == "bottom" ? 1f : -1f) : (target.wall == "left" ? 1f : -1f);
        normal = (target.axis == "x" ? Vector3.forward : Vector3.right) * swingSign;
        float offset = controller.radius + generator.wallThickness + .35f;
        Vector3 center = new Vector3(target.x, savedPosition.y, target.y);
        report = new Report {
            utc = DateTime.UtcNow.ToString("o"), sessionId = Guid.NewGuid().ToString("N"),
            mapId = data.meta != null ? data.meta.map_id : "", fixtureSha256 = generator.OfflineFixtureSha256,
            consumerSha256 = Hash(Path.Combine(Application.dataPath, "Scripts/CQBLevelGenerator.cs")),
            probeSha256 = Hash(Path.Combine(Application.dataPath, "Scripts/Editor/CQBDesktopDoorCheck.cs")),
            doorId = door.doorId, start = center - normal * offset, end = center + normal * offset,
            requestedTravel = offset * 2f, expectedAngle = Mathf.Abs(generator.doorOpenAngle),
            capsuleRadius = controller.radius, capsuleHeight = controller.height,
            capsuleCenterY = controller.center.y, capsuleStepOffset = controller.stepOffset
        };
        generator.DesktopProbeActive = true;
        stage = 0; since = EditorApplication.timeSinceStartup;
        EditorApplication.update += Tick;
        Debug.Log("[CQB_DOOR_CHECK] Inicio " + report.sessionId + ". Control temporal de capsula; se restaurara la posicion original.");
    }

    static string Hash(string file)
    {
        if (!File.Exists(file)) return "unavailable";
        using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(file))).Replace("-", "").ToLowerInvariant();
    }

    static void Place(Vector3 position)
    {
        controller.enabled = false; controller.transform.position = position; controller.enabled = true;
        Physics.SyncTransforms();
    }

    static State Capture(string phase)
    {
        return new State { phase = phase, isOpen = door.IsOpen, animating = door.IsAnimating,
            panelBlocks = door.PanelColliderBlocks, localRotation = door.transform.localRotation, playerPosition = controller.transform.position,
            surfaceColor = door.GetComponentsInChildren<Renderer>().First(r => r.name.EndsWith("_Panel")).sharedMaterial.color };
    }

    static int IncrementalSweep(float sign = 1f)
    {
        int flags = 0;
        float requested = 0f;
        while (requested < report.requestedTravel - .0001f)
        {
            float length = Mathf.Min(report.maximumMoveIncrement, report.requestedTravel - requested);
            flags |= (int)controller.Move(normal * length * sign);
            requested += length;
        }
        return flags;
    }

    static void Tick()
    {
        try
        {
            if (!EditorApplication.isPlaying || door == null || controller == null) throw new InvalidOperationException("Play termino o desaparecio un componente durante la comprobacion.");
            if (EditorApplication.timeSinceStartup - since > 8f) throw new TimeoutException("La fase excedio ocho segundos; no se asume que la animacion termino.");
            if (stage == 0)
            {
                door.SetOpen(false, true); Place(report.start);
                contacts.contacts.Clear(); contacts.capture = true;
                controller.Move(normal * report.requestedTravel);
                report.singleClosedTravel = Vector3.Dot(controller.transform.position - report.start, normal);
                contacts.capture = false; report.singleClosedContacts = contacts.contacts.ToArray();
                Place(report.start); contacts.contacts.Clear(); contacts.capture = true;
                report.closedCollisionFlags = IncrementalSweep();
                contacts.capture = false; report.closedContacts = contacts.contacts.ToArray();
                report.closedTravel = Vector3.Dot(controller.transform.position - report.start, normal);
                report.closed = Capture("closed_capsule_sweep");
                report.closedBlocked = report.closedTravel < report.requestedTravel - controller.radius && report.closed.panelBlocks;
                Place(report.start); door.Toggle(); stage = 1; since = EditorApplication.timeSinceStartup;
            }
            else if (stage == 1 && EditorApplication.timeSinceStartup - since > .45f && !door.IsAnimating)
            {
                report.measuredOpenAngle = Quaternion.Angle(report.closed.localRotation, door.transform.localRotation);
                Place(report.start);
                contacts.contacts.Clear(); contacts.capture = true;
                controller.Move(normal * report.requestedTravel);
                report.singleOpenTravel = Vector3.Dot(controller.transform.position - report.start, normal);
                contacts.capture = false; report.singleOpenContacts = contacts.contacts.ToArray();
                Place(report.start); contacts.contacts.Clear(); contacts.capture = true;
                report.openCollisionFlags = IncrementalSweep();
                contacts.capture = false; report.openContacts = contacts.contacts.ToArray();
                report.openTravel = Vector3.Dot(controller.transform.position - report.start, normal);
                report.open = Capture("open_capsule_sweep_after_animation");
                report.openPassed = Mathf.Abs(report.openTravel - report.requestedTravel) <= .08f;
                report.openStateCorrect = report.open.isOpen && report.open.panelBlocks && !report.open.animating && Mathf.Abs(report.measuredOpenAngle - report.expectedAngle) <= .5f;
                Place(report.end); IncrementalSweep(-1f);
                report.reverseTravel = Vector3.Dot(report.end - controller.transform.position, normal);
                report.reversePassed = Mathf.Abs(report.reverseTravel - report.requestedTravel) <= .08f;
                Place(report.start); door.Toggle(); stage = 2; since = EditorApplication.timeSinceStartup;
            }
            else if (stage == 2 && EditorApplication.timeSinceStartup - since > .45f && !door.IsAnimating)
            {
                report.closedAgain = Capture("closed_again_after_animation");
                report.measuredClosedAngle = Quaternion.Angle(report.closed.localRotation, door.transform.localRotation);
                report.closedStateCorrect = !report.closedAgain.isOpen && report.closedAgain.panelBlocks && !report.closedAgain.animating && report.measuredClosedAngle <= .5f;
                report.materialColorStable = report.closed.surfaceColor == report.open.surfaceColor && report.closed.surfaceColor == report.closedAgain.surfaceColor;
                report.completed = true;
                report.passed = report.closedBlocked && report.openPassed && report.reversePassed && report.openStateCorrect && report.closedStateCorrect && report.materialColorStable;
                report.status = report.passed ? "passed_for_this_controlled_aperture_check" : "failed_requires_inspection";
                Finish();
            }
        }
        catch (Exception error) { report.failure = error.ToString(); report.status = "incomplete_error"; Finish(); }
    }

    static void Finish()
    {
        EditorApplication.update -= Tick;
        var result = report;
        try
        {
            if (door != null) door.SetOpen(savedOpen, true);
            if (controller != null) { Place(savedPosition); controller.transform.rotation = savedRotation; }
        }
        finally
        {
            if (generator != null) generator.DesktopProbeActive = batchQueue != null && batchQueue.Count > 0;
            if (contacts != null) UnityEngine.Object.Destroy(contacts);
            string directory = Path.GetFullPath(Path.Combine(Application.dataPath, "../DesktopEvidence"));
            Directory.CreateDirectory(directory);
            string file = Path.Combine(directory, "door_" + result.sessionId + ".json");
            File.WriteAllText(file, JsonUtility.ToJson(result, true));
            Debug.Log("[CQB_DOOR_CHECK] " + result.status + " | " + file);
            report = null;
            if (batchQueue != null) { batchResults.Add(result); EditorApplication.delayCall += RunNext; }
        }
    }
}
#endif
