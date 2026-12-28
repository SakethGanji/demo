OutFile "inst.exe"
InstallDir "$PROGRAMFILES\Fixture"
Section
  SetOutPath $INSTDIR
  File /oname=readme.txt "h.c"
  WriteRegStr HKLM "Software\Fixture" "Path" "$INSTDIR"
SectionEnd
