import config as cfg

def compute_bounds(rects):
    """rects: lista de dicts con x,y,w,h"""
    if not rects:
        return {"min_x": 0, "min_y": 0, "max_x": 0, "max_y": 0}
    min_x = min(r["x"] for r in rects)
    min_y = min(r["y"] for r in rects)
    max_x = max(r["x"] + r["w"] for r in rects)
    max_y = max(r["y"] + r["h"] for r in rects)
    return {"min_x": min_x, "min_y": min_y, "max_x": max_x, "max_y": max_y}


def door_endpoints(d, door_width):
    """Devuelve endpoints del segmento de apertura (p0,p1) en 2D."""
    axis = d.get("axis")
    x, y = d.get("x"), d.get("y")
    if axis == "x":
        return [x - door_width / 2, y], [x + door_width / 2, y]
    else:
        return [x, y - door_width / 2], [x, y + door_width / 2]


def make_door_id(d, door_width, precision=3):
    """ID estable por geometría. No depende del orden en la lista."""
    p0, p1 = door_endpoints(d, door_width)
    fmt = lambda v: f"{v:.{precision}f}"
    axis = d.get("axis", "?")
    return f"D_{axis}_{fmt(p0[0])}_{fmt(p0[1])}_{fmt(p1[0])}_{fmt(p1[1])}"


def enrich_and_dedupe_doors(doors, rooms, corridors, door_width, door_height_default=2.1):
    """
    - Asegura campos: id, p0, p1, width, height
    - Descubrimiento Espacial: Encuentra qué habitaciones/pasillos toca cada puerta.
    - Dedupe por id geométrico (fuerte)
    Retorna: (doors_unique, removed_count)
    """
    if not doors:
        return [], 0

    out = []
    seen = {} # id -> index in out
    removed = 0
    eps = 0.05 # Tolerancia para contacto geométrico

    for d in doors:
        d2 = dict(d)
        d2["type"] = d2.get("type", "normal")
        d2["forced"] = bool(d2.get("forced", False))
        d2.setdefault("width", door_width)
        d2.setdefault("height", getattr(cfg, "DOOR_HEIGHT", door_height_default))

        if "p0" not in d2 or "p1" not in d2:
            p0, p1 = door_endpoints(d2, door_width)
            d2["p0"], d2["p1"] = p0, p1

        d_id = d2.get("id") or make_door_id(d2, door_width)
        d2["id"] = d_id
        
        # --- DESCUBRIMIENTO ESPACIAL ---
        # Buscamos quién toca esta puerta (Punto central dx, dy)
        dx, dy = d2["x"], d2["y"]
        rids = set()
        
        # Habitaciones
        for r in rooms:
            if (r["x"] - eps <= dx <= r["x"] + r["w"] + eps) and \
               (r["y"] - eps <= dy <= r["y"] + r["h"] + eps):
                rids.add(int(r["id"]))
        
        # Pasillos
        for i, c in enumerate(corridors):
            if (c["x"] - eps <= dx <= c["x"] + c["w"] + eps) and \
               (c["y"] - eps <= dy <= c["y"] + c["h"] + eps):
                rids.add(f"C:{i}")
        
        d2["room_ids"] = list(rids)

        if d_id in seen:
            idx = seen[d_id]
            # Merge room_ids if any unique found
            for rid in d2["room_ids"]:
                if rid not in out[idx]["room_ids"]:
                    out[idx]["room_ids"].append(rid)
            removed += 1
            continue
            
        seen[d_id] = len(out)
        out.append(d2)

    return out, removed


def count_by_type(doors):
    out = {}
    for d in doors:
        t = d.get("type", "unknown")
        out[t] = out.get(t, 0) + 1
    return out
