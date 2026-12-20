'use strict';
const role=document.body.className;
const by=id=>document.getElementById(id);
const form=document.querySelector('form');
const names={customer:'Customer',restaurant:'Restaurant',rider:'Delivery partner'};
by('role').textContent=names[role];
document.title='Tiffin Lane · '+names[role];
let create=false;
function render(){
 document.querySelector('h1').textContent=create?'Create your account':({customer:'What’s for lunch?',restaurant:'Open your kitchen',rider:'Start your shift'})[role];
 by('lead').textContent=create?'Choose a username and at least 12 characters for your passphrase.':({customer:'Sign in for your cart and past orders.',restaurant:'Sign in to see incoming and active tickets.',rider:'Sign in to see available deliveries.'})[role];
 for(const field of ['name','invite']){
  const input=form.elements[field],visible=create&&(field==='name'||role!=='customer');
  input.disabled=!visible;input.required=visible;input.parentElement.hidden=!visible;
 }
 form.elements.password.autocomplete=create?'new-password':'current-password';
 by('submit').textContent=create?'Create account':'Sign in';
 by('toggle').textContent=create?'Already registered? Sign in':'Create an account';
 by('error').textContent='';
}
by('toggle').onclick=()=>{create=!create;render()};
form.onsubmit=async e=>{
 e.preventDefault();
 by('submit').disabled=by('toggle').disabled=true;
 try{
  const r=await fetch(create?'/register':'/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(Object.fromEntries(new FormData(form))),signal:AbortSignal.timeout(10000)});
  const result=await r.json();
  if(!r.ok){by('error').textContent=result.error;return}
  sessionStorage.setItem('member',JSON.stringify(result));
  location.replace('/app');
 }catch{by('error').textContent='Sign-in interrupted. Try signing in again.'}
 finally{by('submit').disabled=by('toggle').disabled=false}
};
render();

