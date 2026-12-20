// Only an authenticated change hint travels in the stream.
async function listen(){
 let backoff=1000;
 while(true){
  const abort=new AbortController();
  let guard;
  try{
   const reset=()=>{clearTimeout(guard);guard=setTimeout(()=>abort.abort(),14000)};
   reset();
   const response=await api('events',{signal:abort.signal});
   if(!response.ok||!response.body)throw Error();
   const reader=response.body.getReader(), decoder=new TextDecoder();
   let buffer='';
   for(;;){
    const {value,done}=await reader.read();
    if(done)break;
    reset();
    window.liveConnected=true;
    backoff=1000;
    buffer+=decoder.decode(value,{stream:true});
    const frames=buffer.split('\n\n');
    buffer=frames.pop();
    if(frames.some(frame=>frame==='data: refresh'))window.dispatchEvent(new Event('shopchange'));
   }
  }catch{}finally{
   clearTimeout(guard);
   abort.abort();
   window.liveConnected=false;
  }
  await new Promise(resolve=>setTimeout(resolve,backoff+Math.random()*500));
  backoff=Math.min(15000,backoff*2);
 }
}
if(member?.realtime)listen();

// A null answer avoids rebuilding menus and histories when nothing changed.
window.readUpdates=async()=>{
 const r=await api('updates',{headers:version===null?{}:{'X-Shop-Version':version}});
 if(!r.ok)throw Error('Could not read updates');
 return r.json();
};

async function checkIn(){
 if(!window.reachable||document.hidden)return;
 try{await api('heartbeat',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})}catch{}
}
setInterval(checkIn,20000);
document.addEventListener('visibilitychange',checkIn);
