const api = globalThis.browser || globalThis.chrome;
const key = "sc-9ef147c78f594b6cb673ab4034d1aa49";
const endpoint = "http://127.0.0.1:18745/presence";
const known = new Map();
const scHosts = new Set(["soundcloud.com", "www.soundcloud.com"]);

async function sendHTTP(data) {
  try {
    const r = await fetch(endpoint, {
      method: "POST",
      headers: {"Content-Type":"application/json", "X-SavageCloud-Key":key},
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(2500)
    });
    return r.ok ? "OK (HTTP " + r.status + ")" : "HTTP error " + r.status;
  } catch (err) {
    return "Connection failed: " + err.message;
  }
}
let starting = null;
async function ensureHost() {
  if (!starting) {
    starting = api.runtime.sendNativeMessage("com.savagecloud.launcher", {action:"start"})
      .catch(err => ({ok:false,error:err.message}))
      .finally(() => {starting=null;});
  }
  return starting;
}
let instancePromise;
function getInstance() {
  if (!instancePromise) {
    instancePromise = (async () => {
      const {instanceId} = await api.storage.local.get("instanceId");
      if (instanceId && /^[0-9a-f-]{36}$/i.test(instanceId)) return instanceId;
      const id = crypto.randomUUID();
      await api.storage.local.set({instanceId:id});
      return id;
    })().catch(err => {instancePromise=null; throw err;});
  }
  return instancePromise;
}
async function post(data) {
  // Tab IDs are local to each browser/profile. Keep their leases independent.
  if (data.source !== "health") data = {...data, source: (await getInstance()) + ":" + data.source};
  const first = await sendHTTP(data);
  if (first.startsWith("OK")) return first;
  if (data.source === "health" || data.event === "close") return first;
  const host = await ensureHost();
  if (!host?.ok) return "Native launcher: " + (host?.error || "no response");
  return await sendHTTP(data);
}
function isSoundCloud(url) {
  try { return new URL(url).protocol === "https:" && scHosts.has(new URL(url).hostname); }
  catch (_) { return false; }
}
function mark(tab) {
  if (Number.isInteger(tab?.id) && tab.id >= 0) known.set(tab.id, {windowId:tab.windowId});
}
function close(tabId, reason) {
  known.delete(tabId);
  return post({source:String(tabId),event:"close",playing:false,diagnostic:reason});
}
let scanning = false;
async function scan() {
  if(scanning) return;
  scanning=true;
  try {
    // Discover ordinary SoundCloud tabs and installed-app tabs.
    const tabs=await api.tabs.query({});
    for(const tab of tabs) if(isSoundCloud(tab.url)) mark(tab);
    const visible=new Map(tabs.map(tab=>[tab.id,tab]));
    await Promise.all([...known].map(async ([id, info])=>{
      let tab=visible.get(id);
      if(!tab) {
        try {tab=await api.tabs.get(id);}
        catch (_) {await close(id,"tab closed");return;}
      }
      if(tab.url && !isSoundCloud(tab.url)) {
        await close(id,"tab navigated away");return;
      }
      const winId=tab.windowId ?? info.windowId;
      if(Number.isInteger(winId)&&winId>=0) {
        try {await api.windows.get(winId);}
        catch (_) {await close(id,"window closed");return;}
      }
      if(!known.has(id)) return;
      // A liveness lease does not overwrite playback state or pause timers.
      await post({source:String(id),event:"lease"});
    }));
  } catch (e) { console.warn("[SavageCloud] Window scan:",e.message); }
  finally {scanning=false;}
}
api.runtime.onMessage.addListener((msg,sender,respond)=>{
  if(msg?.kind==="health") {
    post({source:"health",playing:false,diagnostic:"popup test"}).then(respond);
    return true;
  }
  if(msg?.kind!=="savagecloud" || sender.frameId!==0 || !isSoundCloud(sender.url)) return;
  const track={...msg.track};
  const closing=track.diagnostic==="page closed";
  const id=sender.tab?.id;
  if(!closing) mark(sender.tab);
  if(track.playing===null) track.playing=Boolean(sender.tab?.audible&&track.title);
  const source=String(id??sender.documentId??"soundcloud");
  const data={...track,source};
  if(closing) {
    data.event="close";
    if(Number.isInteger(id)) known.delete(id);
  }
  (async()=>{
    const result=await post(data);
    await api.storage.local.set({status:{time:Date.now(),title:track.title,artist:track.artist,playing:track.playing,diagnostic:track.diagnostic,result}});
    respond({result});
  })().catch(err=>respond({result:String(err)}));
  return true;
});
api.tabs.onRemoved.addListener(id=>{
  if(known.has(id)) void close(id,"tab closed");
});
api.windows.onRemoved.addListener(windowId=>{
  for(const [id,info] of known) if(info.windowId===windowId) void close(id,"window closed");
});
api.tabs.onUpdated.addListener((id,change,tab)=>{
  if(change.url) {
    if(isSoundCloud(change.url)) mark(tab);
    else if(known.has(id)) void close(id,"tab navigated away");
  }
});
api.alarms.onAlarm.addListener(alarm=>{if(alarm.name==="savcloud-liveness") void scan();});
api.runtime.onStartup.addListener(()=>void scan());
api.runtime.onInstalled.addListener(()=>void scan());
void api.alarms.create("savcloud-liveness",{periodInMinutes:0.5});
void scan();
setInterval(()=>void scan(),1800);
