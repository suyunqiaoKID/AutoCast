# 接口调研与实测边界

以下“文档确认”只代表查到接口定义。当前验收不依赖运行游戏、专服、OBS 或付费服务。

| 项目 | 查证结果与来源 | 仍待验证 |
| --- | --- | --- |
| GSI | [Valve 入口](https://developer.valvesoftware.com/wiki/Counter-Strike:_Global_Offensive_Game_State_Integration) 此次无法直接读取。交叉检查 [CS2 接收器源码](https://github.com/antonpup/CounterStrike2GSI/blob/master/CounterStrike2GSI/GameState.cs)、[配置和权限](https://github.com/osztenkurden/csgogsi/blob/master/docs/integration.md) 和 [示例](https://github.com/st0nie/gsi-cs2-rs/blob/main/gsi_cfg/gamestate_integration_fast.cfg)。客户端向指定 URL POST，观战可选 allplayers 等数据块。 | 目标版本实际发包频率、旁观权限、重连与换边形态。只接受授权观战机。 |
| CounterStrikeSharp | [EventPlayerDeath](https://docs.cssharp.dev/api/CounterStrikeSharp.API.Core.EventPlayerDeath.html) 对应 player_death。 | 插件版本、服务器时间与 GOTV 偏移未实测。 |
| MatchZy | [配置说明](https://shobhit-pathak.github.io/MatchZy/configuration/) 支持 matchzy_remote_log_url 与请求头鉴权，也能导出 CSV。 | 暂未接入，先验证事件 ID、字段和重试语义。 |
| 观战控制 | [第三方命令清单](https://github.com/ArmynC/ArminC-CS2-Cvars/blob/main/cvars/cvarlist.md) 记录 spec_player 等候选命令。GSI 只输出数据。 | 不保证当前比赛环境支持外部控制。只做虚拟切镜和推荐，避免注入、内存读取及反作弊规避。 |
| OBS | [WebSocket v5 协议](https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md) 与 [Browser Source](https://obsproject.com/kb/Browser-Source) 文档可查。透明网页用于合成。 | 暂无场景、录制或开播控制。Replay Buffer 只保留录到的节目画面。 |
| TTS | [Web Speech](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/speak) 支持语音队列。可由独立浏览器播放并在 OBS 中采集。 | 系统中文声库、OBS 内置浏览器支持、音画同步需实机核对。 |

## v0.2 语音与复盘

- 对照 MDN 的 [cancel](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/cancel)、[voiceschanged](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/voiceschanged_event)、[localService](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService)、[rate](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisUtterance/rate) 与 [volume](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisUtterance/volume)。使用测试声库验证本地筛选、取消及配置传递。实际中文发音与 OBS 输出未验证。
- 参考 [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) 与 [本地兼容服务](https://docs.ollama.com/api/openai-compatibility)。使用非流式消息、JSON 对象、choices[0].message.content 和可选 usage.total_tokens。仅以 HTTP 测试替身验证协议，目标模型是否支持 JSON 格式仍需实测。

## v0.3 DeepSeek 实时接话

- 对照 [DeepSeek 首次调用](https://api-docs.deepseek.com/) 与 [Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion/)。使用 Bearer 认证和 POST https://api.deepseek.com/chat/completions，默认 deepseek-flash，非流式，thinking.type 设为 disabled，max_tokens 为 160。仅接受正常结束的完整回复，用量读取 usage.total_tokens。
- 根据 [JSON Output](https://api-docs.deepseek.com/guides/json_mode/) 设置 response_format.type 为 json_object，在提示中给出 JSON 样例，空内容和格式异常按失败处理。 [赛事公开介绍](https://www.csgo.com.cn/article/details/20241101/225768.html) 仅作解说背景参考。角色和台词为原创设计，未使用录音或真人音色。
- 使用 HTTP 模拟响应验证请求和 WebSocket 字幕。尚未使用实际账户验证延迟、计费、模型输出质量或可用率。启用前请核对赛事数据外发权限。

## v0.4 同机 CS2 观战

- [CS2 接入说明](https://github.com/osztenkurden/csgogsi/blob/master/docs/integration.md)、[观战 HUD 安装示例](https://github.com/Nodwin-Gaming/cs2-hud-sample)、[GSI 模板](https://github.com/Nescabir/go-cs2-gsi/blob/master/gamestate_integration_template.cfg) 交叉核对 game/csgo/cfg、命名、重启和观战权限。此次仍无法直接读取 Valve Wiki 正文。
- 参照 [CS2 接收器字段](https://github.com/Abobibius/CS2-C-GSI-Server) 和 [观战 HUD 字段表](https://github.com/fyflo/CS-CS2-CSGO-HUDS-Observer-fyflo) 核对 round.phase、round.win_team、map.round、玩家血量和 phase_countdowns。回合结束时 map.round 与比分更新可能错帧，当前只在已有上一帧时处理提前递增，首次恰在结算时接入可能偏一局。未验证加时、实际换边、恢复存档与版本差异。
