@echo off
chcp 65001 >nul
title GTA VI 本地音乐电台 API 服务
cd /d "%~dp0mods\LocalRadio"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 LocalRadioServer.py
) else (
  python LocalRadioServer.py
)
pause
