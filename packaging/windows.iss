; Installeur Windows, par utilisateur (aucun droit administrateur). Lancé par release.py.
[Setup]
AppId={{6E0C2F0B-52D4-4B0A-9E5E-7F0D3A1C84B7}
AppName=MediaExtract
AppVersion={#Version}
AppPublisher=Piacentini Labs
AppPublisherURL=https://jessy-piacentini.com/mediaextract
AppCopyright=Copyright (C) 2026 Jessy Piacentini
VersionInfoVersion={#Version}
VersionInfoCompany=Piacentini Labs
VersionInfoProductName=MediaExtract
VersionInfoProductVersion={#Version}
VersionInfoCopyright=Copyright (C) 2026 Jessy Piacentini
InfoBeforeFile=confidentialite.txt
VersionInfoDescription=Installation de MediaExtract
DefaultDirName={localappdata}\Programs\MediaExtract
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#Out}
OutputBaseFilename=MediaExtract-{#Version}-Windows-installeur
SetupIconFile=..\static\img\icon.ico
UninstallDisplayIcon={app}\programme\static\img\icon.ico
Compression=lzma2/normal
SolidCompression=yes
LZMANumBlockThreads=1
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer un raccourci sur le Bureau"
Name: "moteur"; Description: "Mettre à jour automatiquement le moteur de téléchargement (connexion à pypi.org)"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; choix lu une fois par core/settings.py, puis effacé
Source: "confidentialite.txt"; DestDir: "{app}\programme"; DestName: "moteur-manuel.flag"; Flags: ignoreversion; Tasks: not moteur

[InstallDelete]
Type: files; Name: "{app}\programme\moteur-manuel.flag"
Type: filesandordirs; Name: "{app}\programme\core"
Type: filesandordirs; Name: "{app}\programme\static"
Type: filesandordirs; Name: "{app}\programme\site-packages"

[UninstallDelete]
; seulement les fichiers temporaires de Python dans le programme : ni les réglages, ni les téléchargements
Type: filesandordirs; Name: "{app}\programme"

[Icons]
Name: "{autoprograms}\MediaExtract"; Filename: "{app}\MediaExtract.exe"; IconFilename: "{app}\programme\static\img\icon.ico"
Name: "{autodesktop}\MediaExtract"; Filename: "{app}\MediaExtract.exe"; IconFilename: "{app}\programme\static\img\icon.ico"; Tasks: bureau

[Run]
Filename: "{app}\MediaExtract.exe"; Description: "Ouvrir MediaExtract"; Flags: postinstall nowait skipifsilent
