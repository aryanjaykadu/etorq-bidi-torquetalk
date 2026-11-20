@echo off
rem Build and run the Virtual Equa Lab with MSVC.   Usage: build.bat [calibrate]
set "PATH=C:\Program Files (x86)\Microsoft Visual Studio\Installer;%PATH%"
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
if "%1"=="calibrate" (
  if exist pingtable_virtual.h del pingtable_virtual.h
  cl /nologo /O2 /EHsc /std:c++17 virtual_lab.cpp >nul || exit /b 1
  "%~dp0virtual_lab.exe" calibrate > calib_log.txt || exit /b 1
)
cl /nologo /O2 /EHsc /std:c++17 virtual_lab.cpp >nul || exit /b 1
"%~dp0virtual_lab.exe" scenario
