@echo off
chcp 65001 >nul
title 切换到本地音乐模式
cd /d "%~dp0mods"
if not exist "_disabled" mkdir "_disabled"
if exist "NetEaseRadio.asi" move /Y "NetEaseRadio.asi" "_disabled\NetEaseRadio.asi.disabled"
if not exist "LocalRadio.asi" copy /Y "LocalRadio\LocalRadio.asi" "LocalRadio.asi"
echo.
echo 已切换到【本地音乐】模式。
echo 请在游戏里按 Insert 热重载插件，或完全退出游戏再进一次。
echo 然后按 F6（手柄 RB+十字键上）打开本地电台。
echo.
pause