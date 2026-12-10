using UnityEngine;

// Presentation only: hiding panels never stops, resets or approves an activity.
[DefaultExecutionOrder(-200)]
public sealed class CQBDesktopInterface : MonoBehaviour
{
    public enum Panel { None, Help, Plans, Activity, Map, Diagnostics }
    public bool Hidden {get;private set;}
    public Panel OpenPanel {get;private set;}
    public bool DrawPlans => !Hidden&&OpenPanel==Panel.Plans;
    public bool DrawActivity => !Hidden&&OpenPanel==Panel.Activity;
    public bool DrawMap => !Hidden&&OpenPanel==Panel.Map;
    public bool DrawDiagnostics => !Hidden&&OpenPanel==Panel.Diagnostics;
    public bool BlocksNavigation => !Hidden&&OpenPanel==Panel.Help;
    public bool DrawScenePrompts => !Hidden&&(OpenPanel==Panel.None||OpenPanel==Panel.Map);
    CQBLevelGenerator generator;
    CQBDesktopActivity activity;
    Vector2 scroll;
    [System.NonSerialized] GUIStyle body,heading,small,button;
    int helpTab;
    bool confirmQuit;
    public bool QuitPromptOpen=>confirmQuit;
    public static void QuitApplication()
    {
#if UNITY_EDITOR
        UnityEditor.EditorApplication.isPlaying=false;
#else
        Application.Quit();
#endif
    }
    public static float InterfaceScale => Mathf.Clamp(Mathf.Min(Screen.width/1280f,Screen.height/600f),.8f,2f);
    public void Initialize(CQBLevelGenerator value)
    {
        generator=value;activity=value.GetComponent<CQBDesktopActivity>();
        Hidden=false;OpenPanel=Panel.None;
        generator.showTrainingHud=false;generator.showRuntimeButtons=false;
        generator.showRuntimeOverlay=false;generator.showReferenceMinimap=false;
    }
    public void ToggleHidden()
    {
        Hidden=!Hidden;
        if(!Hidden)Cursor.lockState=CursorLockMode.None;
        generator.LayoutBrowser?.CloseCatalog();
    }
    public void Toggle(Panel panel)
    {
        bool close=!Hidden&&OpenPanel==panel;
        Hidden=false;OpenPanel=close?Panel.None:panel;scroll=Vector2.zero;
        generator.showReferenceMinimap=OpenPanel==Panel.Map;
        generator.showRuntimeOverlay=OpenPanel==Panel.Diagnostics;
        generator.LayoutBrowser?.CloseCatalog();
        if(OpenPanel==Panel.Plans)generator.LayoutBrowser?.OpenControls();
        Cursor.lockState=CursorLockMode.None;
    }
    public void ClosePanels()
    {
        OpenPanel=Panel.None;generator.showReferenceMinimap=false;
        generator.showRuntimeOverlay=false;generator.LayoutBrowser?.CloseCatalog();
    }
    void Update()
    {
        if(generator==null)return;
        bool ctrl=Input.GetKey(KeyCode.LeftControl)||Input.GetKey(KeyCode.RightControl);
        if(ctrl&&Input.GetKeyDown(KeyCode.Q)){confirmQuit=!confirmQuit;if(confirmQuit)Cursor.lockState=CursorLockMode.None;}
        if(confirmQuit)
        {
            if(Input.GetKeyDown(KeyCode.Return)||Input.GetKeyDown(KeyCode.KeypadEnter))QuitApplication();
            if(Input.GetKeyDown(KeyCode.Escape))confirmQuit=false;
            return;
        }
        if(Input.GetKeyDown(KeyCode.F2))ToggleHidden();
        if(Input.GetKeyDown(KeyCode.F1))Toggle(Panel.Help);
        if(Input.GetKeyDown(KeyCode.F4))Toggle(Panel.Map);
        if(Input.GetKeyDown(KeyCode.F5))Toggle(Panel.Plans);
        if(Input.GetKeyDown(KeyCode.F9))Toggle(Panel.Activity);
        if(Input.GetKeyDown(KeyCode.F3))Toggle(Panel.Diagnostics);
    }
    void EnsureStyles()
    {
        if(body!=null&&body.fontSize==15&&body.normal.textColor.r>.8f&&heading!=null&&small!=null&&button!=null)return;
        body=new GUIStyle(GUI.skin.label){fontSize=15,wordWrap=true,richText=false};body.normal.textColor=new Color(.90f,.95f,1f);
        heading=new GUIStyle(body){fontSize=19,fontStyle=FontStyle.Bold};
        small=new GUIStyle(body){fontSize=12};button=new GUIStyle(GUI.skin.button){fontSize=13};
    }
    void Card(Rect rect)
    {var c=GUI.color;GUI.color=new Color(.045f,.075f,.115f,.98f);GUI.DrawTexture(rect,Texture2D.whiteTexture);GUI.color=c;}
    void OnGUI()
    {
        if(generator==null||(Hidden&&!confirmQuit))return;
        EnsureStyles();var matrix=GUI.matrix;int depth=GUI.depth;GUI.depth=-50;
        float scale=InterfaceScale;
        GUI.matrix=matrix*Matrix4x4.Scale(new Vector3(scale,scale,1));
        float sw=Screen.width/scale,sh=Screen.height/scale;
        try
        {
            float barWidth=Mathf.Min(751,sw-24),x=12,y=sh-43;
            if(confirmQuit){DrawQuit(sw,sh);return;}
            Card(new Rect(x,y,barWidth,33));
            string[] texts={"F1 Instrucciones","F4 Mapa","F5 Planos","F9 Actividad","F2 Ocultar todo","Salir · Ctrl+Q"};
            float[] widths={139,95,102,116,140,118};float left=x+5;
            for(int i=0;i<texts.Length;i++)
            {
                if(left+widths[i]>x+barWidth-4)break;
                if(GUI.Button(new Rect(left,y+4,widths[i],25),texts[i],button))
                {if(i==5){confirmQuit=true;Cursor.lockState=CursorLockMode.None;}else if(i==4)ToggleHidden();else Toggle(new[]{Panel.Help,Panel.Map,Panel.Plans,Panel.Activity}[i]);}
                left+=widths[i]+5;
            }
            if((OpenPanel==Panel.None||OpenPanel==Panel.Map)&&activity!=null&&activity.ActiveCondition!=null)
            {
                var step=activity.ActiveCondition;var guide=activity.GetStepGuide();
                float width=Mathf.Min(740,sw-24);
                Card(new Rect(12,sh-117,width,67));
                GUI.Label(new Rect(22,sh-113,width-20,23),"Paso "+(activity.Step+1)+" / "+activity.Config.conditions.Length+" · "+step.point+" · Ocupante "+step.occupant+" · Puerta D "+(step.doorOpen?"abierta":"cerrada"),body);
                GUI.Label(new Rect(22,sh-88,width-20,36),guide.instruction,small);
            }
            if(OpenPanel==Panel.Help)DrawHelp(sw,sh);
            if(OpenPanel==Panel.Diagnostics&&GUI.Button(new Rect(sw-97,12,83,27),"Cerrar · F3",button))ClosePanels();
        }
        finally{GUI.matrix=matrix;GUI.depth=depth;}
    }
    void DrawQuit(float sw,float sh)
    {
        float w=Mathf.Min(420,sw-32),h=150,x=(sw-w)/2,y=(sh-h)/2;
        Card(new Rect(x,y,w,h));
        GUI.Label(new Rect(x+20,y+16,w-40,28),"¿Salir del programa?",heading);
        GUI.Label(new Rect(x+20,y+50,w-40,40),"Enter confirma · Escape cancela",body);
        if(GUI.Button(new Rect(x+20,y+h-48,(w-50)/2,32),"Salir",button))QuitApplication();
        if(GUI.Button(new Rect(x+30+(w-50)/2,y+h-48,(w-50)/2,32),"Cancelar",button))confirmQuit=false;
    }
    void DrawHelp(float sw,float sh)
    {
        float w=Mathf.Min(810,sw-32),h=Mathf.Min(620,sh-68),x=(sw-w)/2,y=12;
        Card(new Rect(x,y,w,h));GUI.Label(new Rect(x+20,y+12,w-130,29),"Instrucciones de la actividad",heading);
        if(GUI.Button(new Rect(x+w-97,y+12,77,27),"Cerrar · F1",button))ClosePanels();
        helpTab=GUI.Toolbar(new Rect(x+20,y+52,w-40,30),helpTab,new[]{"Actividad","Controles"},button);
        var area=new Rect(x+20,y+96,w-40,h-112);
        GUILayout.BeginArea(area);
        scroll=GUILayout.BeginScrollView(scroll,false,true);
        if(helpTab==0)
        {
            GUILayout.Label("Propósito",heading);
            GUILayout.Label("Registra cuatro observaciones desde dos puntos. Usa siempre la misma puerta D. Los ocupantes A y B permanecen estáticos; tú caminas y orientas la vista. Responde si ves su referencia a la altura del pecho, sin adivinar qué respuesta espera el sistema.",body);
            GUILayout.Space(12);GUILayout.Label("Antes de empezar",heading);
            GUILayout.Label("1. Usa el plano cargado o elige otro en F5.\n2. Abre Actividad (F9) y pulsa Preparar (F6). Se proponen P1, P2 y la puerta D. Si no hay candidato, el rechazo queda registrado; elige otro plano.\n3. Pulsa Iniciar (F7). Se fija el plano y se te coloca en P1; no se avanza automáticamente entre observaciones.\n4. Cierra el panel con F9 para ver la escena. Consulta el mapa con F4: P1 y P2 son destinos; D es la puerta que debes usar.",body);
            GUILayout.Space(12);GUILayout.Label("Durante la actividad",heading);
            GUILayout.Label("Paso 1 · En P1, con D cerrada, mira hacia A y registra Y / U.\nPaso 2 · Acércate a D, ábrela con E, vuelve a P1 y registra otra observación de A.\nPaso 3 · Deja D abierta, camina hasta P2 y registra una observación de B.\nPaso 4 · Vuelve a D, ciérrala con E, regresa a P2 y registra otra observación de B.",body);
            GUILayout.Space(10);GUILayout.Label("La indicación inferior dice qué falta: ajustar D, llegar al punto u orientar la mira. F9 muestra las comprobaciones. Orienta con botón derecho + ratón; Escape libera el cursor. Cuando estés listo, Y registra que ves la referencia y U que no la ves. Una respuesta aceptada avanza al siguiente paso; una respuesta fuera de las condiciones no avanza. La guía no revela la respuesta esperada.",body);
            GUILayout.Space(10);GUILayout.Label("Si la puerta se atasca, aléjate de su recorrido y vuelve a pulsar E. La distancia al punto es en línea recta, no una ruta que atraviese paredes. El mapa distingue tus destinos P1/P2 de las posiciones actuales A/B; no revela la respuesta de visibilidad.",body);
            GUILayout.Space(12);GUILayout.Label("Cierre y reinicio",heading);
            GUILayout.Label("Tras la cuarta respuesta aparece Secuencia guardada en F9, con la carpeta del registro. No hace falta pulsar otro botón para guardar. F8 (o R) interrumpe y restaura el inicio; conserva el registro anterior. Detener Play también interrumpe una sesión activa. Completar las respuestas no sustituye la revisión de imágenes, recorrido y pertinencia del caso.",body);
        }
        else
        {
            GUILayout.Label("Desplazamiento e interacción",heading);
            GUILayout.Label("WASD   Moverse\nBotón derecho + ratón   Orientar la vista\nEscape   Liberar el cursor\nE   Accionar la puerta enfocada\nY / U   Registrar visible / no visible",body);
            GUILayout.Space(14);GUILayout.Label("Práctica opcional de interacción",heading);
            GUILayout.Label("Fuera de C01 y en Exploración: F10 activa D02. Observa el distintivo y apunta al cuerpo: I declara azul/círculo; O declara naranja/rombo. El azul correctamente identificado permite clic izquierdo; el naranja permanece como control. F11 restaura. Modo libre omite la clasificación. Cierra los paneles para interactuar. No hay percepción del jugador por los ocupantes ni disparo automático. El sonido y el movimiento visual del arma son presentación. La postura se fija al preparar C01; sus registros se guardan aparte.",body);
            GUILayout.Space(14);GUILayout.Label("Ventanas",heading);
            GUILayout.Label("F1   Instrucciones\nF2   Ocultar o restaurar toda la interfaz\nF4   Abrir o cerrar el mapa\nM   Ampliar el mapa abierto\nF5   Planos guardados y generación\nF9   Controles y estado de actividad\nF3   Diagnóstico\nCtrl+Q   Salir del programa (Enter confirma)",body);
            GUILayout.Space(14);GUILayout.Label("Actividad",heading);
            GUILayout.Label("F6   Preparar el candidato\nF7   Iniciar una sesión\nF8 / R   Reiniciar conservando el registro\nDurante la sesión, el JSON permanece fijo. Ocultar ventanas no detiene ni reinicia la actividad.",body);
            GUILayout.Space(10);GUILayout.Label("Al abrir esta ayuda se bloquean el movimiento y la interacción con la puerta para facilitar la lectura. La sesión y su registro continúan.",small);
        }
        GUILayout.EndScrollView();GUILayout.EndArea();
    }
}
