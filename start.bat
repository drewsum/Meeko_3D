@echo off
rem Builds Meeko's container, starts it, and opens the game in your browser. Double-click to run.
setlocal
title Meeko
cd /d "%~dp0"

rem A fresh Docker install may not be on PATH yet, so look in its usual folders too
set "PATH=%PATH%;%ProgramFiles%\Docker\Docker\resources\bin;%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin"
where docker >nul 2>nul
if errorlevel 1 goto nodocker

docker info >nul 2>nul
if not errorlevel 1 goto build
echo Starting Docker Desktop. The first time can take a few minutes.
echo If a Docker window asks you to accept its terms, do that and leave this window open.
set "APP=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
if not exist "%APP%" set "APP=%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
if exist "%APP%" start "" "%APP%"
set /a TRIES=0
:wait
ping -n 4 127.0.0.1 >nul
docker info >nul 2>nul
if not errorlevel 1 goto build
set /a TRIES+=1
if %TRIES% lss 100 goto wait
goto notrunning

:build
echo Building and starting Meeko...
docker compose up -d --build --wait
if errorlevel 1 goto failed
set "ADDR="
for /f "delims=" %%A in ('docker compose port meeko 80') do if not defined ADDR set "ADDR=%%A"
if not defined ADDR goto failed
set "URL=http://localhost:%ADDR:*:=%"
echo.
echo Meeko is ready at %URL%
start "" "%URL%"
ping -n 6 127.0.0.1 >nul
exit /b 0

:nodocker
echo Docker Desktop is not installed. Get it from:
echo   https://www.docker.com/products/docker-desktop/
echo Install it, then double-click start.bat again.
goto stop
:notrunning
echo Docker Desktop did not start. Open it from the Start menu, wait until it says
echo the engine is running, then double-click start.bat again.
goto stop
:failed
echo.
echo Something went wrong. The message above says what. See "If something goes wrong" in README.md.
:stop
echo.
pause
exit /b 1
