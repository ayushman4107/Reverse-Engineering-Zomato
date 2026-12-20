'use strict';
const secret=location.hash.slice(1)||sessionStorage.getItem('account')||'';
if(location.hash){
 sessionStorage.setItem('account',secret);
 history.replaceState(null,'','/');
}
window.accountKey=secret;
function api(path,options={}){
 return fetch(path,{signal:AbortSignal.timeout(8000),...options,
  headers:{...options.headers,Authorization:'Bearer '+secret}});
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
