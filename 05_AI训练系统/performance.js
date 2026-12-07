(()=>{
"use strict";
const esc=t=>String(t??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const mic='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3m-3 0h6"/></svg>';
function guest(i){
 const coats=['#748f78','#ad7d60','#788b98','#b5a077','#9b8392','#537a6f'],skin=['#e2b58c','#f0d0aa','#b98260','#d5a17c'];
 return '<svg class="cf-guest" viewBox="0 0 130 170" aria-hidden="true" style="--delay:'+i*.21+'s"><ellipse cx="65" cy="163" rx="53" ry="6" fill="#0b1b1866"/><path d="M18 168v-39q0-25 47-25t47 25v39" fill="'+coats[i%coats.length]+'"/><path d="m53 108 12 15 12-15" fill="#eee1c1"/><path d="M54 89h22v23q-11 10-22 0" fill="'+skin[i%skin.length]+'"/><path d="M36 56q-2-32 30-32 31 0 31 34l-7 34H40" fill="'+(i%2?'#73553e':'#443e30')+'"/><ellipse cx="65" cy="67" rx="27" ry="32" fill="'+skin[i%skin.length]+'"/><path d="M38 56q-2-30 29-30 25 0 29 28L81 42q-20 9-40 4" fill="'+(i%2?'#73553e':'#443e30')+'"/><g fill="#3e382c"><ellipse cx="55" cy="66" rx="2.4" ry="3.1"/><ellipse cx="76" cy="66" rx="2.4" ry="3.1"/></g><path d="M57 81q8 6 16 0" stroke="#955d48" fill="none" stroke-width="2" stroke-linecap="round"/><path class="cf-hand cf-left-hand" d="M42 143q-8-13 6-24" fill="none" stroke="'+skin[i%skin.length]+'" stroke-width="10" stroke-linecap="round"/><path class="cf-hand cf-right-hand" d="M88 143q8-13-6-24" fill="none" stroke="'+skin[i%skin.length]+'" stroke-width="10" stroke-linecap="round"/><path d="M21 168v-24q44-13 88 0v24" fill="#5f4937"/><path d="M25 146q40-10 80 0" stroke="#a57b50" fill="none" stroke-width="3"/></svg>';
}
window.cabinPerformance=(container,paper,session)=>{
 let recorder=null,scene=null,clock=null,timers=[],dead=false,started=0,mode='idle',previous=null;
 const toggle=document.createElement('button');toggle.type='button';toggle.className='cf-mic';toggle.setAttribute('role','switch');toggle.setAttribute('aria-checked','false');toggle.setAttribute('aria-label','开始正式录制');
 toggle.innerHTML=mic+'<span class="cf-switch"><i></i></span><span class="cf-mic-label">正式录制</span>';container.append(toggle);
 const status=document.createElement('span');status.className='cf-device-status';status.setAttribute('role','status');container.append(status);
 function stopClock(){clearInterval(clock);timers.forEach(clearTimeout);timers=[]}
 function leave(){stopClock();scene?.remove();scene=null;container.dataset.mode='paper';mode='idle';toggle.setAttribute('aria-checked','false');toggle.setAttribute('aria-label','开始正式录制');toggle.querySelector('.cf-mic-label').textContent='正式录制';toggle.disabled=false;previous?.focus?.()}
 function progress(){
  if(!scene)return;const seconds=(performance.now()-started)/1000;
  scene.querySelector('[data-clock]').textContent=Math.floor(seconds/60)+':'+String(Math.floor(seconds%60)).padStart(2,'0');
  const lines=paper.getLines();let index=0,offset=0;
  for(let i=0;i<lines.length;i++){const duration=/[\p{Script=Han}]/u.test(lines[i])?lines[i].length/4:lines[i].split(/\s+/).length/2.4;if(seconds<offset+duration){index=i;break}offset+=duration;index=i}
  const active=scene.querySelector('[data-line="'+index+'"]');
  scene.querySelectorAll('[data-line]').forEach(el=>el.classList.toggle('is-current',el===active));
  if(active){const viewport=scene.querySelector('.cf-teletext');viewport.scrollTo({top:Math.max(0,active.offsetTop-viewport.offsetTop-viewport.clientHeight*.24),behavior:'smooth'})}
 }
 function enter(){
  previous=document.activeElement;status.textContent='';container.dataset.mode='perform';mode='recording';started=performance.now();
  scene=document.createElement('section');scene.className='cf-room';scene.setAttribute('aria-label','观众视角录制');scene.tabIndex=-1;
  scene.innerHTML='<div class="cf-lamp" aria-hidden="true"></div><div class="cf-room-window hut-window" aria-hidden="true"><i></i><b></b></div><div class="cf-floor" aria-hidden="true"></div><div class="cf-audience cf-back">'+[0,1,2,3,4,5].map(guest).join('')+'</div><div class="cf-audience cf-front">'+[6,7,8,9].map(guest).join('')+'</div><div class="cf-record-state"><i></i><span>录制中</span><time data-clock>0:00</time></div><section class="cf-teleprompter" aria-label="提词器"><div class="cf-teletext">'+paper.getLines().map((t,i)=>'<p data-line="'+i+'">'+esc(t)+'</p>').join('')+'</div><button type="button" data-scroll aria-pressed="true">暂停滚动</button></section>';
  container.append(scene);toggle.setAttribute('aria-checked','true');toggle.setAttribute('aria-label','结束正式录制');toggle.querySelector('.cf-mic-label').textContent='结束录制';toggle.disabled=false;scene.focus({preventScroll:true});window.scrollTo({top:0,behavior:'instant'});
  let auto=true;progress();clock=setInterval(()=>{if(auto)progress();else{const sec=Math.floor((performance.now()-started)/1000);scene.querySelector('[data-clock]').textContent=Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0')}},700);
  scene.querySelector('[data-scroll]').onclick=e=>{auto=!auto;e.currentTarget.textContent=auto?'暂停滚动':'继续滚动';e.currentTarget.setAttribute('aria-pressed',String(auto))};
 }
 function finish(item,saved){
  if(!scene)return;stopClock();mode='feedback';toggle.disabled=true;toggle.setAttribute('aria-checked','false');toggle.querySelector('.cf-mic-label').textContent='正式录制';
  scene.querySelector('.cf-record-state').innerHTML='<span>'+(saved?'已保存':'录制未保存')+'</span>';
  scene.querySelector('.cf-teleprompter').remove();
  const question=session.kind==='resume'?'你在这个项目里，最关键的一次设计判断是什么？':'如果只记住一个要点，你希望我记住什么？';
  const praise=session.kind==='resume'?'谢谢分享！我想再听听你的项目。':'谢谢分享！这个研究方向很有意思。';
  const feedback=document.createElement('div');feedback.className='cf-feedback';feedback.setAttribute('aria-live','polite');
  feedback.innerHTML='<div class="cf-bubble cf-question">'+esc(question)+'</div><div class="cf-bubble cf-applause"><span aria-hidden="true">✦</span> '+esc(praise)+'</div><button type="button" class="hut-primary cf-return">回到讲稿</button><small>观众反馈为演示预设</small>';
  scene.append(feedback);scene.querySelector('.cf-return').onclick=leave;
  timers.push(setTimeout(()=>{if(!dead&&scene)scene.classList.add('cf-responding')},250));
 }
 toggle.onclick=()=>{if(mode==='recording'){recorder?.stopRecording();return}if(mode!=='idle'||!recorder)return;status.textContent='';recorder.startFormal()};
 function key(e){if(e.key==='Escape'&&mode==='recording')recorder?.stopRecording();else if(e.key==='Escape'&&mode==='feedback')leave()}
 document.addEventListener('keydown',key);
 return {connect(controller){recorder=controller},onState(state,formal){
   if(dead)return;if(state==='permission'){toggle.disabled=true;status.textContent='等待设备授权…'}
   else if(state==='recording'){toggle.disabled=!formal;status.textContent=''}
   else if(state==='saving'){toggle.disabled=true;if(formal&&scene){clearInterval(clock);scene.querySelector('.cf-record-state span').textContent='正在保存…'}}
   else if(state==='idle'){toggle.disabled=mode==='feedback';status.textContent=''}
  },onStart({formal}){if(formal&&!dead)enter()},onEnd({formal,item,saved}){if(formal&&!dead)finish(item,saved)},onError(message){if(!dead)status.textContent=message},
  destroy(){dead=true;stopClock();scene?.remove();toggle.remove();status.remove();document.removeEventListener('keydown',key)}};
};
})();
