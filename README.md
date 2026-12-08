# 网络对战游戏系统（五子棋 · 连珠规则）

2026 计算机网络课程设计 · 题目 12

基于 Python 标准库实现的 C/S 架构五子棋网络对战程序：一个服务器进程、多个 Tkinter
客户端。默认以连珠（Renju）规则裁判：黑棋三三、四四、长连均为禁手，白棋无禁手。
服务器是唯一的规则裁判与状态权威，客户端只渲染服务器下发的房间快照并上报用户操作。

项目附带一键打包脚本，可生成 Windows 单文件程序 **`五子棋对战.exe`**（构建产物，
不纳入版本库）：双击后自动以本机局域网 IP 开服并进入客户端；其他电脑运行同一个 exe，
在登录页填写主机 IP 即可加入。首次以主机模式运行时会申请一次管理员授权来配置
Windows 防火墙，之后不会再弹出“是否允许公用网络或专用网络访问”的系统对话框。

## 功能

- 注册 / 登录，PBKDF2-HMAC-SHA256 加盐存储密码，token 会话
- 大厅房间列表实时刷新，创建 / 加入 / 观战 / 离开房间
- 双人准备自动开局，15×15 完整连珠规则：
  - 黑棋正好五连获胜；
  - 黑棋三三、四四、长连（六子及以上）禁手，走出即判负；
  - 白棋无禁手，五连或长连都获胜；
  - 五连优先：落子同时成五与形成禁手时仍判黑胜；
  - 服务器把黑棋禁手点随快照下发，客户端用红叉提示；误点禁手点会二次确认。
- 服务器权威实时同步：每次状态变化下发完整快照，客户端整屏重绘
- 断线重连：60 秒宽限期内凭 token 恢复席位与对局
- 房间聊天（滑动窗口限速）、观战者列表
- 落子 / 准备音效（房间内可一键静音，静音设置持久化到客户端配置）
- 简单积分（初始 1000，胜 +1，平/负 +0）、排行榜、最近对局记录
- 局域网联机：主机自动监听 `0.0.0.0` 并在登录页显示本机 IP；客户端可填写任意主机 IP
- 多桌并发一致性测试、冒烟测试、连珠规则测试、GUI 截图脚本

## 目录结构

```
Gobang-main/
├── 五子棋对战.exe        打包后的单文件程序（由 build_exe.py 生成，不提交）
├── 一键启动.bat          一键启动（优先使用 exe，找不到时回退 Python）
├── 启动服务器.bat        只启动服务器（局域网监听 0.0.0.0）
├── 启动客户端.bat        启动一个客户端
├── 打包exe.bat           重新打包 exe
├── run_app.py            图形化启动入口（源码运行 / 打包共用）
├── launcher.py           启动器：自动开服、主机/客户端模式、防火墙配置
├── run_server.py         服务器启动入口（无界面）
├── run_client.py         客户端启动入口
├── build_exe.py          PyInstaller 打包脚本
├── assets/               图标、exe 版本信息与音效
│   ├── audio/
│   │   ├── piece_set.ogg      落子音效源文件
│   │   ├── piece_set.wav      运行时 WAV（构建生成，不提交）
│   │   ├── player_ready.ogg   准备音效源文件
│   │   ├── player_ready.wav   运行时 WAV（构建生成，不提交）
│   │   └── convert_to_wav.py  OGG -> WAV 转换脚本（需要 pygame）
│   ├── gobang.ico
│   └── version_info.txt
├── common/
│   ├── protocol.py       应用层协议：单行 JSON 编解码、常量
│   └── paths.py          源码/打包模式下的数据与日志路径
├── server/
│   ├── app.py            服务器主程序：accept、请求分发、房间/会话/结算
│   ├── game.py           连珠规则、禁手判定与胜负判定
│   ├── room.py           房间数据结构与快照
│   ├── session.py        会话对象（断线重连）
│   └── database.py       JSON 文件：账号、积分、对局记录
├── client/
│   ├── net.py            客户端网络层（请求/响应、事件、心跳）
│   ├── audio.py          音效播放（Windows winsound + WAV）
│   └── ui.py             Tkinter 图形界面
├── tests/
│   ├── agent.py          测试用协议客户端
│   ├── smoke_test.py     全功能冒烟测试
│   ├── rules_test.py     连珠禁手规则测试（含服务器集成）
│   ├── audio_test.py     音效 WAV 资源与静音空操作测试
│   ├── launcher_test.py  启动器与局域网开服测试
│   ├── concurrency_test.py 多桌并发一致性测试
│   ├── demo_client.py    演示自动化客户端
│   └── demo_launch.py    一键启动演示与截图
├── docs/images/          说明书用截图
├── data/gomoku.json      运行后生成的 JSON 数据文件
└── logs/gomoku.log       打包 exe 的运行日志
```

## 环境要求

- 运行 exe：Windows 10/11，无需安装 Python
- 源码运行：Python 3.10 及以上（开发验证环境：Python 3.14.6，Windows 11）
- 运行时仅使用标准库：`socket`、`threading`、`json`、`tkinter`、`winsound`
- 音效：`assets/audio/*.ogg` 是源文件，运行时播放 `*.wav`（Windows `winsound`
  不支持 OGG）。WAV 是构建产物，已按 100ms 尾巴裁掉 OGG 的长静音并做音量归一化，
  **不纳入版本库**；源码运行或打包前用转换脚本生成。
- 重新从 OGG 生成 WAV 时需要 `pygame`（仅开发/打包时需要，正常运行不需要）
- `assets/audio` 中 `mus_wait_for_battle*.ogg` 是两首 BGM 源文件；当前版本只接入
  落子 / 准备音效，未接入 BGM 播放（避免为混音引入 pygame/SDL 运行时依赖）
- 重新打包 exe 需要：`pyinstaller`（可选 `pillow` 用于重新生成图标）
- Windows 下建议使用 `py` 启动器；若 `python` 是应用商店占位程序，请改用 `py`

## 快速开始（推荐）

源码仓库只包含源码、资源与构建脚本，不提交编译产物，二选一：

- **方式 A（生成 exe，推荐给最终用户）**：双击 `打包exe.bat`，它会安装
  PyInstaller / pygame 并生成根目录的 `五子棋对战.exe`，完成后双击该 exe。
- **方式 B（直接用源码）**：双击 `一键启动.bat`；没有 exe 时它会自动回退到
  Python 源码，也可以运行 `py run_app.py --host`。

1. exe 主机模式首次启动时会询问是否配置 Windows 防火墙；选择“是”，在 UAC
   弹窗中允许一次。规则添加后，后续启动不再弹出防火墙网络选择窗口。
2. 程序自动以本机局域网 IP 开服，登录页会显示 `本机服务器已启动：192.168.x.x:9527`。
3. 在本机登录后创建房间；局域网内其他电脑运行同一程序（exe，或源码 + Python），
   把登录页的“服务器地址”改成主机 IP（端口 9527）即可加入。

### 多种启动方式

```bash
五子棋对战.exe                       # 自动：本机开服 + 客户端（默认）
五子棋对战.exe --host                # 强制主机模式
五子棋对战.exe --client              # 只启动客户端，登录页填写主机 IP
五子棋对战.exe --client 192.168.1.7  # 直接连接指定主机
五子棋对战.exe --server-only         # 只开服务器（显示服务器状态窗口）
五子棋对战.exe --server-only --headless  # 无窗口服务器（后台/服务器）
五子棋对战.exe --port 9600           # 指定端口
五子棋对战.exe --no-firewall         # 跳过防火墙配置
```

默认端口为 `9527`，默认监听 `0.0.0.0`。数据文件位于 exe 同目录的
`data/gomoku.json`；如果该目录不可写，会自动回落到 `%LOCALAPPDATA%\Gobang\data`。

### 关于防火墙和 SmartScreen

- Windows 防火墙的“公用/专用网络”弹窗来自系统对**新监听程序**的首次询问。
  程序在首次以主机模式启动时会申请一次管理员权限，为 exe 添加名为
  `GobangLan_<端口>_<路径哈希>` 的 TCP 入站规则（`profile=any`），从而避免后续弹窗。
  exe 被移动到新路径后会重新添加一条规则（不会误用旧路径的规则）。
- 如果取消 UAC，程序仍会启动，但局域网其他电脑可能连不上；可以重新运行并允许，
  或手动在 Windows 防火墙中放行 `五子棋对战.exe`。
- 未签名的 exe 首次运行可能触发 SmartScreen“Windows 已保护你的电脑”，
  点击“更多信息 → 仍要运行”即可。

## 源码运行

先启动服务器（默认监听 `127.0.0.1:9527`；局域网联机用 `0.0.0.0`）：

```bash
py run_server.py --host 0.0.0.0
```

再启动客户端（可开多个窗口模拟多名玩家与观战者）：

```bash
py run_client.py
py run_client.py --host 127.0.0.1 --port 9527
```

首次从源码运行如需音效，先生成运行时 WAV（WAV 不纳入版本库；没有 pygame 时
客户端仍可正常运行，只是不播放音效）：

```bash
py -3 -m pip install pygame-ce
py -3 assets/audio/convert_to_wav.py
```

也可以直接使用图形化启动器（自动开服 + 客户端）：

```bash
py run_app.py --host
py run_app.py --client 192.168.1.7
py run_app.py --server-only
```

服务器参数：

```bash
py run_server.py --host 0.0.0.0 --port 9527 --db data/gomoku.json
```

## 重新打包 exe

```bash
py -3 -m pip install pyinstaller
py -3 build_exe.py
```

或双击 `打包exe.bat`。打包前会调用 `assets/audio/convert_to_wav.py` 从 OGG
重新生成 WAV（缺少 pygame 时沿用已有 WAV）；`assets/` 目录会一起打进 exe。
产物为 `dist/五子棋对战.exe`，并自动复制到项目根目录。
exe 使用 `--onefile --windowed`，运行时日志写入 exe 同目录的 `logs/gomoku.log`。

## 测试

```bash
# 连珠规则：三三/四四/长连、五连优先、白棋无禁手、服务器集成
py tests/rules_test.py

# 音效资源：WAV 格式、时长、静音空操作
py tests/audio_test.py

# 启动器：局域网 IP、嵌入式开服、端口冲突、headless 入口
py tests/launcher_test.py

# 全功能冒烟测试（自动起服务器，10 项检查）
py tests/smoke_test.py

# 多桌并发测试：默认 4 桌，每桌 2 玩家 + 1 观战者，含断线重连
py tests/concurrency_test.py --tables 4 --port 9620
```

并发测试报告写入 `tests/results/concurrency_report.json`。

## 应用层协议摘要

单行 JSON，以 `\n` 分隔：

```
请求  {"type":"game.move","id":7,"data":{"row":7,"col":8}}
响应  {"type":"resp","id":7,"ok":true,"data":{...},"error":null}
事件  {"type":"event","event":"room_state","data":{...}}
```

请求 `id` 自增用于响应配对；事件由服务器主动推送，无 `id`。

主要请求类型：`register`、`login`、`resume`、`logout`、`rooms`、`room.create`、
`room.join`、`room.leave`、`room.ready`、`room.chat`、`game.move`、`game.resign`、
`ranking`、`ping`。

主要服务器事件：`rooms_changed`、`room_state`、`chat`、`player_ready`、`game_start`、
`game_over`、`room_notice`、`room_closed`、`kicked`。其中 `player_ready` 携带
`room_id/username/ready`，客户端据此播放准备音效；落子音效则由客户端比较相邻快照的
`game.serial/moves` 得到，重连或整屏重绘不会重复播放。

对局快照中的 `game.forbidden` 是服务器算出的黑棋禁手点列表（仅黑棋轮次非空），
`game.foul` 在因禁手结束时给出类型、棋形坐标与涉及棋子，客户端据此绘制红叉和
金色棋形，不参与任何规则判定。

## 说明

- 服务器默认监听所有网卡的 9527 端口；只在本机玩可把监听地址改为 `127.0.0.1`。
- 数据文件默认位于程序目录 `data/gomoku.json`，删除该文件即可重置所有账号与积分。
- 每次注册、登录、结算都会原子写回整个 JSON 文件；同一数据文件只能由一个服务器进程使用，
  多进程同时运行会互相覆盖。
- 运行日志输出到标准输出；打包 exe 输出到 `logs/gomoku.log`；并发测试会自动清理测试数据文件。
