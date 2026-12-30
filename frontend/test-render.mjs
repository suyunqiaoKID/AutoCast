import {createServer} from "vite"
import {createElement} from "react"
import {renderToStaticMarkup} from "react-dom/server"
import assert from "node:assert/strict"
import {readFileSync} from "node:fs"

const f=JSON.parse(readFileSync(0,"utf-8"))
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
  console.log("PASS: React HUD + Studio, ten players, one kill, nine candidates and caption")
} finally {
  await vite.close()
}
