# AutoCaster 进度

## 待评审 · 2026-12-30

- 调整 Live 单挑抢占和人数提示过期处理，补计被替换的待播提示。避免同回合迟到的低级别结算覆盖终场。新增 4 项回归测试。
- `python -m unittest discover -s backend/tests -v` 49 项通过，`npm --prefix frontend run build` 通过。`python scripts/full_match.py` 通过 21 回合和复盘清屏检查，`python scripts/smoke.py` 与 `python scripts/live_smoke.py` 均通过。仅使用模拟数据、本地回环和模拟模型响应，实机验证仍待进行。

## v0.4 · 2026-12-30

- 增加 `--live`、`--cs2-dir` 与 backend/observer_setup.py。同机安装自己的 GSI 配置并复用，自动生成独立的管理、HUD 和 GSI 令牌。Live 接入可与 `--deepseek` 组合。
- 观战端支持中途加入、人数变化、残局、C4 与回合胜方。前端显示观战数据完整性。未取得近期完整十人血量时暂停新的模型请求。保持 Mock 独立，Live 不注入游戏、不控制镜头、不开播。
- `python -m unittest discover -s backend/tests -v` 45 项通过。`npm.cmd --prefix frontend run build` 通过。`python scripts/smoke.py` 验证双 WebSocket、控制、渲染和模拟语音，100 次命令至 HUD 解码 P95 为 8.65 ms。`python scripts/full_match.py` 通过 21 回合，13 比 8，第 445 帧清屏。
- `python scripts/live_smoke.py` 通过。临时目录生成 CFG，使用本机 Uvicorn 接收合成 GSI，验证未鉴权请求拒绝、第九回合 4 对 3 加入、模拟 DeepSeek 接话、延迟 HUD、下包和明确 T 方获胜。
- 已验证识别 Windows 默认 CS2 目录，未修改实际游戏配置。未启动 CS2、连接真实比赛、请求付费接口或实测 OBS。下一步在授权观战席核实 GSI 版本、回合边界、延迟和语音质量。

## v0.3 · 2026-12-30

### 中文双人解说与可选的 DeepSeek

- `backend/app/commentary.py` 调整主喊、残局、首杀反转和上一回合回顾。常规交火可只保留击杀提示。未启用 DeepSeek 时全场离线可运行。
- `backend/app/deepseek.py` 与 `runtime.py` 实现异步接话、占位符、时效校验、错误退避和次数上限。`start.cmd` 支持 `--audition` 单次文字试稿与 `--deepseek` 整场解说，密钥可在本机终端隐藏输入。禁止与控制台、观战或图层令牌共用密钥。
- 导播台显示请求、播出、丢弃、耗时和 API 返回的 token 数。模型字幕带 AI 标记，沿用本地双角色朗读。更新 README、环境示例、架构和接口调研。

### 验收记录

| 命令 | 结果 |
| --- | --- |
| `python -m unittest discover -s backend/tests -v` | 38 项通过。覆盖单次试稿、首杀和胜局接话、Live 残局、脱敏、令牌隔离、鉴权失败、过时回复、预算及模拟 HTTP 到 HUD WebSocket 的完整链路 |
| `npm.cmd --prefix frontend run build` | TypeScript 和 Vite 生产构建通过 |
| `python scripts/smoke.py` | 端口 18004，React 导播台、HUD、模拟语音、Vite 与双 WebSocket 通过，100 次本地控制至 HUD 解码 P95 为 15.04 ms |
| `python scripts/full_match.py` | 21 回合，13 比 8，终场后第 445 帧清屏。SQLite 与延迟 HUD 一致 |
| `python scripts/bench.py` | 2210 帧含 SQLite 写入的 P95 为 0.489 ms，1225 次规则文本构造的 P95 为 0.0068 ms |

### 限制与下一步

上述测试未请求付费服务，延迟数据不含模型推理、语音播放或视频。建议先单次试稿，再限制请求数跑模拟赛，记录实际接话延迟、重复率、被打断比例和事实偏差。未测试真实 GSI、真人声线或 OBS。正式赛事前须确认观战数据处理权限和语音授权。

## v0.2 · 2026-12-30

### 解说和模拟赛复盘

- 后端 commentary.py、state.py、runtime.py 和 main.py 实现任务优先级、过期、去重、轮换、抢占、跨回合清理、定时清屏、静默和仅 Mock 可用的鉴权文字插播。simulator.py 标记首杀并调整开场交火顺序，修复首杀方固定输掉回合的偏差。
- review.py 汇总战绩、首杀、多杀和换边前后的胜负。模拟赛可选本机模型挑选已核实的复盘句，失败自动使用规则。不调用付费服务。scripts/export.py 支持 summary。
- frontend/src/CommentaryPanel.tsx、speech.ts、Report.tsx 与导播台和 HUD 同步。增加声线、音量、语速、插播、记录和终场面板。backend/__main__.py、start.cmd、Vite 配置支持指定本地端口。
- README.md、ARCHITECTURE.md、.env.example 和 docs/technical-research.md 记录使用方法、调度规则和接口依据。测试见 backend/tests/、frontend/test-render.mjs、scripts/smoke.py 和 scripts/full_match.py。

### 验收记录

Windows 上使用 Python 3.11 和本地 Node 依赖。默认端口测试期间已有占用，保留原进程，在另一个端口验证。

| 命令 | 结果 |
| --- | --- |
| `python -m unittest discover -s backend/tests -v` | 25 项通过，包含密集交火、时钟推进、鉴权、角色轮换、丢弃、静默换图、21 回合统计及超时回退 |
| `npm.cmd --prefix frontend run build` | TypeScript 与 Vite 构建成功 |
| `$env:AUTOCAST_PORT="18002"` 后运行 `python scripts/smoke.py` | Vite 双 WebSocket、HTTP 控制、React 服务端渲染和模拟语音通过。100 次控制请求至 HUD 客户端解码 P95 13.42 ms，不含绘制或音频 |
| `python scripts/full_match.py` | 临时端口，300 ms 数据延迟，完整 21 回合，SPEEDY TURTLE 13 比 8，首杀方赢 14 回合。终场选题播报后第 445 帧字幕清空，SQLite 复盘与 WebSocket 一致 |
| `python scripts/bench.py` | 五场共 2210 帧，含 SQLite 的本地处理 P95 0.480 ms。1225 次规则文本构造 P95 0.0061 ms |

### 限制与下一步

- 本地模型 HTTP 使用测试替身，浏览器语音使用模拟声库。没有实测推理、真实发声、OBS 混音与音频延迟。当前优先级以字幕投放时间为准，播放被打断后不会续读。
- 真实比赛仍需授权观战样本和权威服务器事件。当前复盘仅适用于固定名单模拟赛。精选仅列事件，未录制视频。
- 后续可优先实现 OBS WebSocket 的只读状态与手动场景管理，验证回放缓冲与音频接入。继续禁止自动开播。

## v0.1 · 2026-12-30

Windows，Python 3.11，Node 24.15.0。开发机未能访问 PyPI 和 npm 在线源，本次复用本机已安装的 Python 包和可校验的前端依赖缓存。未测试全新机器在线安装。

| 阶段 | 已完成 | 涉及文件 | 尚待验证 |
| --- | --- | --- | --- |
| 0 | 接口调研、能力边界、数据流、安全原则 | docs/、ARCHITECTURE.md、AGENTS.md | 真实 CS2 版本与赛事权限 |
| 1 | HTTP 接收、状态合并、WebSocket、SQLite、完整模拟比赛、导播台与透明 HUD | backend/app/、frontend/、configs/、start.cmd | 真机浏览器和 OBS 画面、长期稳定性 |
| 2 | 启发式接敌评分、四种风格、手动接管、阵亡切换、逐帧记录 | director.py、Studio.tsx、test_match.py | 真实镜头控制。距离和朝向无法判断遮挡 |
| 3 部分 | 规则字幕、按事件切换 A/B 角色、本地中文朗读入口 | commentary.py、Studio.tsx | 云端 LLM/TTS、完整优先级调度、成本、音频延迟 |
| 4 至 6 部分基础 | 统一延迟、导出、端口隔离和认证 | runtime.py、storage.py、scripts/ | 专服、MatchZy、OBS 控制与回放、压测和生产部署 |

### 已执行验收

- `python -m unittest discover -s backend/tests -v` 通过 8 项。验证 21 回合 13∶8、换边、交火前推荐、阵亡切镜、最短停留、字幕过期、重复和迟到包、缺字段、授权、WebSocket 重连、延迟与回放。
- `npm.cmd --prefix frontend run build` 通过 TypeScript 检查和 Vite 生产打包。
- `python scripts/smoke.py` 通过真实的 Uvicorn、Vite HTTP 代理、双 WebSocket、暂停、导播风格切换和 React 导播台和 HUD 服务端渲染。独立进程隔离时回环连接超时，改用同一测试进程启动两个子服务完成联调。
- `python scripts/bench.py` 在临时 SQLite 文件上跑 5 场。处理 2,210 帧，含状态更新、规则字幕、导播、序列化和入库，P95 为 0.409 ms。单独构造 1,225 条规则文本，P95 为 0.0019 ms。
- 同机、零额外延迟、内存数据库，100 次控制请求经 Vite 到 HUD 客户端解码完成的 P95 为 8.12 ms。该数字包含 HTTP 控制请求，未测浏览器绘制、视频、TTS 或跨网延迟。
- `start.cmd` 已验证本机启动，访问 /、/?hud 和 /api/health 均返回 200。启动脚本优先使用虚拟环境，再尝试 Windows 用户目录下的 Python 3.11。`python scripts/export.py --format csv` 已验证能读取本地模拟赛数据库。

### 下一步

1. 在隔离观战机录制一份去标识的真实 GSI 样本，核实回合编号、换边、加时、重赛、断线选手清退和实际权限。当前按 provider.timestamp 丢弃较早数据，同秒按到达顺序处理，尚无跨源时钟同步。只保存校验后的已知字段，不保存完整原包。
2. 使用权威专服事件源验证击杀和伤害。先标定 GOTV 延迟，再并入广播时间轴。内存延迟队列最多保留 8192 帧，过载将丢旧帧。重启不会自动续接上一场。
3. 实测 OBS 浏览器源与本地语音，验证获准的观战控制方式。接入真实场景切换、精彩片段和赛后分析前保留纯模拟回归测试。
