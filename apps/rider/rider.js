'use strict';
function display(data){
 $('name').textContent='Partner '+(data.name==='R'?'01':String(1+Number(data.name.slice(1))).padStart(2,'0'));
 const list=$('jobs');
 if(data.completed){
  const log=$('runs');
  log.hidden=false;
  const n=data.completed.length;
  log.querySelector('summary').textContent=n+' completed '+(n===1?'trip':'trips')+' \u00b7 \u20b9'+(35*n)+' demo earnings';
  const rows=$('runRows');
  rows.replaceChildren(node('small','Latest 10 trips at a simulated \u20b935 per trip. Times in IST.'));
  for(const item of data.completed){
   const line=node('p',item.kitchen+' \u00b7 #'+item.ref.toUpperCase());
   line.append(node('small',item.time));rows.append(line)
  }
 }
 if('online' in data){
  $('name').textContent=data.partner;
  const ongoing=data.jobs.some(j=>j.destination);
  window.reachable=ongoing||data.online;
  window.shiftGPS?.(ongoing||data.online,data.jobs.find(j=>j.stage==='en_route')?.id);
  const toggle=$('toggleShift');
  toggle.parentElement.hidden=false;
  $('availability').textContent=ongoing?'On a delivery':data.online?'Online':'Offline';
  toggle.hidden=ongoing;
  toggle.parentElement.classList.toggle('on',ongoing||data.online);
  toggle.textContent=data.online?'Go offline':'Go online';
  toggle.onclick=()=>sync({kind:'availability',online:!data.online,version:data.version});
  if(!ongoing&&!data.online){
   document.querySelector('h1').textContent='Your shift';
   const empty=node('div','');empty.className='empty';
   empty.append(node('h2','Ready to deliver?'),node('p','Go online to see trips from local kitchens.'));
   list.replaceChildren(empty);
   return;
  }
 }
 list.replaceChildren();
 document.querySelector('h1').textContent=data.jobs.some(j=>j.destination)?'Current trip':'Available trips';
 if(!data.jobs.length){
  const empty=node('div','');empty.className='empty';
  empty.append(node('h2','You’re online'),node('p','New trips will appear when a kitchen accepts an order.'));
  list.append(empty);
 }
 for(const j of data.jobs){
  const card=node('article','');
  const route=node('div','');route.className='route';
  const stop=(title,label,active)=>{
   const block=node('div','');block.className=active?'active':'';
   block.append(node('small',title),node('h2',label));route.append(block);
  };
  const collected=j.stage==='en_route';
  const banner=node('div','');banner.className='stepTitle';
  const instruction=collected?'Head to the customer':j.actions.includes('arrive')?'Head to the kitchen':
    j.actions.includes('pickup')?'Collect the order':j.destination?'Wait for the kitchen':'Choose a pickup';
  banner.append(node('small',collected?'02 / 02':'01 / 02'),node('strong',instruction));
  card.append(banner);
  if(j.prep)card.append(node('small','Kitchen prep estimate: '+j.prep.minutes+' min from acceptance'));
  stop(collected?'COLLECTED':'PICK UP',j.kitchen,!collected);
  stop('DROP OFF',j.destination||'Available after acceptance',collected);
  card.append(node('small','#'+j.id.slice(0,8).toUpperCase()+' · '+stage[j.stage]),route);
  if(j.drop){
   const note=node('p','Delivery note: '+j.drop);note.className='deliveryNote';card.append(note)
  }
  for(const item of j.items||[])card.append(node('p',item));
  if(j.actions.every(kind=>kind==='release'))card.append(node('p','Waiting for the kitchen to finish.'));
  if(j.actions.length)card.append(controls(j));
  list.append(card);
 }
}
