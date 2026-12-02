@echo off
setlocal
if not defined ENV_ROOT set "ENV_ROOT=%~dp0.."
"%ENV_ROOT%\openocd\bin\openocd.exe" -s "%ENV_ROOT%\openocd\share\openocd\scripts" %*
endlocal
