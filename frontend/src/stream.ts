import { useEffect, useState } from "react"

export type Side = "CT" | "T"
export type Player = {
  id:string; name:string; side:Side; hp:number|null; armor:number|null
  weapon:string|null; money:number|null; kills:number|null; deaths:number|null
  assists:number|null; round_kills:number|null
}
export type Call = {id:string; speaker:"A"|"B"; kind:string; priority:number; text:string}
export type Command = (action:string,value?:string,speaker?:"A"|"B")=>Promise<boolean>
type Kill = {id:string; killer:string; victim:string; side:Side; weapon:string; count:number}
export type Frame = {
  observer?: {complete:boolean}
  summary?: import("./Report").Summary
  deepseek?: {model:string; calls:number; limit:number; aired:number; dropped:number
    pending:boolean; error:string|null; latency:number|null; tokens:number; metered:number}
  match:string; seq:number; mode:"mock"|"live"; map:string; round:number; phase:string
  bomb:string; seconds:number|null; paused:boolean; delay:number
  teams:Record<Side,{name:string;score:number|null}>; players:Player[]
  feed:Kill[]; captions:Call[]
  commentary:{muted:boolean; queued:number; dropped:number; interruptions:number; history:Call[]}
  director:{
    best:string|null; target:string|null; current:string|null; manual:string|null
    scores:Record<string,{score:number; reasons:string[]}>; reason:string; style:string
  }
}

export function useStream(hud:boolean, key:string) {
  const [frame,setFrame] = useState<Frame>()
  const [status,setStatus] = useState("连接中")
  const [source,setSource] = useState(false)
  const [attempt,retry] = useState(0)
  useEffect(()=>{
    let stopped=false, timer:number, socket:WebSocket, failures=0
    const health = () => fetch("/api/health").then(r=>r.json()).then(data=>{
      if (!stopped) setSource(data.source)
    }).catch(()=>setSource(false))
    const connect = () => {
      socket = new WebSocket((location.protocol==="https:"?"wss://":"ws://")+location.host+"/ws/"+(hud?"hud":"studio"))
      socket.onopen = () => {socket.send(key);setStatus("等待比赛数据")}
      socket.onmessage = e => {
        if(stopped) return
        const data=JSON.parse(e.data)
        if(data.heartbeat) return
        failures=0
        setStatus("已连接")
        setFrame(data)
      }
      socket.onclose = e => {
        if(stopped) return
        setFrame(undefined)
        if(e.code===4401){setStatus("需要有效令牌");return}
        setStatus("连接断开，正在重试")
        timer=window.setTimeout(connect,Math.min(10000,500*2**failures++))
      }
    }
    health()
    const pulse=window.setInterval(health,5000)
    connect()
    return ()=>{stopped=true;clearInterval(pulse);clearTimeout(timer);socket.close()}
  },[key,hud,attempt])
  return {frame,status,source,reconnect:()=>retry(n=>n+1)}
}

export async function send(key:string, action:string, value?:string, speaker?:"A"|"B"){
  const body = {action,...(action==="say"?{text:value,speaker}:action==="style"?{style:value}:{target:value})}
  const response=await fetch("/api/control",{method:"POST",headers:{
    "Content-Type":"application/json","Authorization":"Bearer "+key
  },body:JSON.stringify(body)})
  if (!response.ok) throw Error(response.status===401?"请输入后端设置的管理令牌":"操作未执行，请检查目标和比赛模式")
}
