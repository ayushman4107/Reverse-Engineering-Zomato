// Local vector map. World coordinates are metres east and north.
{
 let streets;
 function load(){
  if(!streets)streets=fetch('/delhi.json').then(r=>r.json()).then(data=>{
   const layers=new Map(),names=[];
   for(const [kind,,name,,ids] of data.ways){
    if(!layers.has(kind))layers.set(kind,new Path2D());
    const line=layers.get(kind);let longest=0,label;
    for(let i=0;i<ids.length;i++){
     const [x,y]=data.points[ids[i]];
     if(!i)line.moveTo(x,-y);
     else{
      line.lineTo(x,-y);
      if(name){
       const [u,v]=data.points[ids[i-1]],length=Math.hypot(x-u,y-v);
       if(length>longest){longest=length;label=[name,(x+u)/2,(y+v)/2,length]}
      }
     }
    }
    if(label)names.push(label);
   }
   return {layers,names:names.sort((a,b)=>b[3]-a[3])};
  }).catch(e=>{streets=null;throw e});
  return streets;
 }
 window.deliveryMap=(parent)=>{
  const root=document.createElement('div');root.id='routeMap';root.hidden=true;
  root.innerHTML='<div class="atlas"><canvas aria-label="Delivery map. Drag to pan or use the arrow keys." tabindex="0"></canvas><div class="mapBtns"><button aria-label="Zoom in">+</button><button aria-label="Zoom out">−</button><button aria-label="Fit delivery">◎</button></div><a target="_blank" rel="noopener noreferrer" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a></div><div class="mapKey"><span>● Partner</span><span>● Drop-off</span><span style="color:#91450b">● Kitchen</span><span class="mode"></span></div><strong class="prediction"></strong>';
  parent.append(root);
  const canvas=root.querySelector('canvas'),ctx=canvas.getContext('2d'),back=document.createElement('canvas'),bg=back.getContext('2d');
  let kitchen,mode,data,center,zoom=1,manual=false,rider,goal,frame,route=[],drag,stamp=0;
  const w=()=>canvas.clientWidth,h=()=>canvas.clientHeight;
  const screen=([x,y])=>[w()/2+(x-center[0])*zoom,h()/2-(y-center[1])*zoom];
  const clamp=z=>Math.max(.045,Math.min(4,z));
  function fit(){
   if(!rider||!w())return;
   manual=false;
   const path=[goal,rider,...route,kitchen].filter(Boolean),xs=path.map(p=>p[0]),ys=path.map(p=>p[1]);
   const l=Math.min(...xs),r=Math.max(...xs),t=Math.max(...ys),b=Math.min(...ys);
   zoom=clamp(Math.min((w()-104)/Math.max(200,r-l),(h()-88)/Math.max(220,t-b)));
   center=[(l+r)/2+18/zoom,(b+t)/2];paint();
  }
  function paint(){
   if(!data||!center||root.hidden||!w())return;
   const d=Math.min(devicePixelRatio,2);
   canvas.width=back.width=Math.round(w()*d);canvas.height=back.height=Math.round(h()*d);
   bg.setTransform(d,0,0,d,0,0);bg.fillStyle='#edece5';bg.fillRect(0,0,w(),h());
   bg.save();bg.translate(...screen([0,0]));bg.scale(zoom,zoom);bg.lineJoin=bg.lineCap='round';
   for(const [k,color] of [[-3,'#deddd5'],[-1,'#c9e5ca'],[-2,'#abdaef']]){
    if(data.layers.has(k)){bg.fillStyle=color;bg.fill(data.layers.get(k))}
   }
   for(const edge of [true,false])for(const k of [1,2,3]){
    if(!data.layers.has(k))continue;
    bg.strokeStyle=edge?'#d3d2c9':k===3?'#fff5cc':'white';
    bg.lineWidth=(Math.min(17,(k+1)*3*Math.sqrt(zoom))+(edge?2:0))/zoom;bg.stroke(data.layers.get(k));
   }
   bg.restore();
   const used=[];bg.font='600 11px Segoe UI,sans-serif';bg.textAlign='center';bg.lineWidth=3;
   for(const [name,x,y] of data.names){
    const [a,b]=screen([x,y]);
    if(a<32||a>w()-45||b<18||b>h()-30||used.some(p=>p[2]===name||Math.abs(a-p[0])<125&&Math.abs(b-p[1])<38))continue;
    bg.strokeStyle='#fffffff0';bg.strokeText(name,a,b);bg.fillStyle='#535e64';bg.fillText(name,a,b);used.push([a,b,name]);
   }
   if(route.length>1){
    bg.save();bg.setLineDash([3,4]);bg.lineWidth=2;bg.strokeStyle='#6c7775';bg.beginPath();
    bg.moveTo(...screen(mode==="Live GPS"?rider:route[0]));bg.lineTo(...screen(route[0]));
    bg.moveTo(...screen(route.at(-1)));bg.lineTo(...screen(goal));bg.stroke();bg.restore();
    bg.beginPath();route.forEach((p,i)=>i?bg.lineTo(...screen(p)):bg.moveTo(...screen(p)));
    bg.lineCap=bg.lineJoin='round';bg.strokeStyle='white';bg.lineWidth=8;bg.stroke();bg.strokeStyle='#197868';bg.lineWidth=5;bg.stroke();
   }
   const metres=[10,25,50,100,200,500,1000].filter(m=>m*zoom<76).pop()||10;
   bg.textAlign='left';bg.fillText(metres+' m',10,h()-15);bg.fillRect(10,h()-10,metres*zoom,2);
   draw();
  }
  function draw(){
   if(!center||!rider)return;
   ctx.resetTransform();ctx.drawImage(back,0,0);ctx.scale(canvas.width/w(),canvas.height/h());
   function badge(p,color,path){
    ctx.save();ctx.translate(...screen(p));ctx.beginPath();ctx.arc(0,0,17,0,2*Math.PI);
    ctx.shadowColor='#182c4255';ctx.shadowBlur=8;ctx.fillStyle=color;ctx.fill();ctx.shadowBlur=0;
    ctx.strokeStyle='white';ctx.lineWidth=3;ctx.stroke();ctx.lineWidth=1.9;ctx.lineJoin=ctx.lineCap='round';ctx.stroke(new Path2D(path));ctx.restore();
   }
   badge(goal,'#bc3143','M-9 0 L0 -8 L9 0 M-6 -2 V7 H6 V-2 M-2 7 V2 H2 V7');
   if(kitchen)badge(kitchen,'#91450b','M-8 -2 L-6 -7 H6 L8 -2 Z M-6 -2 V7 H6 V-2 M-2 7 V2 H2 V7');
   if(mode!=='Order route')badge(rider,'#07574c','M-10 5a3 3 0 1 0 6 0a3 3 0 1 0 -6 0 M4 5a3 3 0 1 0 6 0a3 3 0 1 0 -6 0 M-7 1H-2L0 5H3L5 -5H2 M-9 -2V-7H-3V-2Z');
  }
  function move(next){
   cancelAnimationFrame(frame);
   const start=rider||next;
   rider=next;
   if(manual)paint();else fit();
   if(start!==next&&center&&!manual){
    const [x,y]=screen(start);
    if(x<0||y<0||x>w()||y>h()){
     // Keep the previous fix visible through the transition.
     const path=route;
     route=[start,...path];fit();route=path;paint();
    }
   }
   if(start===next||!center||matchMedia('(prefers-reduced-motion: reduce)').matches||Math.hypot(start[0]-next[0],start[1]-next[1])>800)return;
   const began=performance.now();
   function tick(now){
    const t=Math.min(1,(now-began)/1400);
    rider=start.map((v,i)=>v+(next[i]-v)*t);draw();
    if(t<1)frame=requestAnimationFrame(tick);
   }
   tick(began);
  }
  function pan(x,y){if(!center)return;manual=true;center=[center[0]-x/zoom,center[1]+y/zoom];paint()}
  function scale(f){manual=true;zoom=clamp(zoom*f);paint()}
  const buttons=root.querySelectorAll('button');
  buttons[0].onclick=()=>scale(1.5);buttons[1].onclick=()=>scale(1/1.5);buttons[2].onclick=fit;
  canvas.onkeydown=e=>{
   const delta={ArrowRight:[-36,0],ArrowLeft:[36,0],ArrowDown:[0,-36],ArrowUp:[0,36]}[e.key];
   if(delta){e.preventDefault();pan(...delta)}
  };
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY]};
  canvas.onpointermove=e=>{if(drag){pan(e.clientX-drag[0],e.clientY-drag[1]);drag=[e.clientX,e.clientY]}};
  canvas.onlostpointercapture=()=>drag=null;
  const resize=new ResizeObserver(()=>{if(!root.hidden)manual?paint():fit()});resize.observe(canvas);
  function hide(){stamp++;route=[];center=null;cancelAnimationFrame(frame);root.hidden=true;rider=null;manual=false;ctx.clearRect(0,0,canvas.width,canvas.height)}
  function label(text){root.querySelector('.prediction').textContent=text}
  return {root,hide,label,animate(point){rider=point;draw()},destroy(){hide();resize.disconnect();root.remove()},async update(fix){
   if(!fix.drop)return hide();
   if(!fix.mode&&mode==="Live GPS"&&!root.hidden&&goal&&rider&&goal[0]===fix.drop[0]&&goal[1]===fix.drop[1]&&
      rider[0]===goal[0]+fix.east&&rider[1]===goal[1]+fix.north)return;
   const key=++stamp;
   try{data=await load()}catch{return hide()}
   if(key!==stamp||!root.isConnected)return;
   const nextMode=fix.mode||'Live GPS';
   if(mode!==nextMode){cancelAnimationFrame(frame);rider=null;manual=false}
   mode=nextMode;kitchen=fix.kitchen;
   root.querySelector('.mode').textContent=mode;
   root.querySelector('.mapKey span').hidden=mode==='Order route';
   goal=fix.drop;route=fix.route?.path||[];root.hidden=false;
   const text=root.querySelector('.prediction');
   text.textContent=fix.route?.summary||'No nearby connected road. Showing direct distance only.';
   root.dataset.metres=fix.route?.metres??'';
   move(fix.start||[goal[0]+fix.east,goal[1]+fix.north]);return true;
  }};
 };
}
