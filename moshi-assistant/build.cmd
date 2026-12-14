@echo off
cd /d "%~dp0"
if not defined VSCMD_VER call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
cl /nologo /utf-8 /EHsc /O2 /MT /LD /I..\eink-app\src /I..\eink-app\include preview.cpp /Fe:preview.dll
