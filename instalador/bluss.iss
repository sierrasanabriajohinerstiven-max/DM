; Instalador de Bluss para Windows (Inno Setup 6).
;
; No se compila a mano: lo llama scripts/empaquetar.py despues de que
; PyInstaller haya dejado la aplicacion en dist\Bluss.

#define NombreApp        "Bluss"
#define VersionApp       "1.0.0"
#define Publicador       "Distribuciones Bluss"
#define EjecutableApp    "Bluss.exe"

[Setup]
AppId={{8B6F2E14-7C3A-4D59-9E21-5A0C7F3B1D88}
AppName={#NombreApp}
AppVersion={#VersionApp}
AppPublisher={#Publicador}
DefaultDirName={autopf}\{#NombreApp}
DefaultGroupName={#NombreApp}
DisableProgramGroupPage=yes
; El desinstalador aparece en "Aplicaciones instaladas" de Windows.
UninstallDisplayIcon={app}\{#EjecutableApp}
UninstallDisplayName={#NombreApp}
OutputDir=..\dist
OutputBaseFilename=BlussInstalador-{#VersionApp}
SetupIconFile=..\assets\icono.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; La aplicacion es de 64 bits porque PySide6 lo es.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Pide elevacion solo si hace falta: instalando "para mi" no la necesita.
PrivilegesRequiredOverridesAllowed=dialog

; Pagina que se muestra nada mas abrir el asistente. Llega despues del aviso de
; SmartScreen, asi que no sirve para evitarlo, pero si para que quien acaba de
; verlo entienda que era esperado y no se quede con la duda.
InfoBeforeFile=aviso-editor.txt

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "iconoescritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
; Todo lo que dejo PyInstaller en dist\Bluss.
Source: "..\dist\Bluss\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#NombreApp}"; Filename: "{app}\{#EjecutableApp}"; IconFilename: "{app}\{#EjecutableApp}"
Name: "{group}\Desinstalar {#NombreApp}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#NombreApp}"; Filename: "{app}\{#EjecutableApp}"; IconFilename: "{app}\{#EjecutableApp}"; Tasks: iconoescritorio

[Run]
Filename: "{app}\{#EjecutableApp}"; Description: "Abrir {#NombreApp} ahora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Deja la carpeta limpia, pero NO toca los datos del usuario: la base de datos
; vive en AppData y las copias de seguridad en Documentos, y borrarlas al
; desinstalar seria destruir el trabajo de quien solo queria reinstalar.
Type: filesandordirs; Name: "{app}\_internal"
