import { useState } from "react"
import { createRoot } from "react-dom/client"
import { Crest, Hud } from "./Hud"
import { send, useStream } from "./stream"
import { Studio } from "./Studio"
import "./style.css"

const isHud = location.pathname==="/hud" || new URLSearchParams(location.search).has("hud")
function App(){
  const [key,setKey] = useState("")
  const [draft,setDraft] = useState("")
  const [error,setError] = useState("")
  const {frame,status,source,reconnect}=useStream(isHud,key)
  const control=async(action:string,value?:string,speaker?:"A"|"B")=>{
    try{await send(key,action,value,speaker);setError("");return true}
    catch(e){setError((e as Error).message);return false}
  }
  const login=<form onSubmit={e=>{e.preventDefault();setKey(draft);setError("");reconnect()}}>
    <input aria-label="访问令牌" type="password" autoComplete="off" placeholder={isHud?"HUD 令牌":"管理令牌（非 API Key）"} value={draft} onChange={e=>setDraft(e.target.value)}/>
    <button>连接</button>
  </form>
  if(isHud) return frame?<Hud f={frame} online={source}/>:<div className="waiting">{status}{status==="需要有效令牌"&&login}</div>
  return <main className="studio">
    <header><Crest/><h1>Auto<span>Caster</span></h1><small>转播控制台</small>
      <div className="right"><span className={frame&&source?"led":"led off"}/>{frame&&!source?"数据源离线":status}</div>
      {login}
    </header>
    {error&&<div role="alert">{error}</div>}
    {frame?<Studio f={frame} control={control} source={source}/>:<p className="empty">{status} · 请确认已连接后端。Live 需输入终端的管理令牌，并在 CS2 观战席等待 GSI 数据</p>}
  </main>
}

createRoot(document.getElementById("root")!).render(<App/>)
