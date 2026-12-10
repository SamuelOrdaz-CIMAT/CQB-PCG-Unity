using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

// Desktop navigation aid. Positions are projected from JSON/Unity coordinates,
// not from a cropped reference image or a localization estimate.
public sealed class CQBNavigationMap
{
    static readonly Color Panel = new Color32(18, 27, 39, 250);
    static readonly Color Surface = new Color32(13, 20, 30, 255);
    static readonly Color Room = new Color32(43, 58, 76, 255);
    static readonly Color Corridor = new Color32(69, 87, 105, 255);
    static readonly Color ActiveRoom = new Color32(29, 80, 100, 255);
    static readonly Color Accent = new Color32(67, 216, 245, 255);
    static readonly Color Muted = new Color32(163, 181, 200, 255);
    static readonly Color ClosedDoor = new Color32(250, 191, 75, 255);
    static readonly Color OpenDoor = new Color32(86, 215, 164, 255);
    static readonly Color Occupant = new Color32(202, 168, 255, 255);
    readonly Dictionary<string, CQBDoorInteractable> doors = new Dictionary<string, CQBDoorInteractable>();
    GUIStyle card, title, subtitle, roomLabel, dimLabel, small, chip;
    Texture2D rounded;
    bool expanded;
    bool showOccupants = true;
    public void SetOccupantsVisible(bool visible) { showOccupants=visible; }
    public bool OccupantsVisible => showOccupants;
    public int LastDrawnOccupants {get;private set;}
    public static CQBSoldierOccupant[] OccupantsForMap(CQBLevelData data,string hash,bool evaluationLocked,bool enabled=true)
    {
        if(evaluationLocked||!enabled||data==null||data.meta==null||string.IsNullOrEmpty(hash))return new CQBSoldierOccupant[0];
        var root=GameObject.Find("CQB_Procedural_Level");
        return root==null?new CQBSoldierOccupant[0]:root.GetComponentsInChildren<CQBSoldierOccupant>()
            .Where(a=>a.mapId==data.meta.map_id&&a.inputSha256==hash).OrderBy(a=>a.occupantId).ToArray();
    }
    public static CQBSoldierOccupant[] OccupantsForNavigation(CQBLevelData data,string hash,bool evaluationLocked,CQBDesktopActivity.Configuration config,bool enabled=true)
    {
        // Fixing an input is not a blind navigation task. In the guided case,
        // show live A/B positions independently of the observer's P1/P2 points.
        bool guided=config!=null&&data!=null&&data.meta!=null&&config.mapId==data.meta.map_id&&config.inputSha256==hash;
        return OccupantsForMap(data,hash,evaluationLocked&&!guided,enabled);
    }
    public static string ObservationPointLabel(string point)=>"Tú: "+point;
    public const string GuidedLegend="P1/P2: tú · A/B: ocupantes · D: puerta";
    float lastDoorRefresh = -1f;

    public void Invalidate() { doors.Clear(); lastDoorRefresh = -1f; }
    public void ToggleExpanded() { expanded = !expanded; }
    public void Dispose() { if (rounded != null) UnityEngine.Object.Destroy(rounded); }

    void EnsureStyles()
    {
        if (card != null) return;
        rounded = new Texture2D(32, 32, TextureFormat.RGBA32, false);
        rounded.hideFlags = HideFlags.HideAndDontSave;
        rounded.wrapMode = TextureWrapMode.Clamp;
        for (int y = 0; y < 32; y++)
        for (int x = 0; x < 32; x++)
        {
            float dx = Mathf.Max(Mathf.Abs(x - 15.5f) - 7.5f, 0f);
            float dy = Mathf.Max(Mathf.Abs(y - 15.5f) - 7.5f, 0f);
            float alpha = Mathf.Clamp01(8f - Mathf.Sqrt(dx * dx + dy * dy));
            rounded.SetPixel(x, y, new Color(1f, 1f, 1f, alpha));
        }
        rounded.Apply();
        card = new GUIStyle { border = new RectOffset(10, 10, 10, 10) };
        card.normal.background = rounded;
        title = Label(16, Color.white, FontStyle.Bold);
        subtitle = Label(18, Color.white, FontStyle.Bold);
        roomLabel = Label(13, new Color32(223, 234, 244, 255), FontStyle.Bold);
        roomLabel.alignment = TextAnchor.MiddleCenter;
        dimLabel = Label(12, Muted); dimLabel.alignment = TextAnchor.MiddleCenter;
        small = Label(14, Muted);
        chip = new GUIStyle(GUI.skin.button) { fontSize = 12, padding = new RectOffset(3, 3, 1, 1) };
        chip.normal.textColor = Color.white;
    }

    static GUIStyle Label(int size, Color color, FontStyle weight = FontStyle.Normal)
    {
        var style = new GUIStyle(GUI.skin.label) { fontSize = size, fontStyle = weight, padding = new RectOffset(0, 0, 0, 0) };
        style.normal.textColor = color;
        return style;
    }

    public void DrawControls(bool evaluationLocked=false)
    {
        Matrix4x4 old = GUI.matrix;
        float scale = InterfaceScale();
        GUI.matrix = old * Matrix4x4.Scale(new Vector3(scale, scale, 1f));
        try { DrawControlsLayout(evaluationLocked); }
        finally { GUI.matrix = old; }
    }

    float InterfaceScale()
    {
        return CQBDesktopInterface.InterfaceScale;
    }

    void DrawControlsLayout(bool evaluationLocked)
    {
        EnsureStyles();
        Card(new Rect(16f, 16f, 290f, 100f), Panel);
        GUI.Label(new Rect(32f, 29f, 250f, 22f), evaluationLocked?"EVALUACIÓN":"EXPLORACIÓN", title);
        GUI.Label(new Rect(32f, 56f, 255f, 18f), "WASD mover   |   Botón derecho mirar", small);
        GUI.Label(new Rect(32f, 77f, 255f, 18f), "E puerta   |   F4 mapa   |   M ampliar", small);
        GUI.Label(new Rect(32f, 96f, 255f, 16f), "R volver al inicio   |   F3 diagnóstico", small);
    }

    public void DrawDoorPrompt(string text)
    {
        EnsureStyles();
        Matrix4x4 old = GUI.matrix;
        float scale = InterfaceScale();
        GUI.matrix = old * Matrix4x4.Scale(new Vector3(scale, scale, 1f));
        try
        {
            float x = Screen.width / scale * .5f - 115f;
            float y = Screen.height / scale - 183f;
            Card(new Rect(x, y, 230f, 46f), Panel);
            var prompt = new GUIStyle(title) { alignment = TextAnchor.MiddleCenter };
            GUI.Label(new Rect(x + 8f, y + 10f, 214f, 26f), text, prompt);
        }
        finally { GUI.matrix = old; }
    }

    void Card(Rect rect, Color color)
    {
        Color old = GUI.color;
        GUI.color = color; GUI.Box(rect, GUIContent.none, card); GUI.color = old;
    }

    static void Fill(Rect rect, Color color)
    {
        Color old = GUI.color;
        GUI.color = color; GUI.DrawTexture(rect, Texture2D.whiteTexture); GUI.color = old;
    }

    static void Border(Rect r, Color c, float w = 1f)
    {
        Fill(new Rect(r.x, r.y, r.width, w), c); Fill(new Rect(r.x, r.yMax - w, r.width, w), c);
        Fill(new Rect(r.x, r.y, w, r.height), c); Fill(new Rect(r.xMax - w, r.y, w, r.height), c);
    }

    public static Vector2 Project(float x, float z, float mapSize, Rect r)
    {
        return new Vector2(r.x + x / mapSize * r.width, r.yMax - z / mapSize * r.height);
    }

    static Rect ProjectRect(float x, float z, float w, float h, float mapSize, Rect r)
    {
        Vector2 topLeft = Project(x, z + h, mapSize, r);
        return new Rect(topLeft.x, topLeft.y, w / mapSize * r.width, h / mapSize * r.height);
    }

    static void Line(Vector2 a, Vector2 b, Color c, float width)
    {
        Vector2 delta = b - a;
        if (delta.sqrMagnitude < 0.001f) return;
        Matrix4x4 matrix = GUI.matrix;
        // Compose in local map coordinates so DPI scaling cannot displace the arrow.
        GUI.matrix = matrix * Matrix4x4.TRS(new Vector3(a.x, a.y, 0f),
            Quaternion.Euler(0f, 0f, Mathf.Atan2(delta.y, delta.x) * Mathf.Rad2Deg), Vector3.one);
        Fill(new Rect(0f, -width * .5f, delta.magnitude, width), c);
        GUI.matrix = matrix;
    }

    void RefreshDoors()
    {
        if (Time.unscaledTime - lastDoorRefresh < .25f) return;
        lastDoorRefresh = Time.unscaledTime;
        doors.Clear();
        var root = GameObject.Find("CQB_Procedural_Level");
        if (root == null) return;
        foreach (var d in root.GetComponentsInChildren<CQBDoorInteractable>())
            if (!string.IsNullOrEmpty(d.doorId)) doors[d.doorId] = d;
    }

    static CQBRoom ContainingRoom(CQBLevelData data, Vector3 p)
    {
        return data.rooms.Where(r => r != null && p.x >= r.x && p.x <= r.x + r.w && p.z >= r.y && p.z <= r.y + r.h)
            .OrderBy(r => r.w * r.h).FirstOrDefault();
    }

    // Returns true only when the user requests hiding this map.
    public bool Draw(CQBLevelData data, Transform player, Camera camera, CQBDoorInteractable focus, bool showPlayer, bool evaluationLocked=false,string hash="",CQBDesktopActivity activity=null)
    {
        Matrix4x4 old = GUI.matrix;
        float scale = InterfaceScale();
        GUI.matrix = old * Matrix4x4.Scale(new Vector3(scale, scale, 1f));
        try { return DrawLayout(data, player, camera, focus, showPlayer, Screen.width / scale, Screen.height / scale,evaluationLocked,hash,activity); }
        finally { GUI.matrix = old; }
    }

    bool DrawLayout(CQBLevelData data, Transform player, Camera camera, CQBDoorInteractable focus, bool showPlayer, float screenWidth, float screenHeight,bool evaluationLocked,string hash,CQBDesktopActivity activity)
    {
        if (data == null || data.rooms == null || data.rooms.Length == 0) return false;
        EnsureStyles(); RefreshDoors();
        Color savedColor = GUI.color; GUI.color = Color.white;
        float size = data.@params != null && data.@params.MAP_SIZE > 0f ? data.@params.MAP_SIZE : 50f;
        float maxWidth = Mathf.Min(screenWidth - 32f, screenHeight - 198f);
        float requestedWidth = expanded ? Mathf.Min(screenWidth * .65f, 620f) : Mathf.Clamp(screenWidth * .30f, 330f, 430f);
        float width = Mathf.Max(160f, Mathf.Min(requestedWidth, maxWidth));
        float side = width - 36f;
        float height = side + 174f;
        float x = expanded ? (screenWidth - width) * .5f : screenWidth - width - 16f;
        float y = expanded ? (screenHeight - height) * .5f : 16f;
        Rect panel = new Rect(x, y, width, height);
        Card(new Rect(x + 3f, y + 5f, width, height), new Color(0f, 0f, 0f, .28f));
        Card(panel, Panel);
        Fill(new Rect(x + 18f, y + 16f, 3f, 17f), Accent);
        GUI.Label(new Rect(x + 29f, y + 14f, width - 155f, 23f), evaluationLocked?"PLANO FIJO":"PLANO", title);
        if (GUI.Button(new Rect(panel.xMax - 104f, y + 12f, 42f, 25f), expanded ? "M  -" : "M  +", chip)) ToggleExpanded();
        bool hide = GUI.Button(new Rect(panel.xMax - 56f, y + 12f, 38f, 25f), new GUIContent("X","Cerrar mapa (F4)"), chip);

        Vector3 position = player != null ? player.position : Vector3.zero;
        CQBRoom currentRoom = player != null ? ContainingRoom(data, position) : null;
        bool inside = player != null && position.x >= 0f && position.x <= size && position.z >= 0f && position.z <= size;
        bool inCorridor = player != null && data.corridors != null && data.corridors.Any(c => c != null && position.x >= c.x && position.x <= c.x + c.w && position.z >= c.y && position.z <= c.y + c.h);
        string location = player == null ? "Sin posición" : !inside ? "Fuera del plano" : currentRoom != null ? "Habitación R" + currentRoom.id : inCorridor ? "Corredor" : "Entre espacios";
        GUI.Label(new Rect(x + 18f, y + 40f, width - 36f, 24f), location, subtitle);
        GUI.Label(new Rect(x + 18f, y + 65f, width - 36f, 18f), player != null ? $"X {position.x:F1} m   Z {position.z:F1} m    |    {size:F0} x {size:F0} m" : "Esperando al jugador", small);

        Rect map = new Rect(x + 18f, y + 92f, side, side);
        var config=activity!=null?activity.NavigationConfiguration(data.meta!=null?data.meta.map_id:null,hash):null;
        Fill(map, Surface);
        for (float coordinate = 5f; coordinate < size; coordinate += 5f)
        {
            Vector2 p = Project(coordinate, 0f, size, map);
            Fill(new Rect(p.x, map.y, 1f, side), new Color(1f, 1f, 1f, .035f));
            p = Project(0f, coordinate, size, map);
            Fill(new Rect(map.x, p.y, side, 1f), new Color(1f, 1f, 1f, .035f));
        }
        if (data.corridors != null)
            foreach (var c in data.corridors.Where(c => c != null)) Fill(ProjectRect(c.x, c.y, c.w, c.h, size, map), Corridor);
        foreach (var room in data.rooms.Where(r => r != null).OrderByDescending(r => r.w * r.h))
        {
            Rect r = ProjectRect(room.x, room.y, room.w, room.h, size, map);
            bool active = currentRoom == room;
            Fill(r, active ? ActiveRoom : Room);
            Border(r, active ? Accent : new Color32(113, 137, 160, 255), active ? 2f : 1f);
            if (r.width > 28f && r.height > 22f)
            {
                GUI.Label(new Rect(r.x + 2f, r.center.y - (expanded ? 15f : 9f), r.width - 4f, 20f), "R" + room.id, roomLabel);
                if (expanded && r.width > 62f && r.height > 40f)
                    GUI.Label(new Rect(r.x + 2f, r.center.y + 4f, r.width - 4f, 16f), $"{room.w:F1} x {room.h:F1} m", dimLabel);
            }
        }

        if (data.doors != null)
        foreach (var d in data.doors.Where(d => d != null))
        {
            Vector2 p = Project(d.x, d.y, size, map);
            CQBDoorInteractable live = null;
            bool known = !string.IsNullOrEmpty(d.id) && doors.TryGetValue(d.id, out live);
            if (!known) live = null;
            Color color = live == null ? Muted : live.IsObstructed ? new Color32(244,120,105,255) : live.IsAnimating ? Accent : live.IsOpen ? OpenDoor : ClosedDoor;
            float length = Mathf.Max(7f, (d.width > 0f ? d.width : .813f) / size * side);
            Rect mark = d.axis == "x" ? new Rect(p.x - length * .5f, p.y - 2f, length, 4f) : new Rect(p.x - 2f, p.y - length * .5f, 4f, length);
            Fill(new Rect(mark.x - 1f, mark.y - 1f, mark.width + 2f, mark.height + 2f), Surface);
            Fill(mark, color);
            if (live != null && live == focus) Border(new Rect(mark.x - 3f, mark.y - 3f, mark.width + 6f, mark.height + 6f), Color.white);
        }

        if(config!=null)
        {
            foreach(string point in new[]{"P1","P2"})
            {
                var condition=config.conditions.FirstOrDefault(c=>c.point==point);
                if(condition!=null)DrawWaypoint(condition.playerPosition,ObservationPointLabel(point),Accent,size,map);
            }
            var target=data.doors!=null?data.doors.FirstOrDefault(d=>d.id==config.doorId):null;
            if(target!=null)DrawWaypoint(new Vector3(target.x,0,target.y),"D",ClosedDoor,size,map);
        }
        var occupants=OccupantsForNavigation(data,hash,evaluationLocked,config,config!=null||showOccupants);
        LastDrawnOccupants=occupants.Length;
        foreach(var actor in occupants)
        {
            var world=actor.transform.position;
            if(world.x<0||world.x>size||world.z<0||world.z>size)continue;
            Vector2 p=Project(world.x,world.z,size,map);
            Card(new Rect(p.x-8f,p.y-8f,16f,16f),Surface);
            Card(new Rect(p.x-5f,p.y-5f,10f,10f),Occupant);
            var label=new GUIStyle(roomLabel);label.normal.textColor=Occupant;
            string occupantLabel="Ocupante "+actor.occupantId;
            float labelWidth=Mathf.Min(map.width,label.CalcSize(new GUIContent(occupantLabel)).x+8f);
            var occupantRect=new Rect(Mathf.Clamp(p.x+8f,map.x,map.xMax-labelWidth),Mathf.Clamp(p.y-22f,map.y,map.yMax-19f),labelWidth,19f);
            Fill(occupantRect,Surface);GUI.Label(occupantRect,occupantLabel,label);
        }
        if (showPlayer && inside)
        {
            Vector2 p = Project(position.x, position.z, size, map);
            Vector3 forward = camera != null ? camera.transform.forward : player.forward;
            Vector2 direction = new Vector2(forward.x, -forward.z);
            if (direction.sqrMagnitude < .0001f) direction = new Vector2(player.forward.x, -player.forward.z);
            if (direction.sqrMagnitude < .0001f) direction = Vector2.up;
            direction.Normalize();
            Vector2 normal = new Vector2(-direction.y, direction.x);
            Card(new Rect(p.x - 10f, p.y - 10f, 20f, 20f), new Color(Accent.r, Accent.g, Accent.b, .2f));
            Vector2 tip = p + direction * 13f;
            Vector2 a = p - direction * 7f + normal * 6f;
            Vector2 b = p - direction * 7f - normal * 6f;
            Line(a, tip, Surface, 7f); Line(b, tip, Surface, 7f); Line(a, b, Surface, 7f);
            Line(a, tip, Accent, 3f); Line(b, tip, Accent, 3f); Line(a, b, Accent, 3f);
        }
        Border(map, new Color32(91, 112, 134, 255));
        float footerY = map.yMax + 12f;
        Fill(new Rect(x + 18f, footerY + 3f, 8f, 8f), Accent);
        GUI.Label(new Rect(x + 30f, footerY, 44f, 18f), "Tú", small);
        Fill(new Rect(x + 72f, footerY + 3f, 8f, 8f), ClosedDoor);
        GUI.Label(new Rect(x + 84f, footerY, 70f, 18f), "Cerrada", small);
        Fill(new Rect(x + 158f, footerY + 3f, 8f, 8f), OpenDoor);
        GUI.Label(new Rect(x + 170f, footerY, 70f, 18f), "Abierta", small);
        if(config!=null)
            GUI.Label(new Rect(x+18f,footerY+21f,width-36f,18f),GuidedLegend,small);
        else
        {
            Fill(new Rect(x+18f,footerY+25f,8f,8f),Occupant);
            GUI.Label(new Rect(x+30f,footerY+21f,width-145f,18f),evaluationLocked?"Ocupantes ocultos":"A/B ocupantes",small);
            bool oldEnabled=GUI.enabled;GUI.enabled=!evaluationLocked;
            if(GUI.Button(new Rect(panel.xMax-94f,footerY+19f,76f,22f),evaluationLocked?"A/B ocultos":showOccupants?"Ocultar A/B":"Mostrar A/B",chip))showOccupants=!showOccupants;
            GUI.enabled=oldEnabled;
        }
        string footer = focus != null && focus.IsObstructed ? "Puerta obstruida: despeja su recorrido" : expanded ? "+Z arriba / +X derecha  |  M reducir" : "+Z arriba / +X derecha  |  M ampliar";
        GUI.Label(new Rect(x + 18f, footerY + 45f, width - 36f, 18f), footer, small);
        GUI.color = savedColor;
        return hide;
    }
    void DrawWaypoint(Vector3 world,string text,Color color,float size,Rect map)
    {
        if(world.x<0||world.x>size||world.z<0||world.z>size)return;
        var p=Project(world.x,world.z,size,map);
        Border(new Rect(p.x-5,p.y-5,10,10),color,2);
        float labelWidth=Mathf.Min(map.width,roomLabel.CalcSize(new GUIContent(text)).x+8f);
        float labelY=text.StartsWith("Tú:",StringComparison.Ordinal)?p.y+9:p.y-23;
        var labelRect=new Rect(Mathf.Clamp(p.x+7,map.x,map.xMax-labelWidth),Mathf.Clamp(labelY,map.y,map.yMax-21),labelWidth,21);
        Fill(labelRect,Surface);var style=new GUIStyle(roomLabel);style.normal.textColor=color;
        GUI.Label(labelRect,text,style);
    }
}
