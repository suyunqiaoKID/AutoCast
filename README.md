# AutoCaster

SPEEDY TURTLE 的开源 CS2 赛事转播工具，仓库名为 AutoCast。

**v0.4 · CS2 观战接入与 DeepSeek 双人解说**　用一场确定性的 5v5 模拟赛体验自动导播、中文双人解说和透明 OBS 图层。演示不需要安装 CS2、OBS，也无需付费 API 或 GPU。支持从 CS2 观战端中途接入。已通过本地协议联调，尚未在真实赛事验证。

| 功能 | 当前范围 |
| --- | --- |
| 5v5 模拟 | 21 回合，准备、交火、安包、拆包、半场换边和终场结算。回合时间压缩，经济和走位为合成数据。 |
| 自动导播 | 基于距离、朝向、近期交火、回合击杀、残局和 C4 评分。四种风格，最短停留、切换分差、阵亡切换及手动接管。 |
| 导播台 | 比分、生命、护甲、武器、资金、K/D/A、击杀、候选分数和推荐理由。 |
| HUD | 1920×1080 透明页面，阵营色、当前选手、击杀提示、C4 和中文字幕。头像用首字母标识。 |
| 解说 | A 主喊，B 接话。默认使用本地规则，可选 DeepSeek 生成短对话。支持静默、抢占和本地语音。 |
| 模拟赛复盘 | 逐回合胜负、首杀转化、多杀精选、十人统计与 JSON 导出。默认规则选题，可选本机模型。 |
| Live | 同机配置、鉴权的 Observer GSI 接收、中途接入、人数变化、残局、回合胜方和建议镜头。没有游戏控制、专服事件接入、视频采集或自动开播。 |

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

### 试用解说与复盘

- 在控制台展开“声音设置”，选择 A、B 两种本地中文声线并调整音量和语速，再点“本地朗读”。只有一个中文声库时两人共用。声音设置从下一句生效。关闭朗读仅影响本页。
- 使用管理令牌后可点“全局静默”，停止后续字幕并清空待播队列。恢复解说不会补播旧任务。和比分一样，全局静默也受数据延迟影响。需要立即停掉本机语音时点“关闭朗读”。
- 在模拟赛准备或交火阶段可发送 1 到 80 个可打印字符的插播。该内容会显示在图层并写入数据库，切勿输入隐私或密钥。高优先级事件可打断插播，超时或跨回合时丢弃。状态栏中的抢占和丢弃计数按场累计。
- Live 中，单挑提示可打断一打多的解说，下包提示优先于单挑。队列只保留最新一条人数提示，最多等待 1.2 秒。完整观战信息显示一方无人存活，或回合已结束但胜方尚未确认时，撤下旧人数字幕，等待明确结果。
- 想快速查看复盘，可在启动前设置 `$env:AUTOCAST_INTERVAL="0.1"`。终场后在导播台顶部查看全场数据。多杀局指同一选手单回合至少两次击杀，首杀转化统计拿到首杀且最终赢下回合的次数。精选条目是事件记录，不包含视频。

### 试一次 DeepSeek 解说

在项目根目录打开 PowerShell，先试一段文字。此命令用模拟赛第三回合的首杀反转生成一组接话，最多发送一次可能计费的请求，显示结果后退出。

```powershell
.\start.cmd --audition
```

看到 `DeepSeek API key` 提示时，在**当前终端**粘贴密钥并按回车。输入时不会显示字符。密钥仅在这次进程里使用。不要把密钥写进命令行、聊天、项目文件或导播台。网页上的管理令牌要另设。

想跑完整模拟赛，在同一目录执行以下命令，按提示再次粘贴密钥。进入终端显示的导播台地址，查看“中文解说”下的请求数、播出句数和带 AI 标记的字幕。要听声音，点“本地朗读”。

```powershell
.\start.cmd --deepseek
```

- 如需管理功能，使用 `.\start.cmd --deepseek --control`。Linux / macOS 使用 `python -m backend --audition` 或 `python -m backend --deepseek`。
- 主喊先报关键事件，模型在空隙接话。首杀、安包后由 B 接一句，普通回合结束后由 B 和 A 对话。模拟赛会为请求多留几秒，Live 不等待模型。云端只生成文字，A、B 使用本机声库，未提供真人声线。
- 默认每次启动最多尝试 64 次，每回合最多 3 次，重新开赛不会重置额度。想小规模体验，可在启动前设置 `$env:AUTOCAST_DEEPSEEK_LIMIT="3"`。即使没有打开页面，后台仍可发送请求。用 Ctrl+C 停止服务。取消或丢弃的请求仍可能计费，界面仅累计接口返回的 token 用量。
- 模型超时、格式不符或战况变化时丢弃接话，本地播报继续。HTTP 401、402 等错误会停用本次会话的后续请求。检查密钥、余额和模型后再重启。生成内容可能有误，请先用模拟赛试听。
- 启用后会向 DeepSeek 发送事件摘要、阵营、比分或存活人数等必要事实，以及最近最多五句模型台词。模拟选手姓名用占位符替代。不会上传原始观战包、坐标、选手标识或手动插播。Live 数据可能在 HUD 延迟到期前发出，仅在赛事方允许云端处理时启用。

### 可选的本机复盘模型

赛后选题与 DeepSeek 实时接话独立，默认关闭。仅在 Mock 模式下，设置 `AUTOCAST_REVIEW_MODEL` 为已在本机运行的模型名后，每场终场请求一次 `http://127.0.0.1:11434/v1/chat/completions`。可用 `AUTOCAST_REVIEW_PORT` 修改端口，服务需要鉴权时用 `AUTOCAST_REVIEW_KEY`。仅连接用户信任的本机服务，程序不会下载模型。

程序只发送从模拟赛提取的候选复盘句。模型返回形如 `{"index":1}` 的编号，应用从候选列表取出原句。模型不能改写或追加战况。超时 4 秒、格式错误或越界时自动回退到规则选题。仅显示服务实际返回的 total_tokens，不估算费用。Live 不调用此功能。

### 接入正在进行的 CS2 比赛

使用一台独立、获准接收完整赛事数据的观战机。先按快速开始安装依赖并构建前端，在项目目录打开私密终端。确认赛事允许向 DeepSeek 发送摘要后执行以下命令。仅用本地规则时去掉 `--deepseek`。

```powershell
.\start.cmd --live --deepseek
```

1. 在终端的 `DeepSeek API key` 提示下粘贴密钥并回车。终端随后显示导播台与 HUD 的临时令牌，勿将终端画面用于直播。首次运行会在默认 Steam 安装目录的 `game/csgo/cfg` 下新建 `gamestate_integration_autocaster.cfg`。其中只写入本机 GSI 连接参数和 GSI 令牌。
2. 首次安装后启动或重启**观战客户端**，进入获准观看的 CSTV 或服务器观战席。如果 CS2 启动时已加载该配置，可以直接启动后端中途接入。无需重启比赛服务器。不支持输入任意比赛网址或通过普通参赛账号获取全员数据。
3. 打开终端显示的 Studio 地址，在右上角粘贴**管理令牌**并连接。打开 `/?hud` 时用独立的 **HUD 令牌**。默认令牌每次启动重新生成。打开本地朗读即可按角色播放字幕。
4. 在导播台确认 LIVE GSI、地图、比分、观战视角和“观战数据完整 · 5v5”。持续等待时先核对端口、配置文件和观战身份。最近 12 秒未收到完整十人血量时，不发起新的云端请求。配置了延迟时需等待对应时间。请先核对真实数据和音画同步。
5. 按 Ctrl+C 关闭后端。如需完全停用 GSI，在关闭游戏后仅移走本工具生成的 CFG，并重启观战客户端。配置中有私有上传令牌，勿上传。

非默认 Steam 库可用 `.\start.cmd --live --deepseek --cs2-dir "D:\SteamLibrary\steamapps\common\Counter-Strike Global Offensive"`，路径可通过 Steam 的“浏览本地文件”获取。也可设置 `AUTOCAST_CS2_DIR`。同名配置若与模板、端口或指定令牌不匹配，程序会停止且不覆盖它。配置创建后保持相同端口。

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
| AUTOCAST_PORT | 本机后端端口，默认 8000。若被占用，在启动前设置 `$env:AUTOCAST_PORT="18002"`，访问终端显示的地址。使用 Vite 时两个终端设置相同端口，GSI 的 URI 也需对应修改。 |
| AUTOCAST_MODE | mock 或 live，默认 mock，不能混合 |
| AUTOCAST_INTERVAL | 每个模拟步长的现实秒数，默认 1，范围 0.05 到 10 |
| AUTOCAST_DELAY | 统一数据延迟，默认 0 秒，最大 300 秒。覆盖字幕、比分、击杀及导播信息，不改变视频。 |
| AUTOCAST_DEEPSEEK | 默认 0，设置为 1 或使用 --deepseek 启用计费接话 |
| DEEPSEEK_API_KEY | 后端私有密钥，交互启动可按提示输入，单独设置不会开启服务 |
| AUTOCAST_DEEPSEEK_MODEL | 默认 deepseek-flash，也可选 deepseek-v4-pro |
| AUTOCAST_DEEPSEEK_LIMIT | 每进程最大请求次数，1 至 250，默认 64 |
| AUTOCAST_DB | 默认 .local/matches.sqlite |
| AUTOCAST_ADMIN_TOKEN | 控制接口与 Live 控制台令牌 |
| AUTOCAST_GSI_TOKEN | 观战机上传令牌 |
| AUTOCAST_HUD_TOKEN | Live 图层访问令牌 |

以下步骤供手动部署使用。使用上面的 `--live` 自动配置时可以跳过。手动部署以 `AUTOCAST_MODE=live` 启动，不加 `--live`。

1. 在授权观战机上设置 live 模式，以及三个不同的高强度随机令牌，分别至少 16 个字符。管理令牌使用可打印 ASCII。无需把令牌写入代码、网页地址或仓库。
2. 按 [配置示例](configs/gamestate_integration_autocaster.cfg.example) 在观战端的 game/csgo/cfg 下生成 gamestate_integration_autocaster.cfg，将占位符替换为私有 GSI 令牌。此文件只放在观战机，勿提交。重启游戏后以授权观战身份连接。
3. 启动后端，控制台输入管理令牌。HUD 单独输入图层令牌，OBS 可通过浏览器源交互输入。刷新后需重新输入。检查健康接口和实际字段，使用受控测试局核对比分、回合编号、玩家和时间轴。
4. 未校准 GOTV、视频和音频延迟前不要用于正式转播。Live 通过完整人数快照、C4 状态与明确胜方播报。不会用模拟数据、推断击杀或推荐选手冒充真实观战画面。

### 接口与历史

| 地址 | 协议及权限 |
| --- | --- |
| /api/gsi | POST JSON，Live 专用，auth.token 校验，限制 512 KiB |
| /api/control | POST JSON，Authorization Bearer 管理令牌。action 可用 pause、resume、restart、focus、auto、style。focus 带 target，style 带 style。silence 和 unsilence 控制全局静默。Mock 可用 say，带 speaker（A 或 B）和 text。Live 仅允许 style、auto、silence 和 unsilence。 |
| /ws/studio、/ws/hud | WebSocket 首条消息发送对应令牌文本，Mock 可传空字符串。随后接收完整 JSON 快照或心跳。 |
| /api/health | GET，12 秒未收到 Live 合法包会标记数据源离线 |

```sh
python scripts/export.py
python scripts/export.py --format csv
python scripts/export.py --format jsonl
python scripts/export.py --format summary
```

默认列出场次，导出时选择最近一场，可加 `--match 场次ID` 和 `--db 数据库路径`。CSV 给出最后一帧的选手统计，JSONL 按序输出快照和接收时间。summary 导出 v0.2 起已结束的模拟场次的比分、逐回合结果、选手、多杀精选和选题信息。保留个人标识的记录仅供内部复盘。数据库含观战数据，请自行限制访问和保留时间。

## 验收

```sh
python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
python scripts/smoke.py
python scripts/full_match.py
python scripts/live_smoke.py
python scripts/bench.py
```

运行 smoke.py 前确认后端端口和 5173 空闲。脚本自行启动临时服务，连接两个 WebSocket 客户端，验证 React HUD 标记并测量代理往返。full_match.py 在临时端口跑完 21 回合，并比对延迟 HUD 和导出数据。live_smoke.py 用临时配置、合成 GSI 和模拟 DeepSeek 回复测试本机 Live 接口，不接触已安装的游戏或付费服务。bench.py 用临时数据库运行 5 场加速模拟赛。具体结果和局限见 [进度记录](PROGRESS.md)。

[系统架构](ARCHITECTURE.md) · [接口调研](docs/technical-research.md) · [数据能力矩阵](docs/data-capability-matrix.md) · [MIT 许可证](LICENSE)
