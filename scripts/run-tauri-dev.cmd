@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
set PATH=%USERPROFILE%\.cargo\bin;%PATH%
cd /d D:\AI\Opendesign
npm run tauri dev
