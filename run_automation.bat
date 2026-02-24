@echo off
title Wider Runner

echo ========================================
echo   Wider Runner
echo ========================================
echo.

cd /d "%~dp0"

if not "%~1"=="" goto RUN_DIRECT

setlocal enabledelayedexpansion
set /a count=0
for %%f in (user_scripts\*.py) do (
    set /a count+=1
    echo   !count!. [user_scripts] %%~nxf
    set "script_!count!=%%f"
)
for %%f in (sample_script\*.py) do (
    set /a count+=1
    echo   !count!. [sample_script] %%~nxf
    set "script_!count!=%%f"
)
echo.
if !count! equ 0 (
    echo No scripts found in user_scripts folder.
    pause
    exit /b 1
)
set /p choice="Select number: "
set "selected=!script_%choice%!"
if "!selected!"=="" (
    echo Invalid number.
    pause
    exit /b 1
)
echo.
echo Running: !selected!
echo ----------------------------------------
python "!selected!"
goto DONE

:RUN_DIRECT
echo Running: %~1
echo ----------------------------------------
python "%~1"

:DONE
echo.
echo ----------------------------------------
echo Done.
pause
