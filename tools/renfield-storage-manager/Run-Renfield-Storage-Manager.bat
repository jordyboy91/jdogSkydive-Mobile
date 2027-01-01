@echo off
title Renfield SkyDive Storage Manager
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Renfield-SkyDive-Storage-Manager.ps1"
if errorlevel 1 (
  echo.
  echo The utility exited with an error. Review the message above.
  pause
)
