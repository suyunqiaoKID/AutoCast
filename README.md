# AutoCaster

SPEEDY TURTLE 的开源 CS2 赛事转播工具，仓库名为 AutoCast。

**v0.1 · 本地演示版**　用一场确定性的 5v5 模拟赛体验自动导播、中文双角色规则字幕和透明 OBS 图层。演示不需要安装 CS2、OBS，也无需付费 API 或 GPU。真实观战接入仍处于接口验证阶段。

| 功能 | 当前范围 |
| --- | --- |
| 5v5 模拟 | 21 回合，准备、交火、安包、拆包、半场换边和终场结算。回合时间压缩，经济和走位为合成数据。 |
| 自动导播 | 基于距离、朝向、近期交火、回合击杀、残局和 C4 评分。四种风格，最短停留、切换分差、阵亡切换及手动接管。 |
| 导播台 | 比分、生命、护甲、武器、资金、K/D/A、击杀、候选分数和推荐理由。 |
| HUD | 1920×1080 透明页面，阵营色、当前选手、击杀提示、C4 和中文字幕。头像用首字母标识。 |
| 解说 | A 报战况，B 报回合和比分。可选系统本地中文朗读。没有调用大模型或云端 TTS。 |
| Live | 鉴权的 Observer GSI 接收、状态合并和建议镜头。没有游戏控制、专服事件接入、视频采集或自动开播。 |

## 快速开始

安装 Python 3.11 和 Node.js 22.12+，在项目根目录执行。Windows PowerShell 示例使用系统 Python 启动器，若当前 python 已是 3.11，可直接用 python 替代 py -3.11。

```powershell
git clone https://github.com/suyunqiaoKID/AutoCast.git
cd AutoCast
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
.\start.cmd --control
```

首次使用 `--control` 时在终端输入自选管理令牌，至少 16 个可打印 ASCII 字符，不含首尾空格。进入控制台后，在右上角输入同一令牌并连接。只想看模拟赛可用 `.\start.cmd`，没有设置管理令牌时控制接口默认关闭。已构建过的前端需在源码更新后重新构建。

Linux / macOS 使用 `python3.11 -m venv .venv`，然后执行 `source .venv/bin/activate`、`python -m pip install -r backend/requirements.txt`、`npm --prefix frontend install`、`npm --prefix frontend run build`、`python -m backend --control`。

- [导播台](http://127.0.0.1:8000/) 与 [透明 HUD](http://127.0.0.1:8000/?hud) 共用一个后端。使用 Ctrl+C 停止服务。
- [健康检查](http://127.0.0.1:8000/api/health) 只报告模式、延迟和数据源状态。
- 观察首个交火前的推荐，点击存活选手接管镜头，点击“恢复自动”交还控制权。模拟赛默认约 7 分半钟，结束时保留比分。可通过“重新开赛”再跑一场。
- OBS 添加浏览器源，URL 使用上面的 HUD 地址，宽 1920、高 1080。游戏画面需另行采集。语音仅由点击“本地朗读”的控制台播放，需系统具备中文本地声库，双声线取决于声库数量。OBS 音频采集需单独配置。
- 所有页面仅供授权观战团队在隔离环境中使用。不要将端口、密钥、观战画面或数据文件提供给参赛选手。

### 开发模式

激活 Python 虚拟环境，安装上述依赖。两个终端分别运行以下命令。

```sh
python -m backend --control
```

```sh
npm --prefix frontend run dev
```

访问 [Vite 控制台](http://127.0.0.1:5173/) 或 [Vite HUD](http://127.0.0.1:5173/?hud)。Vite 将 HTTP 和 WebSocket 转发至本机 8000 端口。请勿启用多 worker。Windows 若 npm.ps1 受限可用 npm.cmd。

## 配置与 Live 试接

配置通过当前进程环境变量传入，`.env.example` 仅作说明，不会自动加载。默认只监听 127.0.0.1。跨机器部署前应单独设计隔离网络、加密通道和来源校验。

| 变量 | 默认或要求 |
| --- | --- |
| AUTOCAST_MODE | mock 或 live，默认 mock，不能混合 |
| AUTOCAST_INTERVAL | 每个模拟步长的现实秒数，默认 1，范围 0.05 到 10 |
| AUTOCAST_DELAY | 统一数据延迟，默认 0 秒，最大 300 秒。覆盖字幕、比分、击杀及导播信息，不改变视频。 |
| AUTOCAST_DB | 默认 .local/matches.sqlite |
| AUTOCAST_ADMIN_TOKEN | 控制接口与 Live 控制台令牌 |
| AUTOCAST_GSI_TOKEN | 观战机上传令牌 |
| AUTOCAST_HUD_TOKEN | Live 图层访问令牌 |

1. 在授权观战机上设置 live 模式，以及三个不同的高强度随机令牌，分别至少 16 个字符。管理令牌使用可打印 ASCII。无需把令牌写入代码、网页地址或仓库。
2. 按 [配置示例](configs/gamestate_integration_autocaster.cfg.example) 在观战端的 game/csgo/cfg 下生成 gamestate_integration_autocaster.cfg，将占位符替换为私有 GSI 令牌。此文件只放在观战机，勿提交。重启游戏后以授权观战身份连接。
3. 启动后端，控制台输入管理令牌。HUD 单独输入图层令牌，OBS 可通过浏览器源交互输入。刷新后需重新输入。检查健康接口和实际字段，使用受控测试局核对比分、回合编号、玩家和时间轴。
4. 未校准 GOTV、视频和音频延迟前不要用于正式转播。Live 仅展示收到的状态及部分 C4 状态变化。不会用模拟数据、推断击杀或推荐选手冒充真实观战画面。

### 接口与历史

| 地址 | 协议及权限 |
| --- | --- |
| /api/gsi | POST JSON，Live 专用，auth.token 校验，限制 512 KiB |
| /api/control | POST JSON，Authorization Bearer 管理令牌。action 可用 pause、resume、restart、focus、auto、style。focus 带 target，style 带 style。Live 仅允许变更建议风格和恢复自动建议。 |
| /ws/studio、/ws/hud | WebSocket 首条消息发送对应令牌文本，Mock 可传空字符串。随后接收完整 JSON 快照或心跳。 |
| /api/health | GET，12 秒未收到 Live 合法包会标记数据源离线 |

```sh
python scripts/export.py
python scripts/export.py --format csv
python scripts/export.py --format jsonl
```

默认列出场次，导出时选择最近一场，可加 `--match 场次ID` 和 `--db 数据库路径`。CSV 给出最后一帧的选手统计，JSONL 按序输出快照和接收时间。保留个人标识的记录仅供内部复盘。数据库含观战数据，请自行限制访问和保留时间。

## 验收

```sh
python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
python scripts/smoke.py
python scripts/bench.py
```

运行 smoke.py 前释放 8000 和 5173 端口。脚本自行启动临时服务，连接两个 WebSocket 客户端，验证 React HUD 标记并测量代理往返。bench.py 用临时数据库运行 5 场加速模拟赛。具体结果和局限见 [进度记录](PROGRESS.md)。

[系统架构](ARCHITECTURE.md) · [接口调研](docs/technical-research.md) · [数据能力矩阵](docs/data-capability-matrix.md) · [MIT 许可证](LICENSE)
