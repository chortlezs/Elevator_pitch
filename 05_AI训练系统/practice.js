(() => {
  "use strict";
  let active = null;
  const shapes = {
    mic:'<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3m-3 0h6"/>',
    cam:'<rect x="3" y="6" width="12" height="12" rx="3"/><path d="m15 10 6-3v10l-6-3"/>',
    gallery:'<path d="M5 5h13M3 8h13"/><rect x="5" y="11" width="16" height="10" rx="2"/><path d="m11 14 3 2-3 2z"/>',
    stop:'<rect x="6" y="6" width="12" height="12" rx="3" fill="currentColor"/>',
    close:'<path d="m6 6 12 12M18 6 6 18"/>'
  };
  const icon = key => '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'+shapes[key]+'</svg>';
  const css = `
    .cabin-island{position:fixed;z-index:80;top:max(12px,env(safe-area-inset-top));display:flex;flex-direction:column;align-items:center;left:50%;transform:translateX(-50%);width:max-content;max-width:min(510px,calc(100vw - 20px));font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#eff9f4;color-scheme:dark}
    .cabin-island *{box-sizing:border-box}
    .cabin-island [hidden]{display:none!important}
    .cabin-island button,.cabin-island select{font:inherit;color:inherit}
    .cabin-island .ci-bar,.cabin-island .ci-panel{background:#102522;border:1px solid #375650;box-shadow:0 10px 35px #102b2833}
    .cabin-island .ci-bar{order:-1;display:flex;align-items:center;gap:4px;padding:6px;border-radius:30px;width:max-content;margin:auto}
    .cabin-island button{cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:5px;background:transparent;border:0;min-height:36px;padding:5px 11px;border-radius:22px;margin:0;font-size:13px;font-weight:550}
    .cabin-island button:hover,.cabin-island button[aria-expanded=true]{background:#284740}
    .cabin-island button:focus-visible,.cabin-island select:focus-visible{outline:2px solid #91e9c8;outline-offset:2px}
    .cabin-island button:disabled{opacity:.45;cursor:default}
    .cabin-island svg{width:18px;height:18px;flex:none}
    .cabin-island .ci-stop{color:#ffd9d4;background:#643532}
    .cabin-island .ci-time{font-variant-numeric:tabular-nums;margin:0 5px;color:#9ee5c9}
    .cabin-island .ci-panel{width:min(430px,calc(100vw - 26px));max-height:62vh;overflow:auto;border-radius:19px;padding:14px 16px;margin:7px auto 0}
    .cabin-island .ci-head{display:flex;align-items:center;justify-content:space-between}
    .cabin-island .ci-note,.cabin-island .ci-status{color:#bfdbcf;font-size:12px}
    .cabin-island .ci-status:not(:empty){display:block;margin-top:6px;padding:7px 12px;background:#172e29;border-radius:10px}
    .cabin-island .ci-takes{display:grid;max-height:24vh;overflow:auto;gap:3px;margin-bottom:8px}.cabin-island .ci-takes button{justify-content:flex-start;border-radius:8px}.ci-takes button[aria-pressed=true]{background:#335347}.ci-takes small{margin-left:auto;color:#c2cdc4}.cabin-island .ci-choice{display:flex;align-items:center;gap:6px;margin:9px 0}
    .cabin-island select{min-width:0;width:100%;background:#203a34;border:1px solid #47655b;border-radius:8px;padding:6px}
    .cabin-island video,.cabin-island audio{width:100%;display:block;max-height:22vh;border-radius:9px}
    .cabin-island video{background:#07100d}
    .cabin-island video.ci-preview{transform:scaleX(-1)}
    @media(max-width:450px){.cabin-island{top:max(7px,env(safe-area-inset-top))}.cabin-island button{padding:4px 9px}}
  `;
  let database;
  function openDB(){
    if(!database) database = new Promise((resolve,reject)=>{
      const req=indexedDB.open("pitch-cabin-takes",1);
      req.onupgradeneeded=()=>req.result.createObjectStore("takes",{keyPath:"id"}).createIndex("doc","doc");
      req.onsuccess=()=>resolve(req.result);
      req.onerror=()=>{database=null;reject(req.error)};
    });
    return database;
  }
  async function read(doc){
    const db=await openDB();
    return new Promise((resolve,reject)=>{
      const req=db.transaction("takes").objectStore("takes").index("doc").getAll(doc);
      req.onsuccess=()=>resolve(req.result.sort((a,b)=>b.at-a.at));
      req.onerror=()=>reject(req.error);
    });
  }
  async function write(item){
    const db=await openDB();
    return new Promise((resolve,reject)=>{
      const tx=db.transaction("takes","readwrite");
      tx.oncomplete=resolve;tx.onabort=tx.onerror=()=>reject(tx.error);
      tx.objectStore("takes").put(item);
    });
  }
  const format=ms=>{const sec=Math.floor(ms/1000);return Math.floor(sec/60)+":"+String(sec%60).padStart(2,"0")};
  window.closeCabinIsland=()=>active?.();
  window.cabinIsland=(mount,{title,docKey}={},hooks={})=>{
    active?.();
    const host=typeof mount==="string"?document.querySelector(mount):mount;
    if(!host) return ()=>{};
    const doc=String(docKey||title||"practice"),el=document.createElement("aside");
    el.className="cabin-island";el.setAttribute("aria-label","悬浮排练台");
    el.innerHTML='<style>'+css+'</style><section class="ci-panel" data-gallery hidden><div data-list></div></section><section class="ci-panel" data-preview hidden><video class="ci-preview" muted playsinline autoplay></video></section><div class="ci-bar"><button type="button" data-mic>'+icon("mic")+'录音</button><button type="button" data-cam>'+icon("cam")+'录像</button><button type="button" class="ci-stop" data-stop hidden>'+icon("stop")+'结束</button><span class="ci-time" data-time hidden></span><button type="button" data-open aria-expanded="false">'+icon("gallery")+'回放</button></div><span data-status class="ci-status" role="status"></span>';
    host.append(el);
    const q=s=>el.querySelector(s),state=q("[data-status]"),panel=q("[data-gallery]"),open=q("[data-open]"),preview=q("[data-preview]"),mic=q("[data-mic]"),cam=q("[data-cam]"),end=q("[data-stop]"),time=q("[data-time]"),list=q("[data-list]");
    let dead=false,pending=0,stream,rec,clock,started,phase="idle",items=[],urls=[],selectedId,loadId=0,formal=false;
    function controls(mode){
      phase=mode;hooks.onState?.(mode,formal);const running=mode==="recording";
      mic.hidden=cam.hidden=running;mic.disabled=cam.disabled=mode!=="idle";
      end.hidden=time.hidden=!running;open.disabled=mode!=="idle";
    }
    function revoke(){urls.forEach(URL.revokeObjectURL);urls=[];list.replaceChildren()}
    function collapse(){loadId++;panel.hidden=true;open.setAttribute("aria-expanded","false");revoke()}
    function gallery(){
      revoke();
      if(!items.length){list.textContent="暂无录制";return}
      const takes=document.createElement("div"),surface=document.createElement("div");
      takes.className="ci-takes";
      list.append(takes,surface);
      function playTake(item,autoplay){
        selectedId=item.id;
        const old=surface.firstElementChild;if(old)old.pause();
        surface.replaceChildren();urls.forEach(URL.revokeObjectURL);urls=[];
        const player=document.createElement(item.video?"video":"audio");
        player.controls=true;player.playsInline=true;player.preload="metadata";
        player.src=URL.createObjectURL(item.blob);urls.push(player.src);surface.append(player);
        for(const row of takes.children)row.setAttribute("aria-pressed",String(row.dataset.take===item.id));
        if(autoplay)player.play().catch(()=>{});
      }
      items.forEach((item,i)=>{
        const row=document.createElement("button");row.type="button";row.dataset.take=item.id;
        const name=(item.kind==="performance"?"正式录制":item.video?"录像":"录音")+" "+(items.length-i);
        const when=new Date(item.at).toLocaleString("zh-CN",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
        row.innerHTML=icon(item.video?"cam":"mic");
        const label=document.createElement("strong"),stamp=document.createElement("small");
        label.textContent=name;stamp.textContent=when+"　"+format(item.ms);row.append(label,stamp);
        row.onclick=()=>playTake(item,true);takes.append(row);
      });
      playTake(items.find(x=>x.id===selectedId)||items[0],false);
    }
    async function expand(){
      panel.hidden=false;open.setAttribute("aria-expanded","true");const id=++loadId;
      try{const data=await read(doc);if(dead||id!==loadId)return;items=data;gallery()}
      catch{if(!dead)state.textContent="浏览器未允许读取本机录制记录。"}
    }
    function release(){clearInterval(clock);preview.hidden=true;preview.firstElementChild.srcObject=null;stream?.getTracks().forEach(t=>t.stop());stream=null}
    function stop(){
      pending++;
      if(rec?.state==="recording"){controls("saving");state.textContent="正在保存…";rec.stop();clearInterval(clock)}
      else if(phase==="permission"){release();controls("idle");state.textContent=""}
    }
    function hidden(){return document.hidden||!el.isConnected||!host.getClientRects().length}
    async function start(video,isFormal=false){
      if(phase!=="idle")return;formal=isFormal;collapse();const ticket=++pending;controls("permission");state.textContent="等待设备授权…";
      try{
        const input=await navigator.mediaDevices.getUserMedia({audio:true,video});
        if(dead||ticket!==pending||hidden()){input.getTracks().forEach(t=>t.stop());if(!dead&&ticket===pending){controls("idle");state.textContent=""}return}
        stream=input;if(typeof MediaRecorder==="undefined")throw Error("MediaRecorder unavailable");const preferred=(video?["video/webm;codecs=vp8,opus","video/webm","video/mp4"]:["audio/webm;codecs=opus","audio/mp4"]).find(type=>MediaRecorder.isTypeSupported(type));const recorder=new MediaRecorder(input,preferred?{mimeType:preferred}:{});rec=recorder;let parts=[];recorder.onerror=()=>{if(!dead){state.textContent="录制发生错误，请重试。";hooks.onError?.(state.textContent)}if(recorder.state==="recording")stop();else{release();controls("idle")}};
        recorder.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};
        recorder.onstop=async()=>{
          const ms=performance.now()-started,wasFormal=formal;release();let item,saved=false;
          try{
            if(!parts.length)throw Error();item={id:crypto.randomUUID(),doc,at:Date.now(),ms,video,kind:wasFormal?"performance":"practice",blob:new Blob(parts,{type:recorder.mimeType})};
            await write(item);saved=true;
            if(!dead){selectedId=item.id;items=await read(doc).catch(()=>[item,...items]);if(!dead){hooks.onTakes?.(items);state.textContent="已保存"}}
          }catch{if(!dead)state.textContent="保存失败，请检查浏览器本地存储空间。"}
          finally{rec=null;if(!dead){controls("idle");hooks.onEnd?.({formal:wasFormal,item,saved})}formal=false}
        };
        started=performance.now();recorder.start();controls("recording");hooks.onStart?.({formal,video});state.textContent="";time.textContent="0:00";clock=setInterval(()=>time.textContent=format(performance.now()-started),300);
        if(video){preview.hidden=false;preview.firstElementChild.srcObject=input;preview.firstElementChild.play().catch(()=>{})}
      }catch(err){release();if(!dead&&ticket===pending){controls("idle");state.textContent=err.name==="NotAllowedError"?"设备权限未开启，可在浏览器中允许后再试。":"未能启用录制，请检查麦克风、摄像头及浏览器权限。";hooks.onError?.(state.textContent)}}
    }
    mic.onclick=()=>start(false);cam.onclick=()=>start(true);end.onclick=stop;open.onclick=()=>panel.hidden?expand():collapse();
    const visibility=()=>{if(hidden()&&(phase==="permission"||phase==="recording"))stop()};
    const observer=new MutationObserver(visibility);for(let node=host;node;node=node.parentElement)observer.observe(node,{attributes:true,attributeFilter:["hidden","style","class"],childList:true});
    document.addEventListener("visibilitychange",visibility);window.addEventListener("pagehide",stop);
    function teardown(){if(dead)return;dead=true;stop();release();revoke();observer.disconnect();document.removeEventListener("visibilitychange",visibility);window.removeEventListener("pagehide",stop);el.remove();if(active===teardown)active=null}
    read(doc).then(data=>{if(!dead){items=data;hooks.onTakes?.(data)}}).catch(()=>{});
    teardown.startFormal=()=>start(false,true);teardown.stopRecording=stop;
    active=teardown;return teardown;
  };
})();


