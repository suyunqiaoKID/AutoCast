export type Round = {
  number:number
  winner:string
  opening:string|null
  side:"CT"|"T"
  best:{player:string;count:number;team:string}|null
}
export type Summary = {
  method:"local"|"pending"|"rules"|"fallback"; tokens:number|null
  facts:string[]; selected:number; converted:number
  rounds:Round[]; highlights:Round[]
  players:{name:string;team:string;kills:number;deaths:number;opening:number;multi:number}[]
}

const method = {local:"本地模型选题",pending:"本地模型选题中",rules:"规则复盘",fallback:"模型不可用，已用规则复盘"}

export function Report({summary:s}:{summary:Summary}){
  return <article className="report">
    <div className="section-title"><h3>模拟赛复盘</h3>
      <small>{method[s.method]}{s.tokens!==null?" · "+s.tokens+" tokens":""}</small>
    </div>
    <div className="review-grid">
      <div>
        <strong>{s.facts[s.selected]}</strong>
        <p>首杀方赢下 {s.converted} / {s.rounds.length} 回合</p>
        <div className="results" aria-label="逐回合获胜阵营">
          {s.rounds.map(r=><span key={r.number} className={r.side}
            title={"第 "+r.number+" 回合 · "+r.winner+"（"+r.side+"）获胜 · 首杀方 "+(r.opening??"未知")}>{r.number}</span>)}
        </div>
        <p>蓝色为 CT 获胜，橙色为 T 获胜。悬停查看队名。</p>
        <h4>单回合多杀精选</h4>
        {s.highlights.map(r=><div key={r.number} className="highlight">
          <small>R{r.number}</small><span>{r.best?.player}</span>
          <b>{r.best?.count===5?"ACE":r.best?.count+" 杀"}</b>
          <small>{r.best?.team===r.winner?"胜局":"败局"}</small>
        </div>)}
      </div>
      <div className="table-wrap"><table>
        <thead><tr><th>选手</th><th>队伍</th><th>击杀</th><th>死亡</th><th>首杀</th><th>多杀局</th></tr></thead>
        <tbody>{s.players.map(p=><tr key={p.name}><td>{p.name}</td><td>{p.team}</td>
          <td>{p.kills}</td><td>{p.deaths}</td><td>{p.opening}</td><td>{p.multi}</td></tr>)}</tbody>
      </table></div>
    </div>
  </article>
}
