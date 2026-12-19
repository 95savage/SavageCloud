(() => {
  const api = globalThis.browser || globalThis.chrome;
  const $ = (s,root=document) => root?.querySelector(s);
  const label = x => (x?.getAttribute("title") || x?.getAttribute("aria-label") || x?.textContent || "").trim();
  let pageMedia = {};
  document.addEventListener("savagecloud:media", e => {
    try {pageMedia=JSON.parse(e.detail);} catch (_) {}
  });
  const clock = s => {
    const node=$(s);
    const match=node?.textContent?.match(/\d+(?::\d{2}){1,2}/);
    return match ? match[0].split(":").reduce((n,x)=>n*60+Number(x),0) : null;
  };
  function artwork(badge, meta) {
    const el=$(".sc-artwork, .image__full, img",badge);
    const bg=el ? getComputedStyle(el).backgroundImage : "";
    const raw=bg.match(/url\(["']?(.*?)["']?\)/)?.[1] || el?.currentSrc || el?.src || [...(meta?.artwork || [])].reverse()[0]?.src || "";
    try {
      const u=new URL(raw,location.href);
      if (!raw || u.protocol!=="https:") return "";
      if (u.hostname.endsWith(".sndcdn.com")) u.pathname=u.pathname.replace(/-(?:tiny|small|large|badge|crop|t\d+x\d+)(?=\.[^.]+$)/,"-t500x500");
      return u.href;
    } catch (_) {return "";}
  }
  let previous = null;
  function collect() {
    document.dispatchEvent(new Event("savagecloud:request"));
    const badge=$(".playbackSoundBadge");
    const titleLink=$(".playbackSoundBadge__titleLink");
    const artistLink=$(".playbackSoundBadge__lightLink");
    const button=$(".playControls__play, .playControls .playControl, .playControl, .playControls__playPause");
    const media=navigator.mediaSession;
    const meta=pageMedia.title ? pageMedia : media?.metadata || {};
    const audio=[...document.querySelectorAll("audio,video")].find(a=>!a.paused&&!a.ended);
    const title=label(titleLink) || meta.title || "";
    const artist=label(artistLink) || meta.artist || "";
    const bLabel=label(button);
    let playing = null;
    let reason = "unknown";
    let position=clock(".playbackTimeline__timePassed");
    let duration=clock(".playbackTimeline__duration");
    if (audio) {
      playing=true; reason="HTML audio";
      if (position===null && Number.isFinite(audio.currentTime)) position=audio.currentTime;
      if (duration===null && Number.isFinite(audio.duration)) duration=audio.duration;
    } else if (button?.matches(".playing,.sc-button-pause,[aria-pressed='true']") || button?.querySelector(".playing,.sc-button-pause") || /^(pause|пауза|приостановить)(\b|$)/i.test(bLabel)) {
      playing=true; reason="player button";
    } else if (button?.matches(".paused,.sc-button-play") || /^(play|воспроизвести)(\b|$)/i.test(bLabel)) {
      playing=false; reason="player button paused";
    } else if ((pageMedia.playbackState || media?.playbackState)==="playing") {
      playing=true; reason="Media Session";
    } else if ((pageMedia.playbackState || media?.playbackState)==="paused") {
      playing=false; reason="Media Session paused";
    } else if (previous && previous.title===title && position!==null && previous.position!==null && position>previous.position) {
      playing=true; reason="timeline movement";
    }
    previous={title,position};
    if (!title) playing=false;
    return {title,artist,playing,artwork:artwork(badge,meta),url:titleLink?.href||"",artist_url:artistLink?.href||"",position,duration,
      diagnostic:reason+"; badge="+Boolean(badge)+"; button="+Boolean(button)+"; title="+Boolean(title)};
  }
  function send(off=false) {
    let track;
    try {track=off?{playing:false,diagnostic:"page closed"}:collect();}
    catch(e){track={playing:false,diagnostic:"reader error: "+e.message};}
    api.runtime.sendMessage({kind:"savagecloud",track}).then(r=>{
      if(r?.result&&!r.result.startsWith("OK")) console.warn("[SavageCloud]",r.result);
    }).catch(e=>console.warn("[SavageCloud]",e.message));
  }
  send();
  setInterval(()=>send(),1500);
  document.addEventListener("visibilitychange",()=>send());
  window.addEventListener("pagehide",()=>send(true));
  window.addEventListener("pageshow",()=>send());
})();
