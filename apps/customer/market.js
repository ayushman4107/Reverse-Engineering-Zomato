'use strict';
const $=id=>document.getElementById(id);
const money=paise=>'₹'+(Math.abs(paise)/100).toLocaleString('en-IN',{maximumFractionDigits:2});
const el=(type,content,cls='')=>{
 const tag=document.createElement(type);tag.className=cls;
 if(content!==undefined)tag.textContent=content;return tag;
};
const pair=(left,right,cls='line')=>{
 const box=el('div',undefined,cls);box.append(left,right);return box;
};
function button(label,run,cls='',id=''){
 const b=el('button',label,cls);b.onclick=run;if(id)b.dataset.test=id;return b;
}
// Only artwork is reused. Buttons and availability always follow fresh shop state.
const drawings=new Map();
function plate(outlet,sku){
 const key=JSON.stringify([outlet,sku]);
 if(drawings.has(key))return drawings.get(key);
 const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
 icon.setAttribute('viewBox','0 0 90 90');icon.setAttribute('aria-hidden','true');
 const part=(name,props)=>{const p=document.createElementNS(icon.namespaceURI,name);
  for(const [k,v] of Object.entries(props))p.setAttribute(k,v);icon.append(p)};
 const circle=(cx,cy,r,fill)=>part('circle',{cx,cy,r,fill});
 const side=sku==='side';
 const bg={1:'#e7eed9',2:'#f9e4d3',5:'#f4ebc8'}[outlet];
 part('rect',{x:0,y:0,width:90,height:90,rx:16,fill:bg});
 circle(46,48,36,'#0002');circle(45,44,36,'#fffdf3');circle(45,44,31,'#eadac0');
 circle(45,44,29,side?'#fff4da':outlet===5?'#efa845':outlet===2?'#cc6c30':'#f1ddab');
 if(side&&outlet===2){
  for(const [x,y] of [[33,35],[56,37],[45,56]]){
   circle(x+1,y+2,12,'#ceb89b');circle(x,y,12,'#efd4ae');
   for(let i=0;i<7;i++){const a=i*6.28/7;part('path',{d:'M'+x+' '+y+'l'+Math.cos(a)*9+' '+Math.sin(a)*9,stroke:'#cdab7a',fill:'none'})}
   circle(x,y,3,'#b7753e')
  }
 }else if(side&&outlet===1){
  for(let i=0;i<16;i++){const x=45+Math.cos(i*2.4)*Math.sqrt(i)*5,y=45+Math.sin(i*2.4)*Math.sqrt(i)*5;
   circle(x,y,8,'#528844');circle(x,y,6,'#d2e7a7');circle(x,y,2,'#a3cd77')}
 }else{
  for(let i=0;i<76;i++){const x=45+Math.cos(i*2.4)*Math.sqrt(i)*2.9,y=44+Math.sin(i*2.4)*Math.sqrt(i)*2.9;
   part('ellipse',{cx:x,cy:y,rx:outlet===2?7:3.5,ry:1.6,fill:(outlet===2?['#f0ad57','#ffd68c']:outlet===5?['#ffd06c','#d88e3f']:['#fffbdf','#d3ba7e'])[i%2],transform:'rotate('+i*32+' '+x+' '+y+')'})}
  if(outlet===1){circle(38,39,14,'white');circle(39,39,8,'#f6aa2a')}
 }
 for(const [x,y] of [[52,26],[32,53],[59,46],[49,64],[27,39],[42,50],[56,54]]){
   circle(x,y,2.8,x%2?'#cf532a':'#427344');
 }
 if(drawings.size>=24)drawings.delete(drawings.keys().next().value);
 drawings.set(key,icon);
 return icon;
}
let state,offer,comparison,busy=false,switchAction=null;
function error(msg=''){
 $('error').hidden=!msg;$('error').textContent=msg;
 if(msg)$('error').scrollIntoView({block:'nearest'});
}
const activeProfile=[...document.querySelectorAll('#profiles a')].find(a=>a.pathname===location.pathname);
if(activeProfile){
 activeProfile.setAttribute('aria-current','page');
 if(activeProfile.closest('#guests'))$('guests').querySelector('summary').textContent=activeProfile.textContent+' · More customers';
 activeProfile.removeAttribute('target');
 activeProfile.onclick=e=>e.preventDefault();
 document.title=activeProfile.textContent+' · Tiffin Lane';
}
const ticketKey=(window.accountKey||'')+'tiffin.pending'+(location.pathname==='/'?'':location.pathname);
let pending=null;
try{
 const value=sessionStorage.getItem(ticketKey);
 if(/^[0-9a-f]{32}$/.test(value))pending=value;
}catch{}
function remember(key){
 pending=key;
 try{
  if(key)sessionStorage.setItem(ticketKey,key);else sessionStorage.removeItem(ticketKey);
 }catch{} // Without tab storage, recovery lasts only until navigation.
}
function paymentSummary(record){
 const original='Original '+money(record.total)+' · ';
 if(record.payment==='pending')return original+'Payment unconfirmed. Check before ordering again.';
 if(record.payment==='refund_due')return original+'refund due · Check the refund status.';
 return original+'Net '+money(record.net)+' · '+record.payment.replaceAll('_',' ');
}
function notice(title,text,confirmed=false,unknown=false){
 const box=$('recovery');
 box.hidden=false;box.className=confirmed?'confirmed':'';
 box.replaceChildren(el('strong',title),el('p',text));
 if(pending)box.append(button('Check this offer',()=>update(),'','check-offer'));
 if(unknown)box.append(button('Forget this reference',()=>{
  if(confirm('This will only clear the reference in this tab. It will not cancel any order.')){
   remember(null);box.hidden=true;update();
  }
 },'text','forget'));
 box.scrollIntoView({block:'nearest'});
}
async function recover(withdraw=false){
 const quote=pending;
 if(!quote)return;
 offer=null;
 const ref=' · #'+quote.slice(0,8);
 try{
  const r=await api(withdraw?'decision':'receipt',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(withdraw?{kind:'withdraw',quote}:{quote}),signal:AbortSignal.timeout(8000)});
  const reply=await r.json();
  if(!r.ok||reply.quote!==quote)throw Error('No matching response');
  const outcome=reply.outcome;
  if(outcome==='recorded'){
   remember(null);
   notice('Order found'+ref,paymentSummary(reply),!['pending','refund_due'].includes(reply.payment));
  }else if(outcome==='withdrawn'){
   remember(null);
   notice('Unused offer closed'+ref,'No order was placed on this offer. You can review the current basket.');
  }else if(outcome==='expired'||outcome==='superseded'){
   remember(null);
   notice('No order on this offer'+ref,'This offer '+(outcome==='expired'?'expired':'was replaced')+'. Check the basket before reviewing again.');
  }else if(outcome==='unknown'){
   notice('Offer not found here'+ref,'Check the original shop before paying again. This shop cannot confirm what happened.',false,true);
  }else{
   notice('Waiting for confirmation'+ref,'Closing an unused offer stops a delayed checkout. An existing order will stay active.');
   $('recovery').append(button('Close unused offer',()=>update(null,true),'text','close-offer'));
  }
 }catch{
  notice('Unable to confirm'+ref,'Keep this tab open. Check again when the shop is reachable.');
 }
}
async function refreshState(){
 const r=await api('state',{signal:AbortSignal.timeout(8000)});
 if(!r.ok)throw Error('No current shop state');
 state=await r.json();
}
async function update(cmd,withdraw=false){
 if(busy||pending&&cmd)return;
 if(!pending)$('recovery').hidden=true;
 busy=true;comparison=null;error();
 const oldFocus=document.activeElement?.dataset?.test;
 document.querySelectorAll('button,select').forEach(b=>b.disabled=true);
 try{
  if(pending){
   await recover(withdraw);
   await refreshState();
   return;
  }
  if(cmd?.kind==='buy')remember(cmd.quote);
  const r=await api(cmd?'decision':'state',cmd?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cmd),signal:AbortSignal.timeout(8000)}:{signal:AbortSignal.timeout(8000)});
  const result=await r.json();
  if(cmd?.kind==='buy'){
   if(r.ok&&result.current?.order?.id===cmd.quote||r.status===409||r.status===400)remember(null);
   else throw Error('Uncertain checkout');
  }
  if(!r.ok){
   if(result.current)state=result.current;
   offer=null;
   error(({ 'offer withdrawn':'This offer was closed. Review the current basket.',
      'basket changed':'Your basket changed in another tab. Review it again.',
      'outside service conditions':'This kitchen cannot deliver here. Change area or remove the items.',
      'item unavailable':'There are not enough portions left. Review your basket before trying again.',
      'review changed menu':'The restaurant changed its menu. Review the new bill before placing your order.',
      'stock changed':'Stock changed during checkout. Please review your basket.',
      'offer unavailable':'That offer has expired. Review the current price.'})[result.error]||result.error);
  }else{
   if(cmd&&typeof markInterest==='function'&&result.current?.cart.outlet){
    const next=result.current;
    if(next.lines.some(d=>d.qty>(state.cart.outlet===next.cart.outlet?state.lines.find(i=>i.sku===d.sku)?.qty||0:0)))markInterest(next.cart.outlet,'basket');
   }
   state=cmd?result.current:result;offer=result.offer||null;comparison=result.comparison||null;
  }
 }catch{
  offer=null;
  if(pending&&cmd?.kind==='buy'){
   await recover();
   try{await refreshState()}catch{error('Refresh to load the current shop.')}
  }else error('No reply. Refresh to check the saved basket and latest order before trying again.');
 }finally{
  busy=false;document.querySelectorAll('button,select').forEach(b=>b.disabled=false);
  if(state){render();if(typeof afterDecision==='function')afterDecision(cmd)}
  if(pending)document.querySelectorAll('#menus button,#basket button,#receipts button,#trip button,#address').forEach(b=>b.disabled=true);
  if(oldFocus)document.querySelector('[data-test="'+CSS.escape(oldFocus)+'"]')?.focus({preventScroll:true});
  if(cmd?.kind==='buy'&&state?.order?.id===cmd.quote)$('trip').scrollIntoView({block:'nearest'});
  if((cmd?.kind==='review'&&offer)||comparison)$('basket').scrollIntoView({block:'nearest'});
 }
}
function change(outlet,sku,qty,name,options){
 const cart=state.cart;
 const cmd={kind:'edit',revision:cart.revision,outlet,sku,qty,switch:false,options};
 if(cart.outlet&&cart.outlet!==outlet){
  switchAction={...cmd,switch:true};$('switch').returnValue='';
  $('switchTitle').textContent='Change kitchens?';
  $('switchText').textContent='Remove the items from '+state.kitchen+' and start a new basket at '+name+'?';
  $('switch').showModal();
 }else update(cmd)
}
function stepper(k,d,location){
 const qty=state.cart.outlet===k.id?state.cart.items[d.sku]||0:0;
 const box=el('div',undefined,'step'),key=location+'-'+k.id+'-'+d.sku;
 const control=(label,n,id,caption)=>{
  const b=button(label,()=>change(k.id,d.sku,n,k.name),'',key+'-'+id);
  b.setAttribute('aria-label',caption+' '+d.label);return b;
 };
 if(!qty)box.append(control('Add',1,'add','Add'));
 else{
  const plus=control('+',qty+1,'plus','Increase');
  plus.disabled=qty>=Math.min(d.stock,3);
  box.append(control('−',qty-1,'minus','Decrease'),el('strong',qty),plus);
 }
 return box;
}
function renderMenus(){
 const filter=$('search').value.trim().toLowerCase();
 $('menus')?.replaceChildren();let count=0;
 if(state.suggestions.personal&&!$('sort').querySelector('[value="personal"]')){
  $('sort').prepend(new Option('For you','personal'),new Option('Popular','popular'));
 }
 const mode=$('sort').value,rank=state.suggestions[mode==='rotate'?'explore':mode];
 const scores=new Map((rank||[]).map(r=>[r.id,r]));
 const ordered=[];
 for(const k of state.menus){
  const visible=k.menu.filter(d=>typeof foodMatch==='function'?foodMatch(k,d,filter):(k.name+' '+d.label).toLowerCase().includes(filter));
  if(!visible.length)continue;
  const score=scores.get(k.id)||{};
  const skus=new Set(visible.map(d=>d.sku));
  const match=score.matches?.find(d=>skus.has(d.sku));
  const weight=mode==='popular'?score.weight:mode==='personal'?score.weight+sessionBoost(k.id,score.why):mode==='rotate'?(score.age??0):mode==='familiar'?match?.count||0:Number(!!score.unseen);
  ordered.push({k,visible,weight,score:{why:score.why,age:score.age,unseen:score.unseen,count:match?.count,dish:match?.label}});
 }
 const lowest=o=>Math.min(...o.visible.map(d=>d.price));
 ordered.sort((a,b)=>mode==='price'?lowest(a)-lowest(b):b.weight-a.weight);
 const signal=ordered.some(r=>mode==='rotate'?r.score.age!=null:r.weight);
 $('reason').textContent=!rank||!ordered.length?'':mode==='popular'?(signal?'Based on other diners. Your earlier meals are ignored.':'Too few other diners yet. Showing nearest first.'):mode==='personal'?'Recent meals, this visit and other diners. Ties go to nearer kitchens.':signal?'Uses deliveries in your last ten receipts. Ties go to nearer kitchens.':'No matches to highlight in your last ten receipts. Showing nearest first.';
 if(typeof discovery==='function')return discovery(ordered);
 for(const {k,visible,score} of ordered){
  count++;
  const card=el('article');card.append(pair(el('h3',k.name),el('span','Open','tag')));
  if(mode==='familiar'&&score.count)card.append(el('p',score.dish+' appeared in '+score.count+' recent '+(score.count===1?'delivery':'deliveries')+'.','reason'));
  if(mode==='explore'&&score.unseen)card.append(el('p','No recent deliveries from here.','reason'));
  if(mode==='rotate'&&score.age!=null){
   const reason=score.age===10?'No delivery in the last ten receipts.':score.age===0?'Delivered on your latest receipt.':'Last delivery here · '+score.age+' newer receipt'+(score.age===1?'':'s')+'.';
   card.append(el('p',reason,'reason'));
  }
  for(const d of visible){
   const dish=el('div',undefined,'dish'),desc=el('div');
   desc.append(el('b',d.label),el('span',money(d.price)+(d.stock===1?' · Last portion':'')));
   dish.append(plate(k.id,d.sku),desc,stepper(k,d,'menu'));card.append(dish)
  }
  $('menus').append(card);
 }
 $('count').textContent=count+' kitchen'+(count===1?'':'s')+' nearby';
 if(!count)$('menus').append(el('p',state.menus.length?'No matching dishes. Try another search.':'No delivery here. Try Square or Garden.'));
}
function renderBasket(){
 if(typeof renderCheckout==='function')return renderCheckout();
 const b=$('basket'),cart=state.cart;
 b.replaceChildren(el('small','Your basket'));
 if(!state.lines.length){b.append(el('h2','Your cart is empty'),el('p','Open a restaurant and add a dish to get started.'));return}
 b.append(el('h2',state.kitchen));
 if(comparison){
   b.append(el('p','Previous total '+money(comparison.previous)+' · Current estimate '+money(comparison.estimate)+'. Review before buying.','estimate'));
 }
 const kitchen=state.menus.find(k=>k.id===cart.outlet);
 for(const item of state.lines){
   const d=kitchen?.menu.find(m=>m.sku===item.sku);
   const control=d&&d.stock>=item.qty?stepper(kitchen,d,'cart'):
     button('Remove all',()=>change(cart.outlet,item.sku,0,state.kitchen),'text','remove-'+item.sku);
   b.append(pair(el('b',item.label+(item.sku==='main'&&cart.heat?' - '+cart.heat:'')),control));
   b.append(el('p',money(item.price*item.qty)+(d&&d.stock>=item.qty?'':' · Unavailable')));
 }
 const locked=state.order?.active || state.order?.next;
 if(locked){b.append(el('p','Your current order is still in progress.'));return}
 if(!offer){
  const review=button('Review total',()=>update({kind:'review',revision:cart.revision}),'primary','review');
  review.disabled=!kitchen||state.lines.some(r=>!kitchen.menu.some(d=>d.sku===r.sku&&d.stock>=r.qty));
  b.append(el('p','Delivery and discounts appear at review.'),review);return;
 }
 const bill=offer.bill,receipt=el('div',undefined,'cost');
 for(const [name,value] of [['Food',bill.subtotal],['Discount',-bill.discount],['Delivery',bill.delivery]]){
  if(name==='Discount'&&value===0)continue;
  receipt.append(pair(el('span',name),el('span',value<0?'−'+money(-value):money(value))));
 }
 receipt.append(pair(el('strong','Total'),el('strong',money(bill.total))));
 b.append(receipt,button('Place order · '+money(bill.total),()=>update({kind:'buy',revision:cart.revision,quote:offer.key}),'primary','buy'),
   el('p','Offer valid for one minute. No real payment.'));
}
function repeatMeal(item){
 const cmd={kind:'repeat',order:item.id,revision:state.cart.revision,replace:false};
 if(!state.lines.length)return update(cmd);
 switchAction={...cmd,replace:true};
 $('switch').returnValue='';
 $('switchTitle').textContent='Replace your basket?';
 $('switchText').textContent='Replace the current items with the meal from '+item.name+'? We’ll check availability and show today’s estimate. No payment will be taken.';
 $('switch').showModal();
}
function renderHistory(){
 const box=$('receipts'),history=$('history');
 const expanded=new Set([...box.querySelectorAll('details[open]')].map(d=>d.dataset.key));
 history.hidden=!state.history.length;
 history.querySelector('summary').textContent='Recent receipts · '+state.history.length;
 box.replaceChildren();
 for(const item of state.history){
  const row=el('details'),bill=item.bill;
  row.dataset.key=item.id;row.open=expanded.has(item.id);
  row.append(el('summary',item.name+' · '+item.stage.replaceAll('_',' ')+' · '+money(item.total)));
  const receipt=el('div',undefined,'cost');
  const line=(label,value)=>receipt.append(pair(el('span',label),el('span',(value<0?'−':'')+money(value))));
  for(const dish of bill.rows)line(dish.qty+' × '+dish.label+(dish.sku==='main'&&bill.heat?' - '+bill.heat:''),dish.qty*dish.unit);
  if(bill.checkout){
   receipt.append(el('p',bill.checkout.method+' simulation / '+bill.checkout.drop));
   if(bill.checkout.coupon)receipt.append(el('p',bill.checkout.coupon+' applied'));
  }
  if(bill.discount)line('Discount',-bill.discount);
  line('Delivery',bill.delivery);
  line('Original total',item.total);
  const unsettled=['pending','refund_due'].includes(item.payment);
  receipt.append(pair(el('strong','Net paid'),el('strong',unsettled?'Unconfirmed':money(item.net))));
  if(item.feedback)receipt.append(el('p',item.feedback.stars+'/5 stars'+(item.feedback.comment?' - '+item.feedback.comment:'')));
  row.append(el('p','#'+item.id.slice(0,8)+' · '+item.payment.replaceAll('_',' ')),receipt);
  if(item.stage==='delivered'&&item.payment==='paid'){
   row.append(button('Add meal to basket',()=>repeatMeal(item),'','repeat-'+item.id));
  }
  box.append(row);
 }
 box.append(el('p','Up to ten orders, newest first. Kitchen names follow the current menu.'));
}
function render(){
 $('address').replaceChildren(...state.addresses.map(a=>new Option(a,a,false,a===state.address)));
 renderMenus();renderBasket();renderTrip();renderHistory();
 if(typeof screen==='function')screen();
}
$('switch').onclose=()=>{if($('switch').returnValue==='yes'&&switchAction)update(switchAction);switchAction=null};
$('refresh').onclick=()=>update();
$('address').onchange=()=>update({kind:'address',address:$('address').value,revision:state.cart.revision});
$('sort').onchange=()=>{if(state&&!busy&&!pending)renderMenus()};
$('search').oninput=()=>{if(state&&!busy&&!pending)renderMenus()};
update();
