using System;
using UnityEngine;
using System.Collections.Generic;

// A deterministic occupant used for scene inspection. Not a trained policy.
public sealed class CQBSoldierOccupant : MonoBehaviour
{
    public string occupantId;
    public int roomId;
    public string mapId;
    public string inputSha256;
    public enum OccupantState { Present, ObservationConfirmed }
    public OccupantState State {get; private set;}
    public Vector3 ReferencePoint => transform.position + Vector3.up * 1.55f;
    readonly List<Mesh> ownedMeshes=new List<Mesh>();
    public void OwnMesh(Mesh mesh) { ownedMeshes.Add(mesh); }
    void OnDestroy() { foreach(var mesh in ownedMeshes)if(mesh!=null)Destroy(mesh); }

    public void Initialize(string id, int room, string map, string hash)
    {
        occupantId=id;roomId=room;mapId=map;inputSha256=hash;
        State=OccupantState.Present;
    }
    // A future session controller may call this method; there is no VR binding yet.
    public void ConfirmObservation() { State=OccupantState.ObservationConfirmed; }
}
