@echo off
chcp 65001 >nul
title 切换到网易云模式
cd /d "%~dp0mods"
if not exist "_disabled" mkdir "_disabled"
if exist "LocalRadio.asi" move /Y "LocalRadio.asi" "_disabled\LocalRadio.asi.disabled"
if exist "_disabled\NetEaseRadio.asi.disabled" move /Y "_disabled\NetEaseRadio.asi.disabled" "NetEaseRadio.asi"
echo.
echo 已切换到【网易云】模式。
echo 请在游戏里按 Insert 热重载插件，或完全退出游戏再进一次。
echo 然后按 F5（手柄 RB+十字键下）打开网易云电台。
echo.
pause