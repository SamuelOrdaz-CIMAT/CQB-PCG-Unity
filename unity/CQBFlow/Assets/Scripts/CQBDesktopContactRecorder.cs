using System;
using System.Collections.Generic;
using UnityEngine;

public class CQBDesktopContactRecorder : MonoBehaviour
{
    [Serializable] public class Contact
    {
        public string colliderPath;
        public Vector3 point, normal, moveDirection;
        public float moveLength;
    }
    public readonly List<Contact> contacts = new List<Contact>();
    public bool capture;

    void OnControllerColliderHit(ControllerColliderHit hit)
    {
        if (!capture) return;
        string path = hit.collider.name;
        for (Transform p = hit.collider.transform.parent; p != null; p = p.parent) path = p.name + "/" + path;
        contacts.Add(new Contact { colliderPath = path, point = hit.point, normal = hit.normal, moveDirection = hit.moveDirection, moveLength = hit.moveLength });
    }
}
