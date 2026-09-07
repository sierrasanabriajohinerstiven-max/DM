; Instalador de DM para Windows (Inno Setup 6).
;
; No se compila a mano: lo llama scripts/empaquetar.py despues de que
; PyInstaller haya dejado la aplicacion en dist\DM.
;
; La app se llamo "Stith" hasta 2026. Si en un equipo estaba instalada como
; Stith, conviene desinstalarla primero: los DATOS no se pierden (viven en
; AppData y Documentos, y DM renombra esas carpetas solo al abrir la primera vez).

#define NombreApp        "DM"
#define VersionApp       "1.1.0"
#define Publicador       "DM"
#define EjecutableApp    "DM.exe"

[Setup]
AppId={{2F9A6C31-8E4B-4D57-B1A0-7C5D9E2F1A88}
AppName={#NombreApp}
AppVersion={#VersionApp}
AppPublisher={#Publicador}
DefaultDirName={autopf}\{#NombreApp}
DefaultGroupName={#NombreApp}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#EjecutableApp}
UninstallDisplayName={#NombreApp}
OutputDir=..\dist
OutputBaseFilename=DMInstalador-{#VersionApp}
SetupIconFile=..\assets\icono.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog

InfoBeforeFile=aviso-editor.txt

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "iconoescritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\DM\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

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
