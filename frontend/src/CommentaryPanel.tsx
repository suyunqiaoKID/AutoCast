import { useEffect, useState } from "react"
import { LocalSpeech } from "./speech"
import type { SpeechOptions } from "./speech"
import type { Call, Command, Frame } from "./stream"

const role = (line:Call) => line.kind==="manual"?"插播":line.speaker==="A"?"战况":"分析"

function Voice({line}:{line?:Call}){
  const [player] = useState(()=>typeof window!=="undefined" && window.speechSynthesis
    ? new LocalSpeech(window.speechSynthesis) : null)
  const [voices,setVoices] = useState<SpeechSynthesisVoice[]>([])
  const [enabled,setEnabled] = useState(false)
  const [error,report] = useState("")
  const [options,setOptions] = useState<SpeechOptions>({rate:1,volume:1,A:"",B:""})

  useEffect(()=>{
    if (!player) return
    const update = ()=>setVoices(player.voices())
    update()
    window.speechSynthesis.addEventListener("voiceschanged",update)
    return ()=>{
      window.speechSynthesis.removeEventListener("voiceschanged",update)
      player.stop()
    }
  },[player])

  useEffect(()=>{
    if (!player || !enabled || !line || !voices.length) {
      player?.stop()
      return
    }
    player.play(line,options,report)
  },[enabled,player,line,voices,options])

  return <div className="voice">
    <button disabled={!player} aria-pressed={enabled} onClick={()=>{
      report("")
      if (enabled) player?.stop()
      setEnabled(!enabled)
    }}>{enabled?"关闭朗读":"本地朗读"}</button>
    <details>
      <summary>声音设置</summary>
      <div className="voice-settings">
        {(["A","B"] as const).map(speaker=><label key={speaker}>
          {speaker==="A"?"A · 战况":"B · 分析"}
          <select value={options[speaker]} onChange={e=>setOptions({...options,[speaker]:e.target.value})}>
            <option value="">自动选择</option>
            {voices.map(v=><option key={v.voiceURI} value={v.voiceURI}>{v.name}</option>)}
          </select>
        </label>)}
        <label>音量 {Math.round(options.volume*100)}%
          <input type="range" min="0" max="1" step=".05" value={options.volume}
            onChange={e=>setOptions({...options,volume:+e.target.value})}/>
        </label>
        <label>语速 {options.rate.toFixed(1)}×
          <input type="range" min=".7" max="1.5" step=".1" value={options.rate}
            onChange={e=>setOptions({...options,rate:+e.target.value})}/>
        </label>
      </div>
      <p>设置从下一句生效。仅使用本机中文声库。</p>
    </details>
    {!player && <p>浏览器不支持本地朗读。</p>}
    {enabled && <p>{voices.length ? error : "未检测到中文声库，当前仅显示字幕。"}</p>}
  </div>
}

export function CommentaryPanel({f,control,source}:{f:Frame;control:Command;source:boolean}){
  const [speaker,setSpeaker] = useState<"A"|"B">("B")
  const [draft,setDraft] = useState("")
  const [sending,setSending] = useState(false)
  const [sent,setSent] = useState(false)
  const c = f.commentary
  const ai = f.deepseek
  const current = source && !f.paused && !c.muted ? f.captions[0] : undefined
  const status = !source?"信号中断":f.paused?"模拟已暂停":c.muted?"全局静默":current?"当前字幕":"等待事件"
  const history = c.history.filter(line=>line.id!==current?.id)
  const canSend = !c.muted && source && !f.paused && ["freezetime","live"].includes(f.phase)

  return <article className="calls">
    <div className="section-title"><h3>中文解说</h3>
      <button aria-pressed={c.muted} onClick={()=>control(c.muted?"unsilence":"silence")}>
        {c.muted?"恢复解说":"全局静默"}
      </button>
    </div>
    {ai?<div className="ai-status">
      <div><b>DeepSeek</b><span>{ai.error??(ai.pending?"接话中":ai.calls>=ai.limit?"已达上限":"已启用")}</span></div>
      <small>请求 {ai.calls}/{ai.limit} · 播出 {ai.aired} 句 · 丢弃 {ai.dropped} 组</small>
      <small>{ai.model}{ai.latency!==null&&" · "+ai.latency+" ms"}
        {ai.metered>0&&" · "+ai.tokens+" tokens"}</small>
    </div>:<small className="local-status">本地规则 · DeepSeek 未启用</small>}
    <div className="call-status"><small>{status}</small><span>待播 {c.queued}　抢占 {c.interruptions}　丢弃 {c.dropped}</span></div>
    {current&&<div className="call current" aria-live="polite"><b>{role(current)}{current.kind==="dialogue"&&" · AI"}</b>{current.text}</div>}
    <Voice line={current}/>
    {f.mode==="mock"&&<form className="manual-call" onSubmit={async e=>{
      e.preventDefault()
      if (!canSend || !draft.trim() || sending) return
      setSending(true)
      const ok = await control("say",draft.trim(),speaker)
      setSending(false)
      if (ok) {setDraft("");setSent(true)}
    }}>
      <select aria-label="插播角色" value={speaker} onChange={e=>setSpeaker(e.target.value as "A"|"B")}>
        <option value="A">A 战况</option><option value="B">B 分析</option>
      </select>
      <input aria-label="模拟插播内容" maxLength={80} placeholder={sent?"已提交至队列":"模拟插播，最多 80 字"} value={draft}
        disabled={sending} onChange={e=>{setDraft(e.target.value);setSent(false)}}/>
      <button disabled={!canSend || !draft.trim() || sending}>插播</button>
    </form>}
    {history.length>0&&<details className="past">
      <summary>本回合记录 · {history.length}</summary>
      {history.map(line=><div className="call" key={line.id}><b>{role(line)}</b>{line.text}</div>)}
    </details>}
  </article>
}
