'use strict';
const concepts={1:['Rice bowls & salads','Bowl','Salad'],2:['Noodles & dim sum','Noodles','Dumplings'],5:['Dal & rice','Dal','Rice']};
const notes={1:['Seasoned rice, vegetables and fried egg','Fresh cucumber, herbs and lime'],2:['Stir-fried noodles with peppers and scallions','Steamed dumplings with sweet corn'],5:['Golden dal, toasted spices and rice','Lemon, curry leaves and peanuts']};
let page='browse',outlet=null;
function photo(k,sku='main'){
 const icon=el('span',undefined,'photo k'+k.id+' '+sku);
 icon.setAttribute('aria-hidden','true');
 return icon;
}
function go(to,id=null){
 if(!state)return;
 page=to;outlet=id;
 render();window.scrollTo(0,0);
}
// One bit per signal per kitchen in this page lifetime. No query text or identity.
const interest=new Map();
function sessionBoost(id,why){
 const flags=interest.get(id);
 if(!flags||why==='Lower after your rating')return 0;
 if(flags.has('basket'))return .08;
 if(flags.has('searchOpen'))return .04;
 return flags.has('open') ? .015 : 0;
}
function markInterest(id,event){
 if(!interest.has(id))interest.set(id,new Set());
 interest.get(id).add(event);
}
const exposure=typeof IntersectionObserver==='undefined'?null:new IntersectionObserver(entries=>{
 for(const e of entries)if(e.target.isConnected&&e.intersectionRatio>=.5&&!document.hidden){
  markInterest(Number(e.target.dataset.kitchen),'view');exposure.unobserve(e.target)
 }
},{threshold:.5});
function openMenu(k){
 markInterest(k.id,field.value.trim()?'searchOpen':'open');
 go('menu',k.id)}
// Recipe tags for the six fictional dishes. Unknown items never qualify as vegetarian.
const recipes={
 '1/main':['rice','egg'], '1/side':['salad','veg'],
 '2/main':['noodles','veg'], '2/side':['dumplings','veg'],
 '5/main':['dal','rice','veg'], '5/side':['rice','veg']
};
const field=document.getElementById('search');
const hints=document.getElementById('matches');
const pressed=id=>document.getElementById(id).getAttribute('aria-pressed')==='true';
function filtered(){
 return field.value.trim()||pressed('vegetarian')||pressed('budget')||$('cuisine').value;
}
function foodMatch(k,d,q){
 const tags=recipes[k.id+'/'+d.sku]||[];
 const words=[k.name,d.label,...tags].join(' ').toLowerCase();
 return (!pressed('vegetarian')||tags.includes('veg'))&&(!pressed('budget')||d.price<15000)
  &&(!$('cuisine').value||tags.includes($('cuisine').value))
  &&q.split(/\s+/).every(word=>words.includes(word));
}
function rememberSearch(){
 const q=field.value.trim().slice(0,64);
 if(!q)return;
 const key=window.accountKey+'queries';
 sessionStorage.setItem(key,JSON.stringify([q,...recent().filter(x=>x!==q)].slice(0,5)));
}
function recent(){
 try{
  const v=JSON.parse(sessionStorage.getItem(window.accountKey+'queries'));
  return Array.isArray(v)?v.filter(x=>typeof x==='string').slice(0,5):[];
 }catch{return []}
}
function showMatches(){
 if(!state)return;
 const q=field.value.trim().toLowerCase();
 const names=new Set();
 if(q)for(const k of state.menus)for(const d of k.menu){
  if(foodMatch(k,d,q)){
   if(k.name.toLowerCase().includes(q))names.add(k.name);
   names.add(d.label);
  }
 }
 const list=q?[...names].slice(0,5):recent();
 hints.replaceChildren();
 hints.hidden=!list.length;
 if(!list.length)return;
 hints.append(el('small',q?'Suggestions':'Recent searches'));
 for(const text of list)hints.append(button(text,()=>{
  field.value=text;rememberSearch();hints.hidden=true;renderMenus()
 }));
 if(!q)hints.append(button('Clear history',()=>{
  sessionStorage.removeItem(window.accountKey+'queries');hints.hidden=true
 }));
}
field.addEventListener('input',showMatches);
field.addEventListener('focus',showMatches);
field.addEventListener('keydown',e=>{
 if(e.key==='Enter')rememberSearch();
 if(['Enter','Escape'].includes(e.key))hints.hidden=true;
});
document.addEventListener('click',e=>{
 if(e.target!==field&&!hints.contains(e.target))hints.hidden=true;
});
for(const id of ['budget','vegetarian']){
 const b=document.getElementById(id);
 b.onclick=()=>{b.setAttribute('aria-pressed',String(!pressed(id)));if(state)renderMenus()};
}
document.getElementById('cuisine').onchange=()=>{if(state)renderMenus()};
function spotlight(ordered){
 const box=$('spotlight');
 box.replaceChildren();
 box.hidden=!!filtered()||!ordered.length;
 $('categories').hidden=$('welcome').hidden=!!filtered();
 if(box.hidden)return;
 const last=!['popular','personal'].includes($('sort').value)&&state.suggestions.familiar.find(s=>s.count&&ordered.some(o=>o.k.id===s.id));
 const k=(last?ordered.find(o=>o.k.id===last.id):ordered[0]).k;
 const dish=k.menu.find(d=>d.sku===last?.matches?.[0]?.sku)||k.menu[0];
 const feature=button('',()=>openMenu(k),'feature');
 const copy=el('span',undefined,'pitch');
 copy.append(el('small',last?'ORDER AGAIN':$('sort').value==='personal'?'FOR YOU':$('sort').value==='popular'&&ordered[0].weight?'POPULAR':'NEAR YOU'),el('strong',dish.label),
             el('span',k.name+' \u00b7 '+money(dish.price)),el('b','See menu \u2192'));
 feature.append(copy,photo(k,dish.sku));
 box.append(feature);
}
function discovery(ordered){
 spotlight(ordered);
 const cards=$('cards'),categories=$('categories');
 exposure?.disconnect();cards.replaceChildren();categories.replaceChildren();
 for(const k of state.menus)for(const dish of k.menu){
  const b=button(concepts[k.id][dish.sku==='main'?1:2],()=>openMenu(k),'category');
  b.setAttribute('aria-label',dish.label+' at '+k.name);
  b.prepend(photo(k,dish.sku));categories.append(b);
 }
 $('count').textContent=ordered.length+' restaurant'+(ordered.length===1?'':'s');
 $('welcome').textContent='What sounds good?';
 for(const {k,visible,score} of ordered){
  const open=button('',()=>{rememberSearch();openMenu(k)},'restaurant','open-'+k.id);
  const hero=photo(k,visible[0].sku);
  const caption=el('span',undefined,'caption');
  caption.append(el('strong',k.name),el('span','View menu →'));
  const desc=filtered()?visible.map(d=>d.label).join(', '):concepts[k.id][0];
  open.append(hero,caption,el('span',desc+' · From '+money(Math.min(...visible.map(d=>d.price))),'meta'));
  if($('sort').value==='familiar'&&score.count)open.append(el('span','Previously ordered · '+score.dish,'meta'));
  if($('sort').value==='personal'){
   const boost=sessionBoost(k.id,score.why);
   const reason=boost===.08?'Added this visit':boost===.04?'Opened from search':boost?'Viewed this visit':score.why;
   open.append(el('span',reason,'meta'));
  }
  open.dataset.kitchen=k.id;
  cards.append(open);
  if(!interest.get(k.id)?.has('view'))exposure?.observe(open);
 }
 if(!ordered.length&&filtered())cards.append(button('Clear filters',()=>{
  field.value='';$('cuisine').value='';
  for(const id of ['budget','vegetarian'])$(id).setAttribute('aria-pressed','false');
  renderMenus()
 },'primary'));
 if(!ordered.length)cards.append(el('p',state.menus.length?'No matches. Try another dish.':'No restaurants deliver here right now. Try Square or Garden.'));
}
function screen(){
 const k=state.menus.find(k=>k.id===outlet);
 if(page==='menu'&&!k)page='browse';
 for(const id of ['browse','menu','cart','orders'])$(id).hidden=id!==page;
 $('profile').textContent=state.name.slice(0,1);
 $('back').hidden=page==='browse';
 $('back').onclick=()=>go('browse');
 $('empty').hidden=!!state.history.length;
 const menu=$('menu');
 menu.replaceChildren();
 if(page==='menu'){
  const cover=el('div',undefined,'cover');
  const details=el('div');
  details.append(el('small','DELIVERING TO '+state.address.toUpperCase()),el('h1',k.name),el('span',concepts[k.id][0]));
  cover.append(photo(k),details);
  menu.append(cover);
  if(filtered())menu.append(button('Show full menu',()=>{
   field.value='';$('cuisine').value='';
   for(const id of ['budget','vegetarian'])$(id).setAttribute('aria-pressed','false');
   render()
  },'link'));
  const dishes=k.menu.filter(d=>foodMatch(k,d,field.value.toLowerCase().trim()));
  if(!dishes.length)menu.append(el('p','No matching dishes are available. Go back to change filters.'));
  for(const dish of dishes){
   const main=dish.sku==='main';
   menu.append(el('h2',main?'Mains':'Sides'));
   const item=el('article'),info=el('div'),visual=el('div');
   info.append(el('h3',dish.label),el('b',money(dish.price)),el('p',notes[k.id][dish.sku==='main'?0:1]));
   if(main){
    const heat=state.cart.outlet===k.id&&state.cart.heat;
    info.append(button(heat?heat+' · Edit': 'Customize +',()=>customize(k,dish),'link','customize'));
   }
   if(dish.stock===1)info.append(el('small','Last portion'));
   visual.append(photo(k,dish.sku),stepper(k,dish,'menu'));
   item.append(info,visual);menu.append(item);
  }
 }
 const qty=state.lines.reduce((s,x)=>s+x.qty,0);
 const shortcut=$('shortcut');
 shortcut.hidden=true;
 if(page==='menu'||page==='browse'){
  if(state.order?.active){
   shortcut.textContent=state.order.name+' · Track order →';
   shortcut.onclick=()=>go('orders');shortcut.hidden=false;
  }else if(qty){
   shortcut.textContent=qty+' item'+(qty===1?'':'s')+' · '+money(state.lines.reduce((s,x)=>s+x.qty*x.price,0))+'    View cart →';
   shortcut.onclick=()=>go('cart');shortcut.hidden=false;
  }
 }
 for(const b of document.querySelectorAll('[data-page]')){
  const to=b.dataset.page;
  b.onclick=()=>go(to);
  const current=to===(page==='menu'?'browse':page);
  b.classList.toggle('chosen',current);
  if(current)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  if(to==='cart')b.querySelector('span').textContent=qty?'Cart ('+qty+')':'Cart';
 }
 $('profile').onclick=()=>go('orders');
}
function afterDecision(cmd){
 if(cmd?.kind==='buy'&&state.order?.id===cmd.quote)go('orders');
 if(cmd?.kind==='repeat'&&comparison)go('cart');
 if(cmd?.kind==='address')go('browse');
}

function customize(k,dish){
 const box=$('custom'),cart=state.cart,same=cart.outlet===k.id;
 const qty=same&&cart.items.main||1;
 const side=k.menu.find(d=>d.sku==='side'&&foodMatch(k,d,''));
 const title=el('h2',dish.label);title.id='dishName';
 const close=button('×',()=>box.close(),'close');
 close.setAttribute('aria-label','Close options');
 const group=el('fieldset'),picks=el('div',undefined,'choices');
 group.append(el('legend','Spice level'),picks);
 for(const level of ['Mild','Regular','Hot']){
  const label=el('label'),radio=el('input');
  radio.type='radio';radio.name='spice';radio.value=level;
  radio.checked=level===((same&&cart.heat)||'Regular');
  label.append(radio,el('span',level));picks.append(label)
 }
 const extra=el('input');extra.type='checkbox';extra.id='extra';
 const line=el('label',undefined,'extra');
 if(side&&(same&&cart.items.side||0)<Math.min(side.stock,3)){
  line.append(extra,photo(k,'side'),el('span',side.label),el('b','+'+money(side.price)));
 }
 const save=button('',()=>{
  const heat=picks.querySelector(':checked').value;
  box.close();
  if(cart.revision!==state.cart.revision)return error('Your cart changed. Open the dish again.');
  change(k.id,'main',qty,k.name,{heat,side:extra.checked});
 },'primary','save-options');
 function label(){
  save.textContent=(same&&cart.items.main?'Update':'Add')+' · '+qty+' main'+(qty>1?'s':'')+
    (extra.checked?' + side':'')+' · '+money(dish.price*qty+(extra.checked?side.price:0));
 }
 extra.onchange=label;label();
 box.replaceChildren(close,photo(k),title,el('p','One spice level for all portions of this dish.'),group);
 if(line.childElementCount)box.append(el('h3','Add a side'),line);
 box.append(save);box.showModal();
}

const payment={coupon:'',method:'UPI',drop:'Ring the bell'};
let mealFrom=null;
function renderCheckout(){
 const b=$('basket'),cart=state.cart,subtotal=state.lines.reduce((sum,i)=>sum+i.price*i.qty,0);
 b.replaceChildren();
 if(mealFrom!==cart.outlet||subtotal<25000)payment.coupon='';
 mealFrom=cart.outlet;
 if(!state.lines.length){
  b.append(el('h2','Ready when you are'),el('p','Choose something from a nearby kitchen.'),button('Find food',()=>go('browse'),'primary'));return
 }
 const kitchen=state.menus.find(k=>k.id===cart.outlet);
 const food=el('section',undefined,'paper');
 food.append(el('h2',state.kitchen));
 if(comparison)food.append(el('p','Previous total '+money(comparison.previous)+' · New estimate '+money(comparison.estimate)));
 let valid=!!kitchen;
 for(const item of state.lines){
  const dish=kitchen?.menu.find(d=>d.sku===item.sku);
  const inStock=dish&&dish.stock>=item.qty;
  if(!inStock)valid=false;
  const row=el('div',undefined,'entry'),copy=el('div');
  copy.append(el('b',item.label));
  if(item.sku==='main'&&cart.heat)copy.append(el('span',cart.heat));
  copy.append(el('span',inStock?money(item.price*item.qty):'Unavailable'));
  row.append(photo({id:cart.outlet},item.sku),copy,inStock?stepper(kitchen,dish,'cart'):
    button('Remove',()=>change(cart.outlet,item.sku,0,state.kitchen),'link','remove-'+item.sku));
  food.append(row);
 }
 b.append(food);
 if(state.order?.active||state.order?.next){
  b.append(button('Track your current order',()=>go('orders'),'primary'));return
 }
 const terms=offer?.bill.checkout||payment;
 const options=el('section',undefined,'paper settings');
 function setting(label,key,values){
  const line=el('label'),select=el('select');
  line.append(el('span',label),select);
  for(const value of values)select.add(new Option(value,value,false,value===terms[key]));
  select.disabled=!!offer;select.id='choice-'+key;
  select.onchange=()=>{payment[key]=select.value};
  options.append(line)
 }
 const addr=button(state.address+' ›',()=>{$('address').focus();$('address').scrollIntoView({block:'center'})},'link');
 options.append(pair(el('b','Deliver to'),addr));
 setting('At the door','drop',['Ring the bell','Meet outside','Leave at the door']);
 setting('Test payment','method',['UPI','Card']);
 const eligible=subtotal>=25000;
 const coupon=el('div',undefined,'coupon'),info=el('div');
 info.append(el('b','LANE30'),el('span',eligible?'Free delivery · Save ₹30':'Add '+money(25000-subtotal)+' for free delivery'));
 coupon.append(info);
 if(eligible&&!offer)coupon.append(button(payment.coupon?'Remove':'Apply',()=>{
  payment.coupon=payment.coupon?'':'LANE30';renderCheckout()
 },'link','coupon'));
 else if(terms.coupon)coupon.append(el('b','Applied'));
 b.append(coupon,options);
 const bill=offer?.bill,discount=bill?.discount??(subtotal>=60000?5000:0);
 const delivery=bill?.delivery??(payment.coupon?0:3000);
 const total=bill?.total??subtotal-discount+delivery;
 const summary=el('section',undefined,'paper totals');
 summary.append(pair(el('span','Food'),el('span',money(bill?.subtotal??subtotal))));
 if(discount)summary.append(pair(el('span','Meal discount'),el('span','−'+money(discount))));
 summary.append(pair(el('span','Delivery'),el('span',delivery?money(delivery):'Free')),
   pair(el('strong',bill?'Total':'Estimated total'),el('strong',money(total)),'line total'));
 if(bill)summary.append(button('Edit checkout',()=>{offer=null;renderCheckout()},'link','adjust'));
 const action=bill?button('Place order · '+money(total),()=>update({kind:'buy',revision:cart.revision,quote:offer.key}),'primary','buy'):
  button('Review total · '+money(total),()=>update({kind:'review',revision:cart.revision,checkout:{...payment}}),'primary','review');
 action.disabled=!valid;
 summary.append(action,el('p',bill?'Review expires in 60 seconds. Simulated payment.':'Simulated payment · No money will move.'));
 b.append(summary)
}

function renderRating(panel,order){
 const rating=el('div',undefined,'rating');
 const stars=el('div',undefined,'stars');
 const heading=el('h3',order.feedback?'Thanks for rating your meal':'How was your meal?');
 rating.append(heading,stars);panel.append(rating);
 if(order.feedback){
  stars.textContent='★'.repeat(order.feedback.stars)+'☆'.repeat(5-order.feedback.stars);
  stars.setAttribute('aria-label',order.feedback.stars+' out of 5');
  if(order.feedback.comment)rating.append(el('p',order.feedback.comment));
  return
 }
 let selected=0;
 const note=el('input');note.id='feedback';note.maxLength=240;
 note.placeholder='Add a comment (optional)';note.setAttribute('aria-label','Meal feedback');
 const save=button('Save rating',()=>update({kind:'rate',order:order.id,stars:selected,comment:note.value.trim()}),'primary','submit-rating');
 save.disabled=true;
 for(let n=1;n<=5;n++){
  const star=button('☆',()=>{
   selected=n;save.disabled=false;
   for(const [index,b] of [...stars.children].entries()){
    b.textContent=index<n?'★':'☆';
    b.setAttribute('aria-pressed',String(index+1===n))
   }
  },'','stars-'+n);
  star.setAttribute('aria-label',n+' out of 5');stars.append(star)
 }
 rating.append(note,save);
}
