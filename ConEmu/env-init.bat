@echo off

:: Do not repeat run
if not "%ENV_ROOT%" == "" (
	goto end
)

:: not ConEmu
if "%ConEmuBaseDir%" == "" (
	goto env
)

:: 创建右键初始化引导脚本
set CmdConEmuDir=%ConEmuBaseDir%\..\..
if not exist "%CmdConEmuDir%\.conemu\CmdInit.cmd" (
    if not exist "%CmdConEmuDir%\.conemu" (
        mkdir "%CmdConEmuDir%\.conemu"
    )
    (
        echo rem !!! Sample user specific settings that will persist in upgrade !!!
        echo rem !!! Save as "%%ConEmuBaseDir%%\..\..\.conemu\CmdInit.cmd" to activate    !!!
        echo.
        echo rem echo Loading ConEmu user settings...
        echo.
        echo if exist "%%ConEmuBaseDir%%\..\..\htd_env.bat" (
        echo    if exist "%%ConEmuBaseDir%%\..\..\ConEmu\env-init.bat" (
        echo        call "%%ConEmuBaseDir%%\..\..\ConEmu\env-init.bat"
        echo    ^)
        echo ^)
    ) > "%CmdConEmuDir%\.conemu\CmdInit.cmd"
    echo Create user profile additions success: "%CmdConEmuDir%\.conemu\CmdInit.cmd"
)

:env
:: ============= Add ENV Tools Path =============
:: %~dp0 当前bat所在目录（带反斜杠）
set ENV_ROOT=%~dp0..
set ENV_EXEC_PATH=%ENV_ROOT%\toolchain\arm_gcc\mingw\bin
set ENV_CC=gcc

:: Add to %PATH%
call :AddPath "%ENV_ROOT%\git-2.41.0-32-bit\cmd"
call :AddPath "%ENV_ROOT%\bin"
call :AddPath "%ENV_EXEC_PATH%"
call :AddPath "%ENV_ROOT%\qemu\qemu64"

:: chcp 65001(切换控制台编码为 UTF-8)，>nul(屏蔽输出)
chcp 65001 > nul
@REM python %~dp0..\scripts\env.py -v
echo "HTD-Env Tool (ConEmu) Version 1.5.2"

Setlocal ENABLEDELAYEDEXPANSION
:: 启用命令扩展，参加setlocal
set str1=%~dp0
set str=%str1%
set env_root=%~dp0

:next
if not "%str%"=="" (
set /a num+=1
if "!str:~0,1!"==" " (
    echo.
    echo *******************************************************************
    echo Env 工具所在路径如下：
    echo %env_root:~0,-21%
    echo 警告：以上路径不能包含中文或空格，请将 Env 移动到符合要求的路径中。
    echo *******************************************************************
    endlocal
    goto break_str
)
set "str=%str:~1%"
goto next
)
endlocal

set "str=%~dp0"
>"%tmp%\t.t" echo;WSH.Echo(/[\u4E00-\u9FFF]/.test(WSH.Arguments(0)))
for /f %%a in ('cscript -nologo -e:jscript "%tmp%\t.t" "%str%"') do if %%a neq 0 (goto not_support_chinese) else goto break_str


:not_support_chinese
echo.
echo *******************************************************************
echo Env 工具所在路径如下：
echo %env_root:~0,-29%
echo 警告：以上路径不能包含中文或空格，请将 Env 移动到符合要求的路径中。
echo *******************************************************************


:break_str
set str=
chcp 437 > nul


@rem 创建python虚拟环境
set ENV_PATH=%~dp0..\scripts
set VENV=%ENV_ROOT%\.venv
set PYTHON=%ENV_ROOT%\python-3.11.9-amd64\python.exe
echo.
if not exist %VENV% (
    echo Create Python venv
    %PYTHON% -m pip uninstall pip -y
    %PYTHON% -m ensurepip
    %PYTHON% -m venv %VENV%
    echo Activate Python VENV in %VENV%
    call %VENV%\Scripts\activate.bat
    echo Install Python-env from %ENV_PATH%
    pip install %ENV_PATH%
) else (
    echo Activate Python VENV in %VENV%
    call %VENV%\Scripts\activate.bat
)

goto end
:: ======================================================
:: 不重复添加路径到 %PATH% 中
:AddPath
setlocal enabledelayedexpansion
set "new_path=%~1"

:: 将相对路径转换为绝对路径
for %%A in ("%new_path%") do set "new_path=%%~fA"

:: 检查 %PATH% 是否已经包含了要添加的路径
echo %PATH% | findstr /i /c:"%new_path%;" >nul
if errorlevel 1 (
    set "PATH=%new_path%;%PATH%"
) else (
    :: 如果已经包含则将路径移动到 %PATH% 的最前面
    set "PATH=!new_path!;!PATH:%new_path%;=!"
)

endlocal & set "PATH=%PATH%"
goto:eof

:end
echo ENV_ROOT=%ENV_ROOT%
echo ConEmuBaseDir=%ConEmuBaseDir%
echo ENV_EXEC_PATH=%ENV_EXEC_PATH%
echo ENV_CC=%ENV_CC%
echo PATH=%PATH%
if "%ConEmuBaseDir%" == "" (
    %ENV_ROOT%\ConEmu\ConEmu\clink\clink.bat inject
)
