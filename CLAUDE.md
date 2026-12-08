# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

计算机网络课程设计（题目 12）：Python 标准库实现的 C/S 架构五子棋网络对战系统。
一个服务器进程 + 多个 Tkinter 客户端。**服务器是唯一规则裁判与状态权威**，
客户端只渲染服务器下发的完整房间快照并上报用户操作——不要在客户端实现任何规则判定或状态推断。

规则采用连珠（Renju）：黑棋正好五连获胜；黑棋三三、四四、长连（六子及以上）禁手，
走出即判负；白棋无禁手，五连/长连都算胜；五连优先于禁手。

发布形态是一个 PyInstaller 单文件程序 `五子棋对战.exe`：启动时自动以本机局域网 IP
开服并进入客户端，其他电脑运行同一 exe 填写主机 IP 加入；首次以主机模式运行会申请
一次管理员权限配置 Windows 防火墙规则，避免每次启动弹出“公用/专用网络”对话框。

## 常用命令

Windows 下用 `py` 启动器（`python` 可能是应用商店占位程序）：

```bash
# 图形化启动（自动开服 + 客户端；源码运行）
py run_app.py --host
py run_app.py --client 192.168.1.7
py run_app.py --server-only            # 服务器状态窗口
py run_app.py --server-only --headless # 无窗口服务器
py run_app.py --port 9600 --no-firewall

# 传统方式（先服务器后客户端，客户端可开多个）
py run_server.py --host 0.0.0.0 --port 9527 --db data/gomoku.json
py run_client.py --host 127.0.0.1 --port 9527

# 打包 exe（需要 pyinstaller；产物在 dist/ 并复制到项目根目录）
py -3 -m pip install pyinstaller
py -3 build_exe.py
# 或双击 打包exe.bat

# 测试（每个脚本自带起停服务器，不是 pytest）
py tests/rules_test.py                    # 连珠禁手规则 + 服务器集成
py tests/audio_test.py                    # 音效 WAV 格式/时长/静音空操作
py tests/launcher_test.py                 # 启动器/局域网/端口冲突
py tests/smoke_test.py                    # 全功能冒烟测试，固定端口 9611
py tests/concurrency_test.py              # 并发测试，默认 4 桌、端口 9620
py tests/concurrency_test.py --tables 8 --port 9620
# 并发测试报告写入 tests/results/concurrency_report.json

# 音效：把 assets/audio/*.ogg 转成运行时 WAV（仅替换音效/打包时需要 pygame）
py -3 -m pip install pygame-ce
py -3 assets/audio/convert_to_wav.py

# 说明书生成（需要额外的 pillow / python-docx，非运行依赖）
py docs/make_diagrams.py
py -X utf8 docs/make_report.py            # -X utf8 避免 Windows 控制台编码问题
```

无 lint / 格式化工具配置。运行依赖仅标准库：`socket`、`threading`、`json`、`tkinter`、
`winsound`（Windows 音效）。

## 架构

### 通信协议（common/protocol.py）

单行 JSON + `\n` 分帧，三种报文：

```
请求  {"type":"game.move","id":7,"data":{...}}
响应  {"type":"resp","id":7,"ok":true,"data":{...},"error":null}
事件  {"type":"event","event":"room_state","data":{...}}      # 无 id，服务器主动推送
```

常量（棋盘 15×15、黑白/平局=1/2/3、房间状态、60 秒重连宽限、心跳间隔）都定义在此，客户端与服务器共用。

### 启动与打包（launcher.py / run_app.py / build_exe.py）

- `run_app.py` 是源码运行与打包 exe 的共同入口；冻结运行时把 stdout/stderr 重定向到
  exe 同目录的 `logs/gomoku.log`（windowed exe 没有控制台）。
- `launcher.py` 负责模式解析、嵌入式服务器、局域网 IP 探测和防火墙：
  - 默认 auto 模式：先尝试在 `0.0.0.0:9527` 开服；端口被占用则自动退回客户端连
    `127.0.0.1`。`--host` 强制主机、`--client [IP]` 只启动客户端、`--server-only` 只开服。
  - `EmbeddedServer` 在 daemon 线程里跑 `GameServer.start(ready_event=...)`，用
    `ready_event` 判断端口是否绑定成功；GUI 关闭时 `stop()`。
  - `get_lan_ip()` 用 UDP connect 选出口网卡，回落到主机名解析；登录页显示该地址。
  - 防火墙：`firewall_rule_exists()` 用 `netsh advfirewall firewall show rule` 查询；
    首次主机模式通过 `ShellExecuteExW(runas)` 提权运行 `--install-firewall`，
    添加 `GobangLan_<port>_<路径哈希>`（program + TCP + localport + profile=any）规则。
    规则名带 exe 路径哈希，exe 移动后会重新申请规则。源码模式（`sys.frozen` 为假）
    跳过自动配置，避免放行整个 python.exe。
- `common/paths.py`：`application_dir()` 在冻结模式返回 exe 所在目录；数据目录优先
  `exe/data`，不可写时回落 `%LOCALAPPDATA%\Gobang\data`。**不要用 `__file__` 定位
  exe 旁的数据文件**（onefile 模式 `__file__` 在临时解包目录）。
- 打包：`build_exe.py` 调用 PyInstaller（`--onefile --windowed --icon --version-file
  --add-data assets;assets`），图标在 `assets/gobang.ico`，版本信息在
  `assets/version_info.txt`。打包前会调用 `assets/audio/convert_to_wav.py` 从 OGG
  重新生成 WAV（缺少 pygame 时沿用已有 WAV）。`asset_path()` 优先读 exe 旁 assets，
  冻结包内回落到 `_MEIPASS/assets`。

### 服务器（server/）

- **app.py** — 并发模型：主线程 `accept`，每连接一个处理线程。`handlers` 字典按 `type` 分发；
  `AUTH_FREE` 集合里的请求免登录。业务错误抛 `ServerError`/`MoveError`，统一转成 `ok:false` 响应。
  `start(ready_event=None)` 的 `ready_event` 仅在端口绑定成功后置位，供启动器探测。
- **锁纪律（必须遵守）**：服务器锁 `self.lock` 保护 `rooms/sessions/online/conn_sessions` 四张表，
  房间锁 `room.lock` 保护房间内部状态；**加锁顺序固定为「先服务器锁，后房间锁」**。
  `_can_start` / `_start_game` / `_settle_if_needed` 等内部方法要求调用方已持有 `room.lock`。
- **状态同步**：任何状态变化都调用 `push_room()` 向每个成员推送完整快照（`room_state` 事件，
  不含聊天历史），并递增 `room.revision`；同时 `broadcast_lobby()` 推送房间列表。
  只有 `room.join` 的响应里附带含聊天历史的初始快照。
- **会话与断线重连**：`Session` 绑定 token，可跨 TCP 连接存活。TCP 断开只 `mark_offline()` 并保留席位；
  巡检线程每 5 秒清理超过 `GRACE_SECONDS`(60s) 未重连的会话。`_destroy_session` 负责退出房间、
  对局中判负、结算、清理表项。`resume` 请求凭 token 绑定新连接并返回房间快照。
- **结算**：`_settle_if_needed` 用 `game.settled` 保证每局只结算一次；积分规则为胜 +1、平/负 +0。
  `game_over` 数据包含 `reason`、`scores`、`foul`。
- **room.py** — 2 个玩家席位 + 观战者 + 当前对局 + 聊天。席位号始终连续 0..n-1；
  `remove_member` 移除玩家后会重排席位并清空当前对局。`status` 由 `game` 推导，不单独存储。
  `game_serial` 决定下一局执黑席位（奇数局 0 号执黑，偶数局 1 号执黑）。
- `handle_room_ready` 在准备状态由 False 变 True 时向房间广播 `player_ready` 事件
  （`room_id/username/ready`），客户端据此播放准备音效；即使第二个人准备后立即开局，
  事件也会在 `game_start` 之前发出。
- **game.py** — 连珠规则与禁手判定；`snapshot()` 生成客户端渲染数据（含 `foul`、`forbidden`）。
  详见下文“禁手算法”。
- **session.py** — `send()` 用 `send_lock` 串行化同一连接的写操作（服务器多线程会并发推送）。
- **database.py** — 整个 JSON 文件的原子写回（临时文件 + `os.replace`），PBKDF2-HMAC-SHA256 加盐。
  **同一数据文件只能由一个服务器进程使用**，多进程会互相覆盖。

### 禁手算法（server/game.py，改动前务必读）

- `apply_move` 先落子再判定；禁手**不是非法落子**，黑棋仍落子但立即判白胜（`winner=2`）。
- 判定顺序：正好五连（`_five_line`）→ 长连（`_overline_line`）→ 四四（`_fours`）→
  三三（`_threes`）。五连优先（RIF 9.2），所以黑棋同时成五与长连/四四/三三仍判胜。
- `_fours`：枚举直线半径 4 内的空点，若补一子后落点所在连续段正好为 5，则“5 子窗口去掉
  补点”的 4 颗棋子算一个四。活四的两个成五点对应同一组 4 子，`frozenset` 去重后只算
  一个四，因此活四不会误判为四四。
- `_threes`：枚举补点，若补一子后落点所在连续段正好为 4 且两端为空（活四），则“活四去掉
  补点”的 3 颗棋子算一个三。补点本身还用 `_is_forbidden_point` 判合法；若补点是黑棋禁手，
  该三是“假三”，不计入三三（RIF 9.3）。
- `_is_forbidden_point` 递归判定，`seen` 集合打破循环依赖（循环点按合法处理）。只在
  候选点确实能形成活四时才递归，性能可接受（15×15 中局约 5~10ms）。
- `forbidden_points()` 只在黑棋轮次、黑子至少 2 颗时计算；候选点取所有黑子直线半径 4 内
  的空点，按当前局面缓存，落子后失效。结果写入 `snapshot()["forbidden"]` 供客户端画红叉。
- 测试：`tests/rules_test.py` 覆盖五连、长连、三三、四四、活四、四三、五连优先、
  白棋无禁手、禁手点查询与落子一致、服务器判负结算。改规则后必须跑它 + 冒烟 + 并发测试。

### 客户端（client/）

- **net.py — `NetClient`**：接收线程把带 `id` 的响应交给阻塞等待的 `request()`，其余事件放入
  `events` 队列；断线时放入哨兵事件 `{"type":"__disconnected__"}` 并唤醒所有等待者；
  心跳线程每 `HEARTBEAT_INTERVAL` 发 `ping`。
- **audio.py — `SoundPlayer`**：用 Windows 标准库 `winsound` 异步播放 WAV。OGG 只是源文件，
  `assets/audio/convert_to_wav.py`（需要 pygame）负责裁静音、归一化并生成 WAV；
  `asset_path()` 定位 exe 旁或打包内的资源。非 Windows 下 `available=False`。
- **ui.py — Tkinter**：`GomokuApp(options)` 管理连接、视图切换（LoginView / LobbyView / RoomView）
  与事件。`options` 支持 `host/port/server/server_info`，供 `launcher.py` 注入。
  **Tk 只能在主线程操作**：所有后台请求回调和服务器事件都经 `ui_queue`，由 `_pump()` 每 50ms
  在主线程消费。房间视图按 `room_id` 复用，收到 `room_state` 时 `apply()` 整屏重绘。
  - 登录页显示主机模式下的局域网地址与防火墙提示；服务器地址/端口默认取 `app.host/app.port`，
    不再直接读 config。
  - 房间视图用红叉画 `game.forbidden`，用金色虚线和圆圈标出 `game.foul`；顶部“规则”按钮
    弹出连珠规则说明。
  - 落子音效在 `RoomView.apply()` 比较前后快照的 `game.serial/moves` 触发（避免响应与
    `room_state` 重复播放、避免重连/换房时播放）；准备音效由 `player_ready` 事件触发。
    顶部“音效：开/关”按钮切换并写入配置 `sound`。
- 客户端配置（host/port/username/token/sound）保存在 `~/.gomoku_client.json`，启动时用保存的
  token 自动 `resume`；连接断开后在 `RECONNECT_SECONDS`(45s) 内反复重连，失败则回到登录页。
  只有当本次启动的 host/port 与配置中的登录目标一致时才自动恢复会话（主机模式不会拿
  远程 token 去连本机）。

## 改动时的注意事项

- **协议变更需同时改三处**：`common/protocol.py`、`server/app.py` 的 handlers、`client/net.py`/`client/ui.py`。
  测试脚本 `tests/agent.py` 也依赖协议，改请求/事件格式时同步检查 `tests/`。
- 新增服务器请求：在 `GameServer.handlers` 注册，并确认是否需要加入 `AUTH_FREE`；
  参数校验统一用 `_text` / `_int`，业务错误抛 `ServerError`。
- 状态变化后必须 `push_room(room)`，否则客户端不会刷新；跨房间广播用 `broadcast_lobby()`。
- **`.bat` 批处理文件必须是 GBK 编码 + CRLF**，用于 cmd.exe；UTF-8 会让中文乱码，
  LF-only 会让 cmd 把中文行拆成命令（本项目曾因 `一键启动.bat` 是 LF 而启动失败）。
  修改后可用 `[IO.File]::ReadAllBytes` 检查 LF/CRLF 数量一致。
- 重置所有账号与积分：删除 `data/gomoku.json`。`data/gomoku.json` 是运行数据，可能出现在 git 状态中。
- 打包 exe 后，数据文件在 **exe 同目录** 的 `data/`，不是项目根目录；测试 exe 时不要与
  源码服务器的数据文件混用。
- 防火墙规则名为 `GobangLan_<port>_<路径哈希>`；若 exe 改名或移动，会按新路径重新
  申请规则。自动配置只在 `sys.frozen` 为真时执行。
- 音效：`assets/audio/*.ogg` 只是源文件，运行时读取同目录的 `*.wav`；替换 OGG 后必须
  运行 `py -3 assets/audio/convert_to_wav.py`（需要 pygame）重新生成 WAV。`winsound`
  不支持 OGG，也不支持音量参数；WAV 转换时已裁静音并归一化。打包时必须带
  `--add-data assets;assets`，否则 exe 里没有音效。`tests/audio_test.py` 检查 WAV 时长
  与格式（防止误把 42 秒长静音 WAV 打包进去）。
- 文档内容（正文、截图、架构/时序图）由 `docs/make_report.py` 和 `docs/make_diagrams.py` 生成，
  `docs/_template.docx` 是版式模板；改设计描述时优先改生成脚本而非直接编辑 .docx。

## 测试辅助

`tests/agent.py` 的 `Agent` 是测试用无界面客户端：内部线程持续消费事件流，提供
`request()`、`wait_state(predicate, since)`、`wait_event(name, since)`、`mark()`、`disconnect()`
（直接关 socket 模拟掉线）等原语。`tests/demo_client.py`、`demo_launch.py`、`capture_window.py`
仅用于自动截图演示（默认端口 9600），不属于正常运行路径。
