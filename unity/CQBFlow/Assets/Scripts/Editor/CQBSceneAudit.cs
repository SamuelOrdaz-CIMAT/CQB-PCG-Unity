#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

public static class CQBSceneAudit
{
    [Serializable] public class Check
    {
        public string id, detail;
        public bool pass;
        public Vector3 point;
    }
    [Serializable] public class DoorState
    {
        public string id;
        public Color closedColor, openColor;
        public bool colorStable, solidClosed, solidOpen;
    }
    [Serializable] public class Report
    {
        public string utc, id, mapId, fixtureSha256, consumerSha256;
        public string scope = "Current single scene: JSON floor boxes, sampled wall clearances, square-map boundary, ceiling presence, rendered floor area, and door visual/collider states. Not CQB suitability, human performance, VR, or exhaustive geometric proof.";
        public List<Check> floors = new List<Check>(), apertures = new List<Check>(), perimeter = new List<Check>(), ceilings = new List<Check>();
        public List<DoorState> doors = new List<DoorState>();
        public float expectedFootprintArea, renderedFloorArea;
        public bool floorAreaMatches;
        public int missingDoorObjects, blockingApertureSamples, openPerimeterSamples, missingCeilingSamples;
    }

    [MenuItem("Tools/CQB/Auditar escena 3D %#j")]
    public static void Run()
    {
        var g = UnityEngine.Object.FindObjectOfType<CQBLevelGenerator>();
        if (!EditorApplication.isPlaying || g == null || g.CurrentLevelData == null) { Debug.LogWarning("La auditoria requiere una escena cargada en Play."); return; }
        var data = g.CurrentLevelData; var root = GameObject.Find("CQB_Procedural_Level").transform;
        var report = new Report { utc = DateTime.UtcNow.ToString("o"), id = Guid.NewGuid().ToString("N"),
            mapId = data.meta != null ? data.meta.map_id : "", fixtureSha256 = g.OfflineFixtureSha256,
            consumerSha256 = Hash(Path.Combine(Application.dataPath, "Scripts/CQBLevelGenerator.cs")) };
        Transform floorRoot = root.Find("Floors"), walls = root.Find("Walls");
        var rectangles = new List<Rect>();
        foreach (var r in data.rooms)
        {
            rectangles.Add(new Rect(r.x, r.y, r.w, r.h));
            var target = floorRoot.Find("Rooms").Cast<Transform>().FirstOrDefault(t => t.name.StartsWith("Room_" + r.id + "_"));
            report.floors.Add(Floor("room_" + r.id, target, r.x, r.y, r.w, r.h));
        }
        for (int i = 0; i < data.corridors.Length; i++)
        {
            var c = data.corridors[i]; rectangles.Add(new Rect(c.x, c.y, c.w, c.h));
            var target = floorRoot.Find("Corridors").Cast<Transform>().FirstOrDefault(t => t.name.StartsWith("Corridor_" + i + "_"));
            report.floors.Add(Floor("corridor_" + i, target, c.x, c.y, c.w, c.h));
        }
        var live = root.GetComponentsInChildren<CQBDoorInteractable>().ToDictionary(d => d.doorId);
        Physics.SyncTransforms();
        foreach (var d in data.doors)
        {
            CQBDoorInteractable door;
            if (!live.TryGetValue(d.id, out door)) { report.missingDoorObjects++; continue; }
            var panel = door.GetComponentsInChildren<Renderer>().First(r => r.name.EndsWith("_Panel"));
            var collider = panel.GetComponent<Collider>();
            bool originalState = door.IsOpen;
            door.SetOpen(false, true);
            var state = new DoorState { id = d.id, closedColor = panel.sharedMaterial.color, solidClosed = collider.enabled && !collider.isTrigger };
            door.SetOpen(true, true); state.openColor = panel.sharedMaterial.color; state.solidOpen = collider.enabled && !collider.isTrigger;
            state.colorStable = Mathf.Abs(state.closedColor.r - state.openColor.r) + Mathf.Abs(state.closedColor.g - state.openColor.g) + Mathf.Abs(state.closedColor.b - state.openColor.b) < .001f;
            door.SetOpen(originalState, true); report.doors.Add(state);
            Vector3 normal = d.axis == "x" ? Vector3.forward : Vector3.right;
            Vector3 tangent = d.axis == "x" ? Vector3.right : Vector3.forward;
            float width = d.width > 0f ? d.width : g.doorWidth;
            foreach (float offset in new[] { -width * .35f, 0f, width * .35f })
            foreach (float height in new[] { .4f, 1.1f, 1.75f })
            {
                Vector3 center = new Vector3(d.x, height, d.y) + tangent * offset;
                var hits = Physics.RaycastAll(center - normal * .35f, normal, .7f, ~0, QueryTriggerInteraction.Ignore)
                    .Where(h => h.collider.transform.IsChildOf(walls)).ToArray();
                bool pass = hits.Length == 0;
                report.apertures.Add(new Check { id = d.id, point = center, pass = pass, detail = string.Join(";", hits.Select(h => h.collider.name)) });
                if (!pass) report.blockingApertureSamples++;
            }
        }
        float size = data.@params.MAP_SIZE;
        Transform envelope = root.Find("Presentation/Envelope");
        foreach (int edge in new[] { 0, 1, 2, 3 })
        for (float along = .25f; along < size; along += .5f)
        {
            Vector3 outward = edge == 0 ? Vector3.left : edge == 1 ? Vector3.right : edge == 2 ? Vector3.back : Vector3.forward;
            Vector3 point = edge < 2 ? new Vector3(edge == 0 ? 0f : size, 1.1f, along) : new Vector3(along, 1.1f, edge == 2 ? 0f : size);
            Vector3 inner = point - outward * .05f;
            if (!rectangles.Any(r => Contains(r, inner.x, inner.z))) continue;
            bool deliberateOpening = data.doors.Any(d => (new Vector2(d.x - point.x, d.y - point.z)).magnitude < (d.width > 0f ? d.width : g.doorWidth) * .5f + .02f);
            if (deliberateOpening) continue;
            bool blocked = Physics.RaycastAll(point - outward * .35f, outward, .7f, ~0, QueryTriggerInteraction.Ignore)
                .Any(h => h.collider.transform.IsChildOf(walls) || (envelope != null && h.collider.transform.IsChildOf(envelope)));
            report.perimeter.Add(new Check { id = "edge_" + edge, point = point, pass = blocked, detail = blocked ? "wall" : "no wall" });
            if (!blocked) report.openPerimeterSamples++;
        }
        Transform ceiling = root.Find("Presentation/Ceiling");
        for (int i = 0; i < rectangles.Count; i++)
        {
            var r = rectangles[i]; Vector3 p = new Vector3(r.center.x, 1.8f, r.center.y);
            bool covered = ceiling != null && Physics.RaycastAll(p, Vector3.up, g.wallHeight, ~0, QueryTriggerInteraction.Ignore).Any(h => h.collider.transform == ceiling);
            report.ceilings.Add(new Check { id = "space_" + i, point = p, pass = covered, detail = covered ? "ceiling" : "no ceiling collider" });
            if (!covered) report.missingCeilingSamples++;
        }
        report.expectedFootprintArea = UnionArea(rectangles);
        foreach (var filter in root.GetComponentsInChildren<MeshFilter>())
        {
            var renderer = filter.GetComponent<Renderer>();
            if (renderer == null || !renderer.enabled || !(filter.transform.IsChildOf(floorRoot) || filter.name == "FinishFloor")) continue;
            var mesh = filter.sharedMesh; if (mesh == null) continue;
            var vertices = mesh.vertices; var normals = mesh.normals; var triangles = mesh.triangles;
            for (int i = 0; i < triangles.Length; i += 3)
            {
                if (Vector3.Dot(filter.transform.TransformDirection(normals[triangles[i]]), Vector3.up) < .9f) continue;
                Vector3 a = filter.transform.TransformPoint(vertices[triangles[i]]), b = filter.transform.TransformPoint(vertices[triangles[i+1]]), c = filter.transform.TransformPoint(vertices[triangles[i+2]]);
                report.renderedFloorArea += Mathf.Abs(Vector3.Cross(b-a,c-a).y) * .5f;
            }
        }
        report.floorAreaMatches = Mathf.Abs(report.renderedFloorArea - report.expectedFootprintArea) < .02f;
        string directory = Path.GetFullPath(Path.Combine(Application.dataPath, "../DesktopEvidence")); Directory.CreateDirectory(directory);
        string file = Path.Combine(directory, "scene_audit_" + report.id + ".json"); File.WriteAllText(file, JsonUtility.ToJson(report, true));
        Debug.Log("[CQB_SCENE_AUDIT] " + file + " | aperture hits=" + report.blockingApertureSamples + " boundary gaps=" + report.openPerimeterSamples + " ceiling missing=" + report.missingCeilingSamples);
    }

    static string Hash(string path) { using (var s = SHA256.Create()) return BitConverter.ToString(s.ComputeHash(File.ReadAllBytes(path))).Replace("-", "").ToLowerInvariant(); }
    static bool Contains(Rect r, float x, float y) { return x >= r.xMin && x <= r.xMax && y >= r.yMin && y <= r.yMax; }
    static Check Floor(string id, Transform t, float x, float z, float w, float h)
    {
        var collider = t != null ? t.GetComponent<Collider>() : null;
        bool pass = collider != null && Vector3.Distance(collider.bounds.center, new Vector3(x + w/2f,.05f,z+h/2f)) < .001f && Vector3.Distance(collider.bounds.size,new Vector3(w,.1f,h)) < .001f;
        return new Check { id = id, pass = pass, detail = pass ? "bounds match JSON extrusion" : "missing or different bounds" };
    }
    // Independent area reference: sweep x intervals and merge covered y intervals.
    static float UnionArea(List<Rect> rectangles)
    {
        var xs = rectangles.SelectMany(r => new[] {r.xMin,r.xMax}).Distinct().OrderBy(x => x).ToArray(); float area = 0f;
        for (int i = 0; i < xs.Length-1; i++)
        {
            float middle = (xs[i]+xs[i+1])*.5f;
            var intervals = rectangles.Where(r => middle > r.xMin && middle < r.xMax).OrderBy(r => r.yMin).ToArray();
            if (intervals.Length == 0) continue;
            float lo = intervals[0].yMin, hi = intervals[0].yMax, covered = 0f;
            foreach (var r in intervals.Skip(1)) { if (r.yMin > hi) {covered += hi-lo;lo=r.yMin;hi=r.yMax;} else hi = Mathf.Max(hi,r.yMax); }
            area += (covered + hi-lo)*(xs[i+1]-xs[i]);
        }
        return area;
    }
}
#endif
