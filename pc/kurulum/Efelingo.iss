; SPDX-License-Identifier: AGPL-3.0-only
; Efelingo for Windows: the setup wizard. Kurulum-Yap.ps1 packs the program first, then runs this with
;   ISCC /DVersion=2.6 /DBuild=<folder with Efelingo\Efelingo.exe> /DOut=<output folder> Efelingo.iss
; The program goes into the user's own folder, so no administrator rights are asked and the logs stay writable.

#ifndef Version
  #define Version "0.0"
#endif
#ifndef Build
  #define Build "..\..\..\Efelingo-Kurulum\build\dist"
#endif
#ifndef Out
  #define Out "."
#endif

[Setup]
AppId={{6B0E3D8A-2F4C-4E57-9B1E-5C7A3E2D9F10}
AppName=Efelingo
AppVersion={#Version}
AppVerName=Efelingo {#Version}
AppPublisher=tayyipefe
AppPublisherURL=https://github.com/tayyipefe/efelingo
DefaultDirName={localappdata}\Programs\Efelingo
DefaultGroupName=Efelingo
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#Out}
OutputBaseFilename=Efelingo-PC-Kurulum-{#Version}
SetupIconFile={#Build}\..\efelingo.ico
UninstallDisplayIcon={app}\Efelingo.exe
LicenseFile=..\..\tv\LICENSE
Compression=lzma2/max
SolidCompression=yes
DiskSpanning=no
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne Efelingo simgesi koy"; GroupDescription: "Simgeler:"

[Files]
Source: "{#Build}\Efelingo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; give_apk.py hands this file to a phone on the same Wi-Fi
Source: "..\..\tv\Efelingo-Telefon.apk"; DestDir: "{app}\tv"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\Efelingo"; Filename: "{app}\Efelingo.exe"
Name: "{group}\Efelingo'yu kaldır"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Efelingo"; Filename: "{app}\Efelingo.exe"; Tasks: masaustu

[Run]
Filename: "{app}\Efelingo.exe"; Description: "Efelingo'yu şimdi aç"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal\logs"
