@echo off
chcp 65001 >nul
title GTA VI 网易云车载电台 · 网页扫码登录控制台
cd /d "%~dp0mods\NetEaseRadio"
NetEaseRadioWeb.exe
if errorlevel 1 (
  echo.
  echo [启动失败] 如果游戏正在运行，控制台端口 16380 已被游戏内插件占用。
  echo 请直接在浏览器打开  http://127.0.0.1:16380/  ，或游戏内按 F5 选第一项打开控制台。
  echo 若游戏没开却仍失败，请把本窗口内容截图发来。
  pause
)