function score(sender, receivers) {
  const rows = s => s.trim().split(/\r?\n/).map(l => l.trim().split(","));
  const key = r => r[2]+"/"+r[3];
  const events = new Map(), copies = new Set(), modes = new Set(), ids = new Set();
  for (const r of rows(sender)) {
    if (r[0] === "COPY" && r[6] === "queued") copies.add(key(r));
    if (r[0] !== "EVENT" || r.length !== 6 || !(+r[5] > 0)) continue;
    if (events.has(key(r))) throw Error("Duplicate event ID. Start a new run.");
    events.set(key(r), new Set()); modes.add(r[4]); ids.add(r[2]);
  }
  if (modes.size !== 1 || ids.size !== 1 || !receivers.length)
    throw Error("Use one sender, one mode and at least one listener.");
  const total = events.size, pct = (n,d) => +(100*n/d).toFixed(2);
  const perCar = receivers.map((s,i) => {
    let hits = 0;
    for (const r of rows(s)) {
      if(r[0] !== "RX" || r[5] !== "accepted" || r[6] !== "NOW") continue;
      const got = events.get(key(r));
      if (got && !got.has(i)) {got.add(i); hits++;}
    }
    return {listener:i+1, hits, pct:pct(hits,total)};
  });
  const got = perCar.reduce((a,b) => a+b.hits,0);
  const all = [...events.values()].filter(x=>x.size === receivers.length).length;
  return {profile:[...modes][0],events:total,
    queuedEvents:[...events.keys()].filter(k=>copies.has(k)).length,
    delivered:got, possible:total*receivers.length,
    deliveryPct:pct(got,total*receivers.length),
    everyListenerPct:pct(all,total), perCar};
}
const fs = require("node:fs");
const files=process.argv.slice(2);
const paths=files.map(p=>fs.realpathSync(p));
if(paths.length<2||new Set(paths).size!==paths.length)
  throw Error("Use distinct sender and receiver log files.");
const [tx,...rx]=paths.map(p=>fs.readFileSync(p,"utf8"));
console.log(JSON.stringify(score(tx,rx),null,2));