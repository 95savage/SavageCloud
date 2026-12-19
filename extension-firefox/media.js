// Read the page's native Media Session from its own JS world.
document.addEventListener("savagecloud:request", () => {
  try {
    const session = navigator.mediaSession;
    const m = session?.metadata;
    const info = {title:m?.title || "", artist:m?.artist || "", artwork: Array.from(m?.artwork || [], x => ({src:x.src})), playbackState:session?.playbackState || "none"};
    document.dispatchEvent(new CustomEvent("savagecloud:media", {detail:JSON.stringify(info)}));
  } catch (_) {}
});
