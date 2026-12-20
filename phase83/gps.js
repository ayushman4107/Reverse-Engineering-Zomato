// Foreground only. A new page always starts with location off.
{
 const box=document.createElement('section'),info=document.createElement('p'),toggle=document.createElement('button');
 box.id='gps';info.setAttribute('role','status');
 const hint=document.createElement('p');
 hint.textContent='Optional • Used for nearby pickups. After pickup your customer sees approximate progress. Only the latest fix is kept for up to 45 seconds.';
 box.append(hint,toggle,info);
 document.getElementById('jobs').after(box);
 let refreshFix=null,session=null,delivery=null,watch=null,last=0,serial=0,latest=null,posting=false,timer;
 const send=body=>api('position',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),keepalive:true});
 function stop(message){
  ++serial;
  if(watch!==null)navigator.geolocation.clearWatch(watch);
  refreshFix=null;watch=null;latest=null;clearInterval(timer);
  toggle.textContent='Share GPS';
  info.textContent=message;
  if(session)send({stop:true,session}).catch(()=>{});
  session=null;
 }
 async function publish(){
  if(!latest||posting||watch===null||Date.now()-last<5000)return;
  const fix=latest,current=serial;
  latest=null;posting=true;last=Date.now();
  try{
   const response=await send({...fix,session}),data=await response.json();
   if(serial!==current)return;
   if(response.ok&&!data.shared&&!latest&&delivery===fix.delivery)latest=fix;
   if(response.status===409)return stop(data.error);
   info.textContent=response.ok?(data.shared?'GPS updated at '+new Date().toLocaleTimeString():'Waiting for the next fix'):data.error;
  }catch{if(serial===current)info.textContent='Update failed. Waiting for GPS.'}
  finally{posting=false}
 }
 toggle.textContent='Share GPS';
 toggle.onclick=async()=>{
  if(session||watch!==null)return stop('Sharing stopped');
  if(!navigator.geolocation||!window.isSecureContext){info.textContent='Use a trusted secure connection for GPS.';return}
  const current=++serial;
  info.textContent='Connecting...';
  try{
   const response=await send({start:true}),data=await response.json();
   if(!response.ok)throw Error();
   if(current!==serial||document.hidden||box.hidden){
    send({stop:true,session:data.session}).catch(()=>{});
    return;
   }
   session=data.session;
  }catch{info.textContent='Unable to start GPS. Please retry.';return}
  info.textContent='Waiting for permission and a GPS fix…';
  toggle.textContent='Stop sharing';last=0;
  const receive=p=>{
   if(current!==serial)return;
   latest={delivery,lat:p.coords.latitude,lon:p.coords.longitude,accuracy:p.coords.accuracy,at:p.timestamp};
   publish();
  };
  const fail=e=>{
   if(current!==serial)return;
   if(e.code===1)stop('Location permission denied. You can still deliver.');
   else info.textContent='GPS unavailable. Waiting for a new reading.';
  };
  const options={enableHighAccuracy:true,timeout:15000,maximumAge:0};
  refreshFix=()=>navigator.geolocation.getCurrentPosition(receive,fail,options);
  watch=navigator.geolocation.watchPosition(receive,fail,options);
  let next=Date.now()+15000;
  timer=setInterval(()=>{
   publish();
   if(Date.now()>next&&Date.now()-last>12000){
    next=Date.now()+16000;
    navigator.geolocation.getCurrentPosition(receive,fail,options);
   }
  },1000);
 };
 window.shiftGPS=(enabled,id)=>{
  if(delivery!==id){latest=null;delivery=id;if(id)refreshFix?.()}
  box.hidden=!enabled;
  if(!enabled&&watch!==null)stop('Sharing stopped');
 };
 box.hidden=true;
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&watch!==null)stop('Sharing paused. Tap Share GPS to resume.')});
 window.addEventListener('pagehide',()=>{if(watch!==null)stop('Sharing stopped')});
}
