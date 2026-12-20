'use strict';
const member=JSON.parse(sessionStorage.getItem('member')||'null');
function leave(){
 sessionStorage.removeItem('member');
 document.body.replaceChildren();
 location.replace('/');
}
if(!member)leave();
const cartEvents=member?.role==='customer'&&typeof BroadcastChannel!=='undefined'
 ?new BroadcastChannel('tiffin-cart-'+member.id):null;
window.accountKey='member-'+member?.id+'-';
async function api(path,options={}){
 const r=await fetch('/'+path,{signal:AbortSignal.timeout(8000),...options,
  headers:{...options.headers,Authorization:'Bearer '+member?.token}});
 if(r.status===401)leave();
 if(cartEvents&&r.ok&&path==='decision'&&options.body){
  const kind=JSON.parse(options.body).kind;
  if(['edit','address','repeat','buy','check','cancel','rate'].includes(kind))cartEvents.postMessage('refresh');
 }
 return r;
}
let version=null;
async function changed(){
 const r=await api('revision');
 if(!r.ok)throw Error('Session expired');
 const token=await r.json();
 if(token===version)return false;
 version=token;
 return true;
}
if(member){
 const notices=new BroadcastChannel('tiffin-session');
 const account=document.createElement('details');
 account.id='account';
 const summary=document.createElement('summary');
 summary.textContent='Account · '+member.name;
 account.append(summary);
 for(const [path,label] of [['logout','Sign out'],['logout-all','Sign out everywhere']]){
  const button=document.createElement('button');
  button.textContent=label;
  button.onclick=async()=>{
   try{
    const r=await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if(!r.ok)throw Error();
    notices.postMessage('changed');
    leave();
   }catch{summary.textContent='Could not sign out. Try again.'}
  };
  account.append(button);
 }
 if(member.role==='customer'&&document.getElementById('profile')){
  const profile=document.getElementById('profile');
  profile.hidden=true;
  profile.after(account);
  summary.setAttribute('aria-label','Account for '+member.name);
  summary.textContent=member.name.slice(0,1).toUpperCase();
  document.addEventListener('click',e=>{if(!account.contains(e.target))account.open=false});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&account.open){account.open=false;summary.focus()}});
 }else document.querySelector('header').after(account);
 notices.onmessage=()=>api('me').catch(()=>{});
 const validate=()=>{if(!document.hidden)api('me').catch(()=>{})};
 window.addEventListener('pageshow',e=>{if(e.persisted)validate()});
 document.addEventListener('visibilitychange',validate);
 setInterval(validate,60000);
}

