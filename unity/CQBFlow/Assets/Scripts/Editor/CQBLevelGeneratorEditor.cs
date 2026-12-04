#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

[CustomEditor(typeof(CQBLevelGenerator))]
public class CQBLevelGeneratorEditor : Editor
{
    public override void OnInspectorGUI()
    {
        CQBLevelGenerator script = (CQBLevelGenerator)target;
        serializedObject.Update();

        GUIStyle title = new GUIStyle(EditorStyles.boldLabel)
        {
            fontSize = 14
        };

        GUIStyle buttonStyle = new GUIStyle(GUI.skin.button)
        {
            fontStyle = FontStyle.Bold,
            fixedHeight = 34
        };

        EditorGUILayout.LabelField(script.useOfflineFixture ? "Revision de escena de escritorio" : "Simulacion CQB", title);
        EditorGUILayout.HelpBox(
            script.useOfflineFixture ? "Entrada tecnica identificada. El acabado 3D no acredita por si solo adecuacion CQB." : "Perfil fijo: Shape Grammar, mapa 20m, una enfilada cross pertinente, dificultad novice.",
            MessageType.Info
        );

        EditorGUILayout.Space(6);
        EditorGUILayout.PropertyField(serializedObject.FindProperty("enableLayoutBrowser"), new GUIContent("Selector de planos en Game"));
        if (script.enableLayoutBrowser)
        {
            EditorGUILayout.PropertyField(serializedObject.FindProperty("apiUrl"), new GUIContent("API de generación"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("offlineFixture"), new GUIContent("JSON inicial opcional"));
            EditorGUILayout.HelpBox("En Play: Generar otro, Guardados, Reiniciar plano y Fijar evaluación. Cada entrada se comprueba antes de habilitar el recorrido. Usa INICIAR_API_LOCAL.cmd si no responde el servicio.", MessageType.Info);
            if (Application.isPlaying && script.LayoutBrowser != null)
            {
                EditorGUILayout.LabelField("Estado", script.LayoutBrowser.Status);
                EditorGUILayout.SelectableLabel(script.LayoutBrowser.StorageDirectory, GUILayout.Height(35));
                using (new EditorGUI.DisabledScope(script.LayoutBrowser.Busy || script.LayoutBrowser.EvaluationLocked))
                    if (GUILayout.Button("Generar otro plano", buttonStyle)) script.LayoutBrowser.GenerateNext();
            }
            serializedObject.ApplyModifiedProperties();
            return;
        }
        SerializedProperty offlineMode = serializedObject.FindProperty("useOfflineFixture");
        EditorGUILayout.PropertyField(offlineMode, new GUIContent("Usar JSON guardado (sin API)"));
        if (offlineMode.boolValue)
        {
            EditorGUILayout.PropertyField(serializedObject.FindProperty("offlineFixture"), new GUIContent("JSON de prueba opcional"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("showReferenceMinimap"), new GUIContent("Mostrar plano"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("showPlayerOnMinimap"), new GUIContent("Mostrar posicion y direccion"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("useStyledNavigationMap"), new GUIContent("Mapa de navegacion estilizado"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("finish3DScene"), new GUIContent("Acabado y cerramiento 3D"));
            EditorGUILayout.HelpBox("Prueba tecnica de escritorio. Usa Resources/CQBDesktopFixtureActual.json, sin agentes entrenados ni solicitudes a la API. No es el caso final de la tesis.", MessageType.Info);
            using (new EditorGUI.DisabledScope(!Application.isPlaying))
            {
                if (GUILayout.Button("Recargar JSON de prueba", buttonStyle))
                    script.LoadOfflineFixture();
                if (GUILayout.Button("Comprobar puerta y paso (controlado)", buttonStyle))
                    CQBDesktopDoorCheck.Begin();
                if (GUILayout.Button("Auditar correspondencia y cerramiento 3D", buttonStyle))
                    CQBSceneAudit.Run();
                if (GUILayout.Button("Comprobar todas las puertas (controlado)", buttonStyle))
                    CQBDesktopDoorCheck.BeginAll();
            }
            serializedObject.ApplyModifiedProperties();
            return;
        }

        if (GUILayout.Button("Configurar Perfil Fatal Funnel Novatos", buttonStyle))
        {
            script.ConfigureFatalFunnelNoviceScenario();
            EditorUtility.SetDirty(script);
        }

        EditorGUILayout.Space(8);
        EditorGUILayout.LabelField("Personajes / Prefabs", EditorStyles.boldLabel);
        SerializedProperty usePlayerPrefab = serializedObject.FindProperty("usePlayerPrefab");
        SerializedProperty spawnTrainedAgent = serializedObject.FindProperty("spawnTrainedAgent");

        EditorGUILayout.PropertyField(usePlayerPrefab, new GUIContent("Usar Player Prefab"));
        if (usePlayerPrefab.boolValue)
        {
            SerializedProperty playerPrefab = serializedObject.FindProperty("playerPrefab");
            EditorGUILayout.PropertyField(playerPrefab, new GUIContent("Player Prefab"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("usePlayerPrefabCamera"), new GUIContent("Usar camara del Player"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("playerSpawnOverride"), new GUIContent("Spawn Player Override"));
            if (playerPrefab.objectReferenceValue == null)
                EditorGUILayout.HelpBox("Asigna aqui la copia prefab del player CQB.", MessageType.Warning);
        }

        EditorGUILayout.PropertyField(spawnTrainedAgent, new GUIContent("Usar Agente Entrenado"));
        if (spawnTrainedAgent.boolValue)
        {
            SerializedProperty trainedAgentPrefab = serializedObject.FindProperty("trainedAgentPrefab");
            EditorGUILayout.PropertyField(trainedAgentPrefab, new GUIContent("Agente Prefab"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("agentSpawnOverride"), new GUIContent("Spawn Agente Override"));
            if (trainedAgentPrefab.objectReferenceValue == null)
                EditorGUILayout.HelpBox("Asigna aqui la copia prefab del agente entrenado.", MessageType.Warning);
        }

        EditorGUILayout.Space(8);

        using (new EditorGUI.DisabledScope(!Application.isPlaying))
        {
            if (GUILayout.Button("Probar API", buttonStyle))
                script.TestApiConnection();

            if (GUILayout.Button("Generar Mapa de Entrenamiento", buttonStyle))
                script.GenerateFatalFunnelNoviceMap();

            if (GUILayout.Button("Generar Otro Mapa", buttonStyle))
                script.GenerateAnotherTrainingMap();

            if (GUILayout.Button(script.showReferenceMinimap ? "Ocultar Plano" : "Ver Plano", buttonStyle))
            {
                script.ToggleReferencePlan();
                EditorUtility.SetDirty(script);
            }

            if (GUILayout.Button("Generar Catalogo Experimental", buttonStyle))
                script.RunFatalFunnelNoviceBatch();
        }

        if (!Application.isPlaying)
        {
            EditorGUILayout.Space(6);
            EditorGUILayout.HelpBox("Entra a Play Mode para generar o probar la API.", MessageType.Warning);
        }

        EditorGUILayout.Space(10);
        EditorGUILayout.LabelField("Estado", EditorStyles.boldLabel);
        EditorGUILayout.LabelField("API", script.apiUrl);
        EditorGUILayout.LabelField("Algoritmo", "Shape Grammar");
        EditorGUILayout.LabelField("Escenario", "Fatal Funnel Novatos");
        EditorGUILayout.LabelField("Mapa", "20m x 20m");
        EditorGUILayout.LabelField("Objetivo", "1 enfilada cross pertinente");
        EditorGUILayout.Space(6);
        EditorGUILayout.LabelField("Controles", "WASD + click derecho, E puerta, N nuevo mapa, F4 plano");
        serializedObject.ApplyModifiedProperties();
    }
}
#endif
