@echo off
setlocal
if not defined ENV_ROOT set "ENV_ROOT=%~dp0.."
"%ENV_ROOT%\ConEmu\ConEmu\clink\clink_x64.exe" history %*
exit /b %errorlevel%
