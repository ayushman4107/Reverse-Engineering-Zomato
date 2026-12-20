'use strict';
const $=id=>document.getElementById(id);
const kitchen=document.body.className==='restaurant';
const label={release:'Release trip',accept:'Accept order',refuse:'Decline',ready:'Mark ready',assign:'Take delivery',arrive:'I’m at the restaurant',pickup:'Confirm pickup',deliver:'Confirm delivery'};
const stage={placed:'New order',cooking:'Preparing',ready:'Ready for pickup',en_route:'Out for delivery'};
function node(tag,text){const n=document.createElement(tag);n.textContent=text;return n}
let previous='',busy=false,message='',reading=false,epoch=0;
function controls(j){
  const actions=node('div','');actions.className='actions';
  for(const kind of j.actions){
   const b=node('button',label[kind]);b.dataset.action=kind;
   b.onclick=()=>{if(kind==='release'&&!confirm('Release this trip and go offline? Another partner will be needed for pickup.'))return;
    const minutes=kind==='accept'&&b.closest('article').querySelector('select')?.value;
    if(kind!=='refuse'||confirm('Decline this order and refund the customer?'))sync({kind,order:j.id,revision:j.revision,...(minutes?{minutes:Number(minutes)}:{})},j.assignment)};
   actions.append(b);
  }
 return actions;
}
function draw(data){
 const key=JSON.stringify(data);
 if(key===previous)return;
 display(data);
 previous=key;
}
async function sync(cmd,assignment){
 if(busy)return;
 busy=true;epoch++;
 document.querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  let res=await api(cmd?'decision':'state',cmd?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cmd)}:{});
  let data=await res.json();
  // The kitchen and rider may record readiness and arrival in either order.
  if(res.status===409&&['ready','arrive'].includes(cmd?.kind)){
   const current=data.current?.jobs.find(j=>j.id===cmd.order&&j.actions.includes(cmd.kind));
   // A rider may have released the same order and received it again.
   const samePickup=cmd.kind!=='arrive'||current?.assignment===assignment;
   if(current&&samePickup&&current.revision>cmd.revision){
    res=await api('decision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...cmd,revision:current.revision})});
    data=await res.json();
   }
  }
  if(!res.ok){
   message=data.error;
   if(data.current)draw(data.current);
   else if(res.status===403&&cmd?.order){
    const latest=await api('state');
    if(latest.ok)draw(await latest.json());
   }
  }
  else{
   draw(cmd?data.current:data);
   if(cmd?.kind==='availability')message=cmd.online?'Looking for trips':'New offers paused';
   else if(cmd?.kind==='menu')message='Menu updated';
   else if(cmd)message=({release:'Trip released. You are offline',deliver:'Delivered',refuse:'Order declined',pickup:'Collected',ready:'Marked ready',assign:'Delivery accepted',accept:'Order accepted',arrive:'Arrival recorded'})[cmd.kind]+' · #'+cmd.order.slice(0,8);
  }
  $('status').textContent=message||'Live · Checking for updates';
  message='';
 }catch{version=null;$('status').textContent='Connection lost. Checking the order again…'}
 finally{busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false)}
}
$('refresh').onclick=()=>sync();
sync();
async function refreshQueue(){
 if(document.hidden||busy||reading){queued=true;return}
 queued=false;reading=true;
 const initial=epoch;
 try{
  if(window.readUpdates){
   const result=await window.readUpdates();
   if(busy||initial!==epoch){version=null;queued=true;return}
   if(result){draw(result.current);version=result.version}
   if($('status').textContent.startsWith('Reconnecting'))$('status').textContent='Live';
  }else if(await changed()){if(busy)version=null;else await sync()}
 }catch{version=null;queued=true;$('status').textContent='Reconnecting...'}
 finally{reading=false}
}
document.addEventListener('visibilitychange',refreshQueue);
let pollTick=0,queued=false;
window.addEventListener('shopchange',refreshQueue);
setInterval(()=>{if(!busy&&(queued||!window.liveConnected||++pollTick%12===0)){queued=false;refreshQueue()}},1800);
