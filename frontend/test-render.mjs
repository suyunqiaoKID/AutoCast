import {createServer} from "vite"
import {createElement} from "react"
import {renderToStaticMarkup} from "react-dom/server"
import assert from "node:assert/strict"
import {readFileSync} from "node:fs"

const {frame:f,summary}=JSON.parse(readFileSync(0,"utf-8"))
const vite=await createServer({server:{middlewareMode:true,hmr:false},appType:"custom"})
try {
  const {Hud}=await vite.ssrLoadModule("/src/Hud.tsx")
  const html=renderToStaticMarkup(createElement(Hud,{f,online:true}))
  assert.equal(html.match(/class="slot /g).length,10)
  for(const item of [...f.players.map(p=>p.name),f.captions[0].text,f.feed[0].killer,
      f.feed[0].victim,"SPEEDY TURTLE","NIGHTFALL","MOCK"]) assert.ok(html.includes(item),item)
  const {Studio}=await vite.ssrLoadModule("/src/Studio.tsx")
  const studio=renderToStaticMarkup(createElement(Studio,{f,control:()=>{},source:true}))
  assert.equal(studio.match(/class="rank /g).length,9)
  for(const item of [f.director.reason, ...f.director.scores[f.director.best].reasons,
                     "中文解说","暂停模拟","打开 HUD"]) assert.ok(studio.includes(item),item)
  for(const item of ["全局静默","声音设置","模拟插播内容","待播 0","当前字幕"]) {
    assert.ok(studio.includes(item),item)
  }
  const generated = {...f,captions:[{id:"example",kind:"dialogue",speaker:"B",text:"这分还早呢。"}],
    deepseek:{model:"deepseek-flash",calls:1,limit:64,aired:1,dropped:0,latency:432,tokens:123,metered:1}}
  const aiStudio = renderToStaticMarkup(createElement(Studio,{f:generated,control:()=>{},source:true}))
  const aiHud = renderToStaticMarkup(createElement(Hud,{f:generated,online:true}))
  for(const item of ["DeepSeek","deepseek-flash","123 tokens","432 ms"]) assert.ok(aiStudio.includes(item))
  assert.ok(aiHud.includes("分析 · AI") && aiHud.includes("这分还早呢。"))
  const live = {...f,mode:"live",captions:[]}
  const idleHud = renderToStaticMarkup(createElement(Hud,{f:live,online:true}))
  const observer = {...live,observer:{complete:true}}
  const connected = renderToStaticMarkup(createElement(Studio,{f:observer,control:()=>{},source:true}))
  assert.ok(connected.includes("观战数据完整"))
  const liveStudio = renderToStaticMarkup(createElement(Studio,{f:live,control:()=>{},source:true}))
  assert.ok(!idleHud.includes(f.captions[0].text))
  assert.ok(!liveStudio.includes("模拟插播内容"))
  assert.ok(liveStudio.includes("本回合记录"))

  const {Report}=await vite.ssrLoadModule("/src/Report.tsx")
  const result = renderToStaticMarkup(createElement(Report,{summary}))
  assert.equal(result.match(/<tbody>.*?<\/tbody>/s)[0].match(/<tr>/g).length,10)
  assert.equal(result.match(/title="第 /g).length,21)
  assert.ok(result.includes(summary.facts[summary.selected]))
  assert.ok(result.includes("ACE"))
  console.log("PASS: match report renders all rounds, player stats and confirmed highlights")
  const {LocalSpeech}=await vite.ssrLoadModule("/src/speech.ts")
  const played=[]
  const synth={
    getVoices:()=>[
      {lang:"zh-CN",localService:false,voiceURI:"cloud"},
      {lang:"en-US",localService:true,voiceURI:"english"},
      {lang:"zh-CN",localService:true,voiceURI:"one"},
      {lang:"zh-TW",localService:true,voiceURI:"two"}
    ],
    speak:u=>played.push(u),
    cancel:()=>played.push("cancel")
  }
  const player=new LocalSpeech(synth,text=>({text}))
  const opts={rate:1,volume:.6,A:"",B:""}
  player.play(f.captions[0],opts,assert.fail)
  player.play(f.captions[0],opts,assert.fail)
  assert.equal(played.length,1)
  assert.equal(played[0].voice.voiceURI,"one")
  assert.equal(played[0].volume,.6)
  assert.equal(played[0].rate,1.2)
  player.play({id:"next",speaker:"B",text:"模拟解说"},opts,assert.fail)
  assert.equal(played[1],"cancel")
  assert.equal(played[2].voice.voiceURI,"two")
  played[0].onerror()
  player.stop()
  player.stop()
  assert.equal(played[3],"cancel")
  assert.equal(played.length,4)
  console.log("PASS: local voice filter, options, interruption, dedupe and Live isolation")
  console.log("PASS: React HUD + Studio, ten players, one kill, nine candidates and caption")
} finally {
  await vite.close()
}
