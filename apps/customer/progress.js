// Only the active delivery uses the small tracking endpoint.
{
 let map,status,active=null,timer,expiry,request;
 function clear(){
  map?.destroy();map=null;clearInterval(timer);clearTimeout(expiry);request?.abort();request=null;
  active=null;document.getElementById('progressGPS')?.remove();
 }
 async function locate(){
  if(!active||document.hidden||request)return;
  const controller=request=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),5000);
  const box=document.getElementById('progressGPS');
  try{
   const response=await api('tracking',{signal:controller.signal});
   if(!response.ok)throw Error();
   const data=await response.json();
   if(!box?.isConnected||request!==controller)return;
   clearTimeout(expiry);
   if(data.order!==active){map.hide();box.textContent='Waiting for a recent rider location';return}
   map.update(data);
   const {east,north}=data,range=Math.hypot(east,north);
   const direction=['east','north-east','north','north-west','west','south-west','south','south-east'][(Math.round(Math.atan2(north,east)*4/Math.PI)+8)%8];
   box.textContent=range<150?'Partner near the demo drop-off':
    'Partner about '+(range/1000).toFixed(1)+' km '+direction+' of the demo drop-off · straight-line distance';
   expiry=setTimeout(()=>{map?.hide();box.textContent='Location expired. Waiting for an update.'},data.validSeconds*1000);
  }catch{if(box&&request===controller){map?.hide();box.textContent='Location unavailable. Retrying...'}}
  finally{clearTimeout(timeout);if(request===controller)request=null}
 }
 window.trackDelivery=(order,panel)=>{
  if(active&&order?.stage==='en_route'&&order.id===active){
   panel.append(map.root,status);return;
  }
  clear();
  if(order?.stage!=='en_route')return;
  active=order.id;map=window.deliveryMap(panel);
  const box=document.createElement('p');status=box;box.id='progressGPS';box.setAttribute('role','status');
  box.textContent='Checking rider location…';panel.append(box);
  locate();timer=setInterval(locate,6000);
 };
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)locate()});
}
