import type { Frame, Player, Side } from "./stream"

export function Crest({night=false}:{night?:boolean}){
  return <svg aria-hidden="true" viewBox="0 0 64 64" fill="currentColor">
    {night?<path d="M32 2 57 14 51 41 32 61 13 41 7 14ZM32 11 16 18 20 36 32 49 44 36 48 18ZM20 20 30 22 40 33 43 20 42 36 34 42 24 30 24 36Z" fillRule="evenodd"/>:
    <path d="M25 7 32 3 39 7 37 14 27 14ZM22 14 26 19 17 32 4 25 4 16 14 20ZM42 14 50 20 60 16 60 25 47 32 38 19ZM29 18 35 18 44 32 38 44 26 44 20 32ZM17 36 23 46 14 55 10 48ZM47 36 54 48 50 55 41 46ZM24 49 40 49 32 61Z"/>}
  </svg>
}

export const phases:Record<string,string> = {
  bomb:"C4 已安装",defuse:"正在拆包",timeout_ct:"防守暂停",timeout_t:"进攻暂停",
  warmup:"热身",freezetime:"准备阶段",live:"回合进行中",over:"回合结束",
  halftime:"半场换边",gameover:"比赛结束",intermission:"中场休息",paused:"暂停",waiting:"等待观战"
}
const val = (n:number|null)=> n??"–"
const clock = (sec:number|null)=>sec===null?"--:--":Math.floor(sec/60)+":"+String(sec%60).padStart(2,"0")
export function Score({f}:{f:Frame}){
  function team(side:Side){
    const roster = f.players.filter(p=>p.side===side)
    const alive = f.mode==="live" && (!f.observer?.complete || roster.some(p=>p.hp===null))
      ? "–" : roster.filter(p=>!!p.hp).length
    const team=f.teams[side]
    return <div className={"team "+side}>
      {f.mode==="mock"&&<Crest night={team.name==="NIGHTFALL"}/>}
      <div><strong>{team.name}</strong><small>{side}　{alive} ALIVE</small></div>
      <b>{val(team.score)}</b>
    </div>
  }
  return <div className="score">
    {team("CT")}
    <div className={"clock "+(f.bomb==="planted"?"danger":"")}>
      <small>ROUND {f.round||"–"}</small>
      <b>{clock(f.seconds)}</b>
      <span>{f.bomb==="defusing"?"正在拆包":f.bomb==="planted"?"C4 已安装":f.bomb==="defused"?"C4 已拆除":f.paused?"模拟已暂停":phases[f.phase]??f.phase}</span>
    </div>
    {team("T")}
  </div>
}

function Avatar({p}:{p:Player}){
  return <b className="avatar">{p.name.slice(0,2).toUpperCase()}</b>
}

export function Roster({f,side}:{f:Frame;side:Side}){
  return <div className={"roster "+side}>
    {f.players.filter(p=>p.side===side).map(p=>
      <div key={p.id} className={"slot "+(p.hp===0?"dead ":"")+(p.id===f.director.current?"onair":"")}>
        <Avatar p={p}/>
        <div className="detail">
          <div><strong>{p.name}</strong><b>{p.hp===0?"OUT":val(p.hp)}</b></div>
          <div className="hp"><i style={{width:(p.hp??0)+"%"}}/></div>
          <div className="equipment"><span>{p.weapon?.toUpperCase()??"–"}</span><span>AC {val(p.armor)}</span><span>${val(p.money)}</span></div>
        </div>
        <div className="kda"><small>K / D / A</small>{val(p.kills)} / {val(p.deaths)} / {val(p.assists)}</div>
      </div>)}
  </div>
}

export function Feed({f}:{f:Frame}){
  return <div className="feed">{f.feed.map(k=>
    <div key={k.id} className={k.side}><b>{k.killer}</b><small>{k.weapon}</small>
      <span>{k.victim}</span>{k.count>1&&<em>{k.count===5?"ACE":k.count+"K"}</em>}
    </div>)}</div>
}

export function Hud({f,online}:{f:Frame;online:boolean}){
  const p=f.players.find(p=>p.id===f.director.current)
  const line=f.captions[0]
  return <main className="hud">
    <div className="map">{f.mode==="mock"?"MOCK　/　BO1":"OBSERVER"}　/　{f.map.replace("de_","").toUpperCase()} {!online&&" · 信号中断"}</div>
    <Score f={f}/><Feed f={f}/>
    <Roster f={f} side="CT"/><Roster f={f} side="T"/>
    {p&&<div className={"pov "+p.side}><Avatar p={p}/><div><small>{p.side}　/　{p.weapon??"–"}</small><strong>{p.name}</strong></div>
      <div><small>HP / AC</small>{val(p.hp)} / {val(p.armor)}</div>
      <div><small>K / D</small>{val(p.kills)} / {val(p.deaths)}</div>
      <div><small>本回合击杀</small>{val(p.round_kills)}</div>
    </div>}
    {line&&online&&<div className="subtitle"><b>{line.kind==="manual"?"模拟插播":line.speaker==="A"?"战况":"分析"}{line.kind==="dialogue"&&" · AI"}</b>{line.text}</div>}
  </main>
}
