@echo off
setlocal
if defined ATLAS_MESH_PYTHON goto ready
where py >nul 2>nul
if errorlevel 1 goto python
py -3.12 -IB "%~dp0bootstrap.py" %*
goto done
:python
python -IB "%~dp0bootstrap.py" %*
goto done
:ready
"%ATLAS_MESH_PYTHON%" -IB "%~dp0bootstrap.py" %*
:done
set "rc=%ERRORLEVEL%"
if %rc% equ 1 if "%~1"=="" pause
exit /b %rc%
