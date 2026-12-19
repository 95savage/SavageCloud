const api = globalThis.browser || globalThis.chrome;
async function refresh() {
  const {status}=await api.storage.local.get("status");
  if (!status) return;
  const seconds=Math.round((Date.now()-status.time)/1000);
  document.getElementById("status").textContent =
    "Последние данные: "+seconds+" сек. назад\nПересылка: "+status.result+"\nТрек: "+(status.title||"—")+"\nИсполнитель: "+(status.artist||"—")+"\nВоспроизведение: "+status.playing+"\n"+(status.diagnostic||"");
}
document.getElementById("test").onclick=async()=>{
  const result=document.getElementById("result");
  result.textContent="Проверка...";
  try {result.textContent=await api.runtime.sendMessage({kind:"health"})||"Нет ответа";}
  catch(e){result.textContent=e.message;}
};
refresh();setInterval(refresh,1000);
