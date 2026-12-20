'use strict';
function renderTrip(){

 const o=state.order, panel=$('trip');



 panel.hidden=!o;
 panel.replaceChildren();
 if(!o){window.trackDelivery?.(null,panel);return}
 panel.dataset.stage=o.stage;
 const head=el('div',undefined,'tripHead');
 const titles={awaiting_payment:'Checking payment',placed:'Waiting for confirmation',cooking:'Your food is being prepared',
   ready:'Packed and ready for pickup',en_route:'On the way',delivered:'Delivered',cancelled:'Cancelled',refused:'Restaurant declined'};
 const send=kind=>update({kind,order:o.id,revision:o.rev});
 head.append(el('small',o.name+' \u00b7 #'+o.id.slice(0,8).toUpperCase()),el('h2',titles[o.stage]||o.stage));
 panel.append(head);
 if('assigned' in o&&['cooking','ready'].includes(o.stage))panel.append(el('p',o.assigned?(o.replacement?'Pickup reassigned':'Delivery partner assigned'):'Finding a delivery partner'));
 if(o.arrivalWindow){
  const w=o.arrivalWindow;
  const time=new Date(w.asOf*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  panel.append(el('p','Delivery estimate at '+time+' \u00b7 '+w.low+'\u2013'+w.high+' min'+(w.rough?' (rough estimate)':''),'deliveryWindow'));
 }
 if(o.prep)panel.append(el('p',`Prep from acceptance: about ${o.prep.minutes} min (${o.prep.manual?'kitchen estimate':o.prep.samples>=3?'recent orders':'initial estimate'})`));
   if(o.silent)panel.append(el('p','Partner connection lost. Waiting for an update.'));
 const step=['placed','cooking','ready','en_route','delivered'].indexOf(o.stage);
 if(step>=0){
  const rail=el('ol',undefined,'rail');
  for(const [idx,text] of ['Placed','Cooking','Packed','On route','Delivered'].entries()){
   const li=el('li',text,idx<=step?'done':'');
   if(idx===step)li.setAttribute('aria-current','step');
   rail.append(li);
  }
  head.append(rail);
 }
 window.trackDelivery?.(o,panel);
 const record=state.history.find(r=>r.id===o.id);
 if(record){
  const details=el('div',undefined,'tripDetails');
  const count=record.bill.rows.reduce((n,item)=>n+item.qty,0);
  const charges=o.payment==='paid'?money(o.total)+' paid':paymentSummary(o);
  details.append(el('b',count+' item'+(count>1?'s':'')+' \u00b7 '+charges));
  if(record.bill.checkout)details.append(el('span',record.bill.checkout.drop));
  panel.append(details)
 }else panel.append(el('p',paymentSummary(o)));
 if(o.stage==='delivered'&&o.payment==='paid'&&typeof renderRating==='function')renderRating(panel,o);
 if(o.check)panel.append(button('Check '+o.check,()=>send('check'),'primary','check'));
 if(['placed','cooking','ready'].includes(o.stage))panel.append(button('Cancel order',()=>{if(confirm(o.stage==='placed'?'Cancel this order and request a refund?':'Preparation has started. Cancel and request a refund? The portion cannot return to stock.'))send('cancel')},'','cancel'));
}
let checking=false,dirty=false,nextIdleCheck=0,nextEstimateCheck=0;
async function checkOrder(){
 if(checking||busy||pending||!state||document.hidden)return;
 const forced=dirty;
 if(!forced&&!state.order?.active){
  if(typeof member==='undefined'||performance.now()<nextIdleCheck)return;
  nextIdleCheck=performance.now()+4800;
 }
 dirty=false;
 checking=true;
 const previous=state;
 try{
  let next;
  // A GPS fix can expire without an order revision. Recheck only during pickup.
  const pickup=previous.order?.assigned&&['cooking','ready'].includes(previous.order.stage);
  const refreshEstimate=pickup&&performance.now()>=nextEstimateCheck;
  if(refreshEstimate){
   const response=await api('state');
   if(!response.ok)throw Error();
   next=await response.json();
   nextEstimateCheck=performance.now()+45000;
  }else if(window.readUpdates){
   const result=await window.readUpdates();
   if(!result){document.getElementById('offline')?.remove();return}
   next=result.current;version=result.version;
  }else{
   if(!forced&&!(await changed()))return;
   const response=await api('state');
   if(!response.ok)throw Error();
   next=await response.json();
  }
  if(busy||pending||state!==previous){dirty=true;version=null;return}
  const cartChanged=next.cart.revision!==previous.cart.revision;
  const menuChanged=JSON.stringify(next.suggestions)!==JSON.stringify(previous.suggestions)||JSON.stringify(next.menus)!==JSON.stringify(previous.menus);
  if((refreshEstimate&&next.order?.arrivalWindow)||next.order?.arrivalWindow?.low!==previous.order?.arrivalWindow?.low||next.order?.arrivalWindow?.high!==previous.order?.arrivalWindow?.high||next.order?.feedback?.stars!==previous.order?.feedback?.stars||next.order?.silent!==previous.order?.silent||cartChanged||menuChanged||next.order?.rev!==previous.order?.rev||next.order?.payment!==previous.order?.payment||next.order?.id!==previous.order?.id){
   const reviewChanged=offer&&cartChanged;
   const menu=next.menus.find(k=>k.id===previous.cart.outlet)?.menu||[];
   const priceChanged=offer&&!cartChanged&&menuChanged&&previous.lines.some(line=>
    !menu.some(d=>d.sku===line.sku&&d.price===line.price&&d.label===line.label&&d.stock>=line.qty));
   state=next;
   if(cartChanged||priceChanged)offer=null;
   comparison=null;
   if((cartChanged||menuChanged)&&$('custom')?.open){
    $('custom').close();error('The cart or menu changed. Check your choices again.')
   }
   if(cartChanged&&$('switch').open){switchAction=null;$('switch').close()}
   render();
   if(priceChanged)error('Menu availability changed. Review the total again.');
   if(reviewChanged)error('Your cart changed in another session. Review the updated total.');
  }
  document.getElementById('offline')?.remove();
 }catch{
  version=null;dirty=true;
  if(!$('offline')){const warning=el('p','Updates paused. Reconnecting…');warning.id='offline';$('recovery').before(warning)}
 }finally{checking=false}
}
if(typeof cartEvents!=='undefined'&&cartEvents){
 cartEvents.onmessage=()=>{dirty=true;checkOrder()};
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){nextIdleCheck=0;checkOrder()}});
}
window.addEventListener('shopchange',()=>{dirty=true;checkOrder()});
let pollTick=0;
setInterval(()=>{if(dirty||!window.liveConnected||++pollTick%8===0)checkOrder()},2500);
