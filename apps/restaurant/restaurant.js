'use strict';
function display(data){
 $('name').textContent=data.name;
 if(data.menu)renderInventory(data.menu,data.jobs.length);
 summary(data);
 const board=$('jobs');
 board.replaceChildren();
 for(const [key,title] of [['placed','New orders'],['cooking','Preparing'],['ready','Ready for pickup']]){
  const jobs=data.jobs.filter(j=>j.stage===key);
  const lane=node('section','');
  lane.className=key;
  const heading=node('h2',title);
  heading.append(node('span',jobs.length));
  lane.append(heading);
  if(!jobs.length)lane.append(node('p',({placed:'Waiting for new tickets',cooking:'Nothing cooking yet',ready:'No meals awaiting pickup'})[key]));
  for(const j of jobs){
   const card=node('article','');
   card.append(node('small','TICKET  #'+j.id.slice(0,8).toUpperCase()));
   if('food' in j){
    const value=node('b','\u20b9'+(j.food/100).toLocaleString('en-IN'));value.className='ticketValue';card.append(value);
   }
   for(const item of j.items)card.append(node('p',item));
   if('assigned' in j&&key!=='placed')card.append(node('small',j.assigned?(j.replacement?'Pickup reassigned':'Partner assigned'):'Finding a delivery partner'));
   else if(!j.actions.length)card.append(node('small','Waiting for rider collection'));
   if(j.prep)card.append(node('p',`Prep from acceptance: about ${j.prep.minutes} min (${j.prep.manual?'your estimate':j.prep.samples>=3?'recent orders':'initial estimate'})`));
   if(j.silent)card.append(node("p","Partner connection lost. Confirm handoff directly."));
   if(j.actions.length){
    const actions=controls(j);
    if('food' in j&&key==='placed'){
     const field=node('label','Prep time'),choice=node('select','');
     choice.add(new Option('Predict automatically',''));
     for(const n of [10,15,20,30,45])choice.add(new Option(n+' min',n));
     choice.value=estimates.get(j.id)||'';
     choice.onchange=()=>estimates.set(j.id,choice.value);
     field.append(choice);card.append(field)
    }
    card.append(actions)
   }
   lane.append(card);
  }
  board.append(lane);
 }
}

let editing=null;
function selectSection(menu){
 $('jobs').hidden=menu;
 $('inventory').hidden=!menu;
 document.querySelector('h1').textContent=menu?'Menu & stock':'Kitchen orders';
 $('manage').setAttribute('aria-pressed',String(menu));
 $('tickets').setAttribute('aria-pressed',String(!menu));
}
function renderInventory(items,total){
 $('sections').hidden=false;
 $('manage').onclick=()=>selectSection(true);
 $('tickets').onclick=()=>selectSection(false);
 $('inventory').replaceChildren();
 $('tickets').textContent='Orders ('+total+')';
 for(const item of items){
  if($('editor').open&&editing?.sku===item.sku&&
     (item.version!==editing.version||item.stock!==editing.stock)){
   $('changed').hidden=false;
   $('saveItem').hidden=true;
  }
  const row=node('article','');
  const edit=node('button','Edit');
  edit.dataset.sku=item.sku;
  edit.setAttribute('aria-label','Edit '+item.label);
  edit.onclick=()=>{
   editing=item;
   const fields=$('dishForm').elements;
   $('dishTitle').textContent=item.label;
   fields.price.value=(item.price/100).toFixed(2);
   fields.stock.value=item.stock;
   fields.active.checked=item.active===1;
   $('changed').hidden=true;
   $('saveItem').hidden=false;
   $('editor').showModal();
  };
  const status=!item.active?'Paused':item.stock===0?'Sold out':'Listed';
  row.append(node('h2',item.label),node('p','INR '+(item.price/100).toFixed(2)+' · '+item.stock+' portions · '+status),edit);
  $('inventory').append(row);
 }
 $('closeItem').onclick=()=>$('editor').close();
 $('dishForm').onsubmit=e=>{
  e.preventDefault();
  if(busy||!$('changed').hidden)return;
  const fields=e.target.elements;
  const cmd={kind:'menu',sku:editing.sku,price:Math.round(Number(fields.price.value)*100),stock:Number(fields.stock.value),
    active:fields.active.checked,version:editing.version,previousStock:editing.stock};
  $('editor').close();
  sync(cmd);
 };
}

let seen=null,audio=null;
const estimates=new Map();
function chime(){
 const when=audio.currentTime;
 for(const [offset,hz] of [[0,660],[.16,880]]){
  const tone=audio.createOscillator(),gain=audio.createGain();
  tone.frequency.value=hz;
  gain.gain.setValueAtTime(.08,when+offset);
  gain.gain.exponentialRampToValueAtTime(.001,when+offset+.26);
  tone.connect(gain).connect(audio.destination);
  tone.start(when+offset);tone.stop(when+offset+.3)
 }
}
function summary(data){
 const fresh=new Set(data.jobs.filter(j=>j.stage==='placed').map(j=>j.id));
 for(const id of estimates.keys())if(!fresh.has(id))estimates.delete(id);
 if(audio&&seen&&[...fresh].some(id=>!seen.has(id)))chime();
 seen=fresh;
 $('sound').onclick=async()=>{
  if(audio){await audio.close();audio=null}
  else{audio=new AudioContext();await audio.resume();chime()}
  $('sound').textContent=audio?'Sound on':'Sound off';
  $('sound').setAttribute('aria-pressed',String(!!audio))
 };
 $('rush').textContent=fresh.size?fresh.size+' awaiting acceptance':'All tickets acknowledged';
 if(!data.completed)return;
 $('sales').hidden=false;
 const total=data.completed.reduce((n,row)=>n+row.food,0);
 $('sales').querySelector('summary').textContent='Recent deliveries · '+data.completed.length+' meals · ₹'+(total/100).toLocaleString('en-IN');
 const rows=$('salesRows');
 rows.replaceChildren(node('small','Last 10 completed orders · food before discounts · IST'));
 for(const row of data.completed){
  const line=node('p','#'+row.ref.toUpperCase()+' · '+row.time);
  line.append(node('b','₹'+(row.food/100).toLocaleString('en-IN')));rows.append(line)
 }
}
