import { useEffect, useRef, useState } from "react"
import { Crest, Feed, Roster, Score } from "./Hud"
import type { Call, Frame } from "./stream"

const styles = {balanced:"均衡",aggressive:"进攻",tactical:"战术",cinematic:"长镜头"}

function Voice({line}:{line?:Call}){
  const [enabled,toggle] = useState(false)
  const [error,report] = useState("")
  const last = useRef("")
  useEffect(()=>{
    if(!enabled || !line || last.current===line.id) return
    last.current=line.id
    const audio=window.speechSynthesis
    const voices=audio.getVoices().filter(v=>v.localService&&v.lang.startsWith("zh"))
    if(!voices.length){report("系统无本地中文语音");return}
    report("")
    const u=new SpeechSynthesisUtterance(line.text)
    u.voice=voices[line.speaker==="B"?1:0]??voices[0]
    u.rate=line.speaker==="A"?1.22:1
    audio.cancel()
    audio.speak(u)
  },[enabled,line])
  useEffect(()=>()=>window.speechSynthesis?.cancel(),[])
  return <button disabled={typeof window==="undefined" || !("speechSynthesis" in window)} onClick={()=>{
    window.speechSynthesis.cancel();last.current="";report("");toggle(!enabled)
  }}>{enabled?error||"关闭语音":"本地朗读"}</button>
}

type Command=(action:string,value?:string)=>void
export function Studio({f,control,source}:{f:Frame;control:Command;source:boolean}){
  const d=f.director
  const lookup=(id:string|null)=>f.players.find(p=>p.id===id)
  const current=lookup(d.current),best=lookup(d.best)
  const ranking=Object.entries(d.scores).sort((a,b)=>b[1].score-a[1].score)
  const mock=f.mode==="mock"
  const top=f.captions[0]
  return <>
    <div className="tools">
      <div><span className="tag">{mock?"MOCK":"LIVE GSI"}</span>
        <strong>{f.map.replace("de_","").toUpperCase()||"等待地图"}</strong>
        <span>{mock?"BO1 · 5v5 模拟赛":"仅观战建议"}</span>
      </div>
      <div>
        {mock&&<><button onClick={()=>control(f.paused?"resume":"pause")} disabled={f.phase==="gameover"}>{f.paused?"继续比赛":"暂停模拟"}</button>
        <button onClick={()=>control("restart")}>重新开赛</button></>}
        <a className="primary" href="/?hud" target="_blank" rel="noreferrer">打开 HUD ↗</a>
      </div>
    </div>
    <section className="desk">
      <div className="left">
        <article className="stage">
          <Score f={f}/>
          <div className="field">
            <Roster f={f} side="CT"/>
            <div className="monitor">
              <small>{mock?"VIRTUAL CAM":"OBSERVER"}</small>
              <div className={"scope "+current?.side}><i/><Crest night={current&&f.teams[current.side].name==="NIGHTFALL"}/></div>
              <h2>{current?.name??"—"}</h2>
              <small>{current?.weapon?.toUpperCase()??"等待视角"}</small>
              <p>{d.reason}</p>
            </div>
            <Roster f={f} side="T"/>
          </div>
          <div className="strip"><span className="led"/>{source?"数据源在线":"信号中断"}<span>延迟 {f.delay}s</span><span className="right">FRAME　{String(f.seq).padStart(5,"0")}</span></div>
        </article>
        <div className="bottom">
          <article className="calls">
            <div className="section-title"><h3>中文解说</h3><Voice line={source?top:undefined}/></div>
            {f.captions.slice(0,4).map(c=><div className="call" key={c.id}><b>{c.speaker==="A"?"战况":"分析"}</b>{c.text}</div>)}
            {!top&&<p>等待解说事件</p>}
          </article>
          <article className="kills"><div className="section-title"><h3>回合击杀</h3><small>KILL FEED</small></div>
          <Feed f={f}/>{!f.feed.length&&<p>{mock?"本回合暂无击杀":"等待权威击杀事件源"}</p>}</article>
        </div>
      </div>
      <article className="panel">
        <div className="section-title"><h3>自动导播</h3><span className="tag">{d.manual?"手动":"AUTO"}</span></div>
        <div className="pick">
          <small>推荐视角　/　NEXT CAM</small><h2>{best?.name??"—"}</h2>
          <div>{best?d.scores[best.id].reasons.join(" · "):"等待存活选手"}</div>
        </div>
        <div className="modes">{Object.entries(styles).map(([id,name])=>
          <button className={d.style===id?"chosen":""} key={id} onClick={()=>control("style",id)}>{name}</button>)}</div>
        <div className="section-title"><small>存活选手　/　评分</small>
          {mock&&<button disabled={!d.manual} onClick={()=>control("auto")}>恢复自动</button>}</div>
        {ranking.map(([id,item])=>{
          const p=lookup(id)!
          return <button key={id} className={"rank "+p.side+(d.current===id?" active":"")}
            title={item.reasons.join(" · ")} disabled={!mock} onClick={()=>control("focus",id)}>
            <span>{p.name}</span><div><i style={{width:Math.min(100,item.score/1.6)+"%"}}/></div><b>{item.score}</b>
          </button>
        })}
        <p>{mock?"点击存活选手可接管虚拟镜头。":"仅提供建议，不控制游戏客户端。"}</p>
      </article>
    </section>
  </>
}
