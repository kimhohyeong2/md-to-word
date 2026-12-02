[Setup]
AppName=MD to Word 변환기
AppVersion=1.0
DefaultDirName={autopf}\MD to Word
DefaultGroupName=MD to Word
OutputBaseFilename=MD-to-Word-Setup
PrivilegesRequired=lowest
Compression=lzma
SolidCompression=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Files]
Source: "dist\MD-to-Word.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\MD to Word 변환기"; Filename: "{app}\MD-to-Word.exe"
Name: "{group}\제거"; Filename: "{uninstallexe}"

[Registry]
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.md\shell\MDtoWord"; ValueType: string; ValueName: ""; ValueData: "Word로 변환"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.md\shell\MDtoWord\command"; ValueType: string; ValueName: ""; ValueData: """{app}\MD-to-Word.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\Directory\shell\MDtoWord"; ValueType: string; ValueName: ""; ValueData: "폴더 안 .md를 Word로 변환"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Directory\shell\MDtoWord\command"; ValueType: string; ValueName: ""; ValueData: """{app}\MD-to-Word.exe"" ""%1"""

[Run]
Filename: "{app}\MD-to-Word.exe"; Description: "프로그램 실행"; Flags: nowait postinstall skipifsilent
