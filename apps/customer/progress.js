'use strict';
{
 // Interpolate by distance, so dense intersections do not slow the rider down.
 function leg(points){
  const lengths=[0];
  for(let i=1;i<points.length;i++){
   const [x,y]=points[i-1];
   lengths.push(lengths[i-1]+Math.hypot(points[i][0]-x,points[i][1]-y));
  }
  return fraction=>{
   const at=fraction*lengths.at(-1);
   const i=lengths.findIndex(d=>d>at);
   if(i<1)return points.at(-1);
   const t=(at-lengths[i-1])/(lengths[i]-lengths[i-1]);
   return points[i-1].map((v,k)=>v+t*(points[i][k]-v));
  };
 }
 function tracker(order,panel){
  const {kitchen,drop,pickup,delivery}=order.plan;
  const inbound=[[-800,-500],...(pickup?.path||[]),kitchen];
  const outbound=[kitchen,...(delivery?.path||[]),drop];
  const approach=leg(inbound),deliver=leg(outbound);
  const map=window.deliveryMap(panel);
  const status=document.createElement('p'),button=document.createElement('button');
  status.id='progressGPS';status.setAttribute('role','status');
  button.type='button';button.className='tripDemo';
  let stage,frame,expiry,request,demo=false,live=false,disposed=false;
  function preview(message){
   if(live||map.root.hidden||map.root.querySelector('.mode').textContent!=='Order route'){
    live=false;
    map.update({mode:'Order route',kitchen,drop,start:kitchen,route:{path:outbound,
     summary:delivery?.minutes?'Kitchen to drop-off · '+delivery.minutes.join('–')+' min estimated':'Kitchen to drop-off · direct preview'}});
   }
   status.textContent=message;
  }
  function stop(){
   cancelAnimationFrame(frame);clearTimeout(expiry);
   request?.abort();request=null;
  }
  async function locate(){
   if(disposed||demo||stage!=='en_route'||document.hidden||request)return;
   const controller=request=new AbortController();
   const timeout=setTimeout(()=>controller.abort(),5000);
   try{
    const response=await api('tracking',{signal:controller.signal});
    if(!response.ok)throw Error();
    const data=await response.json();
    if(request!==controller)return;
    clearTimeout(expiry);
    if(data.order!==order.id){preview('Waiting for a recent rider location');return}
    const {east,north}=data,range=Math.hypot(east,north);
    const direction=['east','north-east','north','north-west','west','south-west','south','south-east'][(Math.round(Math.atan2(north,east)*4/Math.PI)+8)%8];
    const message=range<150?'Partner near the demo drop-off':
     'Partner about '+(range/1000).toFixed(1)+' km '+direction+' of the demo drop-off · straight-line distance';
    if(data.drop){live=true;map.update({...data,kitchen});status.textContent=message}
    else preview(message+' · Outside the street map');
    expiry=setTimeout(()=>preview('Location expired. Waiting for an update.'),data.validSeconds*1000);
   }catch{if(request===controller)preview('Location unavailable. Retrying...')}
   finally{clearTimeout(timeout);if(request===controller)request=null}
  }
  function normal(){
   stop();demo=false;button.textContent='Simulate delivery · 60 s';
   preview(stage==='en_route'?'Checking rider location…':'Live location appears after pickup if the rider shares GPS.');
   locate();
  }
  async function simulate(){
   stop();demo=true;live=false;
   button.textContent='Exit simulation';
   status.textContent='Simulated trip only. Your order and rider are unchanged.';
   const ok=await map.update({mode:'Simulation',kitchen,drop,start:inbound[0],
    route:{path:[...inbound,...outbound],summary:'Starting simulation…'}});
   if(!ok||disposed||!demo)return;
   const start=performance.now();
   let last=-1;
   function tick(now){
    const elapsed=Math.min(60,(now-start)/1000);
    const second=Math.floor(elapsed);
    if(second!==last||!matchMedia('(prefers-reduced-motion: reduce)').matches){
     map.animate(elapsed<24?approach(elapsed/24):deliver(Math.max(0,elapsed-28)/32));
    }
    if(second!==last){
     const phase=second<24?'Heading to kitchen':second<28?'Collecting order':'Heading to drop-off';
     map.label(second===60?'Simulation complete · At drop-off':phase+' · Demo ETA '+(60-second)+' s');
     last=second;
    }
    if(elapsed<60)frame=requestAnimationFrame(tick);
   }
   tick(start);
  }
  button.onclick=()=>demo?normal():simulate();
  const timer=setInterval(locate,6000);
  document.addEventListener('visibilitychange',locate);
  return {id:order.id,render(next,parent){
   parent.append(map.root,button,status);
   if(stage!==next){stage=next;if(!demo)normal()}
  },destroy(){
   disposed=true;stop();clearInterval(timer);
   document.removeEventListener('visibilitychange',locate);
   map.destroy();button.remove();status.remove();
  }};
 }
 let current;
 window.trackDelivery=(order,panel)=>{
  if(!order?.plan||current?.id!==order.id){current?.destroy();current=null}
  if(!order?.plan)return;
  current??=tracker(order,panel);
  current.render(order.stage,panel);
 };
}
