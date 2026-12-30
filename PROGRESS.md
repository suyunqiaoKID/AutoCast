# AutoCaster 进度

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
