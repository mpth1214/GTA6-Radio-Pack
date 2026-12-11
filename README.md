# GTA VI 电台整合包（分享版）

一个面向 **GTA VI**（Larp / ViceHook）的车载电台整合包，把**本地音乐电台**和**网易云电台**打包在一起，附带一键切换脚本，默认处于「本地音乐模式」。

> **本项目是二次整合包**，上游项目：[VideoStarVox/gtavi-netease-radio](https://github.com/VideoStarVox/gtavi-netease-radio)。
> 网易云电台插件（`NetEaseRadio.asi` / `NetEaseRadioWeb.exe`）及其网页扫码登录、Cookie 持久化方案来自上游项目，版权归原作者所有。本仓库仅做整合、配置与分发，不对上游二进制做任何反向或修改声明。

---

## 包含什么

```
GTA6-电台整合包/
├── mods/
│   ├── ViceHook.dll              # 前置框架
│   ├── ViceMenu.asi / .ini       # ViceHook 菜单
│   ├── LocalRadio.asi            # 本地音乐电台插件（根目录，当前启用）
│   ├── LocalRadio/
│   │   ├── LocalRadioServer.py   # 本地音乐 HTTPS API 服务（Python）
│   │   ├── config.ini
│   │   ├── server.crt / server.key  # 本地回环自签名证书
│   │   └── 音乐路径.txt
│   ├── NetEaseRadio/
│   │   ├── NetEaseRadioWeb.exe   # 网易云网页控制台（扫码登录）
│   │   └── config.ini
│   └── _disabled/
│       └── NetEaseRadio.asi.disabled  # 网易云插件（默认禁用）
├── 切换到本地音乐.cmd
├── 切换到网易云.cmd
├── 网易云电台网页控制台.cmd
├── 本地音乐电台服务.cmd
└── 使用教程.txt                # 完整图文使用说明
```

两个电台插件**不能同时放在 `mods` 根目录**，请用切换脚本切换。

## 快速开始

1. 解压后把 `GTA6-电台整合包` 文件夹里的**全部内容**复制到游戏根目录（与 `series-x.cmd` / `series-s.cmd` 同级），保持目录结构不变。
2. 默认本地音乐模式：把音乐文件放进 `本地音乐` 文件夹 → 运行 `本地音乐电台服务.cmd`（需 Python 3，建议 `pip install pillow` 以显示封面）→ 启动游戏，按 `F6` 打开本地电台菜单。
3. 切网易云：运行 `切换到网易云.cmd` → 重启游戏或按 `Insert` 热重载 → 按 `F5` 打开菜单，首次扫码登录。
4. 详细步骤、快捷键与常见问题见 [`GTA6-电台整合包/使用教程.txt`](GTA6-电台整合包/使用教程.txt)。

## 快捷键

| 功能 | 按键 |
|---|---|
| ViceMenu | `F4` / 手柄 `RB + 十字键右` |
| 本地电台 | `F6` / 手柄 `RB + 十字键上` |
| 网易云电台 | `F5` / 手柄 `RB + 十字键下` |
| ViceHook 热重载 | `Insert` |

## 隐私与安全说明

- 本整合包**不含**任何网易云账号凭据、个人音乐文件、缓存、日志或本机路径。网易云登录信息在你自己电脑上首次扫码后才会生成。
- `mods/LocalRadio/server.key` 是一个**自签名证书私钥**，仅用于本地音乐 API 服务在 `127.0.0.1` 回环地址上提供 HTTPS（`.asi` 插件要求 HTTPS）。它不涉及任何真实账号或对外服务，请勿将其用于本地回环以外的用途。

## 致谢

- 上游网易云电台：[VideoStarVox/gtavi-netease-radio](https://github.com/VideoStarVox/gtavi-netease-radio)
- Spotify 电台思路来源：[Yannam-Builds/spotify-radio-kerosene](https://github.com/Yannam-Builds/spotify-radio-kerosene)
- ViceHook 前置框架作者
