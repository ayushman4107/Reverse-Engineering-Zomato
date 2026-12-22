const {chromium}=require('playwright'),assert=require('node:assert/strict');
const input=JSON.parse(require('fs').readFileSync(0,'utf8'));
const urls=input.urls||input;
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const ctx=await browser.newContext({viewport:{width:390,height:844}});
  ctx.setDefaultTimeout(15000);
  const errors=[];
  async function separate(width){
   const context=await browser.newContext({viewport:{width,height:844}});
   context.setDefaultTimeout(18000);
   context.on('page',p=>p.on('pageerror',e=>errors.push(e.stack||e.message)));
   return context.newPage();
  }
  const pages=[];
  for(const link of urls){
   const p=input.urls&&pages.length?await separate(pages.length===1?1100:390):await ctx.newPage();pages.push(p);
   p.on('pageerror',e=>errors.push(e.stack||e.message));
   await p.goto(link);
   assert(!p.url().includes('#'));
   if(input.urls){
    const i=pages.length-1;
    if(i===0){
     await p.evaluate(async()=>{const image=new Image();image.src='/dishes.png';await image.decode()});
     await p.screenshot({path:require('path').join(__dirname,'../../rendered/sign-in.png')});
    }
    await p.click('#toggle');
    await p.fill('[name=name]',['Arya','Bowl staff','Sam'][i]);
    await p.fill('[name=username]','local'+i);
    await p.fill('[name=password]',input.secret);
    if(i)await p.fill('[name=invite]',input.invites[i]);
    await p.click('#submit');
    await p.waitForURL('**/app');
   }
  }
  const [a,k,r]=pages;
  if(input.automatic){
   for(const p of pages)await p.waitForFunction(()=>window.liveConnected===true);
   console.log('Authenticated live streams connected on three origins.');
  }
  const click=(p,name)=>p.click('[data-action="'+name+'"]');
  const shot=(p,role)=>input.urls?Promise.resolve():p.screenshot({path:require('path').join(__dirname,role+'.png')});
  await a.waitForSelector('[data-test=open-1]');
  await a.evaluate(async()=>{const image=new Image();image.src='/dishes.png';await image.decode()});
  await shot(a,'home');
  if(process.env.CHECK_HOME){
   await a.locator('.feature').click();
   await a.waitForSelector('#menu:not([hidden])');
   await a.click('#back');
   const assertFit=async()=>assert(await a.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   for(const width of [320,390,1280]){
    await a.setViewportSize({width,height:844});
    await assertFit();
    assert.equal(await a.locator('nav [aria-current=page]').count(),1);
    await a.screenshot({path:require('path').join(__dirname,'../../rendered/home-'+width+'.png')});
   }
  }
  await a.setViewportSize({width:320,height:780});
  assert(await a.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await a.setViewportSize({width:390,height:844});
  if(process.env.CHECK_HOME){
   await a.fill('#search','pep');
   await a.getByRole('button',{name:'Pepper noodles',exact:true}).click();
   assert.equal(await a.locator('.restaurant').count(),1);
   await a.fill('#search','');
   await a.locator('#matches').getByText('Clear history').click();
   await a.click('#vegetarian');
   await a.click('[data-test=open-1]');
   assert.equal(await a.locator('#menu article').count(),1);
   await a.click('#back');
   await a.click('#vegetarian');
   await a.click('#budget');
   await a.selectOption('#cuisine','noodles');
   await a.getByText('Clear filters',{exact:true}).click();
   if(input.automatic){
    await a.selectOption('#sort','personal');
    if(!(await a.locator('#reason').innerText()).includes('Recent meals'))throw Error('missing reason');
    await a.selectOption('#sort','popular');
    if(!(await a.locator('#reason').innerText()).includes('Too few'))throw Error('false popularity');
   }
   await a.selectOption('#sort','price');
   assert.equal(await a.locator('.restaurant').first().getAttribute('data-test'),'open-1');
   await a.selectOption('#sort','nearest');
  }
  await a.fill('#search','noodles');
  assert.equal(await a.locator('.restaurant').count(),1);
  await a.fill('#search','');
  await a.click('[data-test=open-1]');
  if(process.env.CHECK_HOME){
   const capture=name=>a.screenshot({path:require('path').join(__dirname,'../../rendered/'+name+'.png')});
   await capture('restaurant');
   await a.click('[data-test=customize]');
   await a.check('input[value=Hot]');
   await a.check('#extra');
   await capture('dish');
   await a.click('[data-test=save-options]');
   await a.click('#shortcut');
   await a.locator('#basket .entry').filter({hasText:'Regular bowl'}).getByText('Hot',{exact:true}).waitFor();
   await a.locator('#basket').getByText('Cucumber salad',{exact:true}).waitFor();
   await a.click('[data-test=coupon]');
   await a.selectOption('#choice-method','Card');
   await a.selectOption('#choice-drop','Meet outside');
   await a.click('[data-test=review]');
   await a.locator('[data-test=buy]').filter({hasText:'265'}).waitFor();
   await a.screenshot({path:require('path').join(__dirname,'../../rendered/checkout.png'),fullPage:true});
   await a.click('[data-test=adjust]');
   await a.click('[data-test=cart-1-side-minus]');
   await a.getByText('Cart (1)',{exact:true}).waitFor();
   await a.click('[data-page=browse]');
  }else await a.click('[data-test=menu-1-main-add]');
  await a.waitForSelector('#shortcut:not([hidden])');
  await shot(a,'menu');
  await a.click('#shortcut');
  await a.click('[data-test=review]');
  await a.waitForSelector('[data-test=buy]');
  await shot(a,'cart');
  if(input.urls){
   const peer=await separate(360);
   await peer.goto(urls[0]);
   await peer.fill('[name=username]','local0');
   await peer.fill('[name=password]',input.secret);
   await peer.click('#submit');
   await peer.waitForSelector('[data-test=open-1]');
   await peer.click('[data-page=cart]');
   await peer.click('[data-test=cart-1-main-plus]');
   await peer.getByText('Cart (2)',{exact:true}).waitFor();
   await a.bringToFront();
   await a.getByText('Your cart changed in another session. Review the updated total.').waitFor();
   assert.equal(await a.locator('[data-test=buy]').count(),0);
   await a.click('[data-test=cart-1-main-minus]');
   await a.click('[data-test=review]');
   await a.waitForSelector('[data-test=buy]');
   await peer.bringToFront();
   await peer.getByText('Cart (1)',{exact:true}).waitFor();
   await peer.close();
   console.log('Independent customer profiles converged and retired the stale bill.');
   await k.click('#manage');
   await k.click('[data-sku=main]');
   await k.fill('[name=price]','250');
   await k.click('#saveItem');
   await k.getByText(/INR 250/).waitFor();
   await k.setViewportSize({width:1040,height:660});
   await k.screenshot({path:require('path').join(__dirname,'../../rendered/menu.png')});
   await k.click('#tickets');
   if(input.automatic){
    await a.bringToFront();
    await a.getByText(/Menu availability changed/).waitFor();
    assert.equal(await a.locator('[data-test=buy]').count(),0);
   }else{
    // Polling may already have retired the offer while the kitchen was editing.
    await a.evaluate(()=>document.querySelector('[data-test=buy]')?.click());
    await a.getByText(/restaurant changed its menu|Menu availability changed/).waitFor();
    assert.equal(await a.locator('[data-test=buy]').count(),0);
   }
   await a.click('[data-test=review]');
   await a.locator('[data-test=buy]').filter({hasText:'280'}).waitFor();
  }
  await a.click('[data-test=buy]');
  await a.getByText('Waiting for confirmation').waitFor();
  await a.reload();
  await a.click('[data-page=orders]');
  await a.getByText('Waiting for confirmation').waitFor();
  assert.equal(await a.locator('#profiles,[data-test="advance"],[data-action]').count(),0);
  if(input.automatic){
   const preview=a.locator('#routeMap');
   await preview.getByText('Order route').waitFor();
   await a.clock.install();
   await a.getByRole('button',{name:/Simulate delivery/}).click();
   await preview.getByText('Simulation',{exact:true}).waitFor();
   await preview.getByText(/Heading to kitchen/).waitFor();
   const before=await preview.locator('canvas').screenshot();
   await a.clock.fastForward(25000);
   await preview.getByText(/Collecting order/).waitFor();
   assert(!before.equals(await preview.locator('canvas').screenshot()));
   await a.clock.fastForward(12000);
   await preview.getByText(/Heading to drop-off/).waitFor();
   await a.clock.fastForward(25000);
   await preview.getByText(/Simulation complete/).waitFor();
   await a.getByRole('button',{name:'Exit simulation'}).click();
   await preview.getByText('Order route').waitFor();
   await a.getByText('Waiting for confirmation').waitFor();
   console.log('Route preview, animated pickup, simulated ETA, arrival and exit passed.');
  }
  await k.waitForSelector('[data-action=accept]');
  if(process.env.CHECK_HOME)await k.getByText(/Regular bowl - Hot/).waitFor();
  await k.setViewportSize({width:1100,height:650});await shot(k,'kitchen');
  if(input.automatic&&process.env.CHECK_HOME){
   await k.selectOption('#jobs article select','15');
   await k.screenshot({path:require('path').join(__dirname,'../../rendered/kitchen.png')});
  }
  await click(k,'accept');
  if(input.automatic&&process.env.CHECK_HOME)await k.getByText(/15 min .your estimate/).waitFor();
  if(input.urls){
   await r.getByRole('button',{name:'Go online'}).click();
   await r.waitForSelector(input.automatic?'[data-action=arrive]':'[data-action=assign]');
   if(input.automatic){
    await r.getByText(/Regular bowl/).waitFor();
    await k.getByText('Partner assigned').waitFor();
    await a.getByText('Delivery partner assigned').waitFor();
    const earlier=await r.evaluate(async()=> (await (await api('state')).json()).jobs[0]);
    r.once('dialog',dialog=>dialog.accept());
    await click(r,'release');
    await r.getByRole('button',{name:'Go online'}).waitFor();
    await k.getByText('Finding a delivery partner').waitFor();
    await a.getByText('Finding a delivery partner').waitFor();
    await r.getByRole('button',{name:'Go online'}).click();
    await r.waitForSelector('[data-action=arrive]');
    await r.evaluate(async old=>{
     await sync({kind:'arrive',order:old.id,revision:old.revision},old.assignment);
     const current=(await (await api('state')).json()).jobs[0];
     if(current.assignment===old.assignment||!current.actions.includes('arrive'))throw Error('Old arrival applied');
    },earlier);
    console.log('Stale arrival did not transfer to a new assignment.');
    await r.context().grantPermissions(['geolocation']);
    await r.context().setGeolocation({latitude:28.6139,longitude:77.209,accuracy:10});
    await r.getByRole('button',{name:'Share GPS'}).click();
    await r.getByText(/GPS updated at/).waitFor();
    await k.getByText('Pickup reassigned').waitFor();
    await a.getByText('Pickup reassigned').waitFor();
    console.log('Release and return to the queue visible across three apps.');
   }else await r.screenshot({path:require('path').join(__dirname,'../../rendered/offer.png')});
  }
  if(!input.automatic)await click(r,'assign');
  if(process.env.CHECK_HOME)await r.getByText('Delivery note: Meet outside',{exact:true}).waitFor();
  await click(r,'arrive');
  await r.getByText(/Waiting for the kitchen/).waitFor();
  if(input.automatic&&process.env.CHECK_HOME)await a.locator('.deliveryWindow').waitFor();
  await click(k,'ready');
  await click(r,'pickup');
  await r.waitForSelector('[data-action=deliver]');
  await shot(r,'rider');
  if(process.env.CHECK_HOME){
   await r.setViewportSize({width:390,height:920});
   await r.evaluate(()=>window.scrollTo(0,0));
   await r.screenshot({path:require('path').join(__dirname,'../../rendered/rider-trip.png')});
  }
  await a.bringToFront();
  await a.getByText('On the way',{exact:true}).waitFor();
  await shot(a,'customer');
  if(input.automatic){
   await r.context().setGeolocation({latitude:28.6139,longitude:77.216,accuracy:10});
   try{await a.locator('#progressGPS').filter({hasText:'km east'}).waitFor()}
   catch(error){
    console.log('Rider status',await r.locator('#gps').innerText(),'Buyer status',await a.locator('#progressGPS').innerText());
    throw error;
   }
   const map=a.locator('#routeMap');
   await map.waitFor();
   await map.getByRole('button',{name:'Zoom in'}).click();
   await map.locator('canvas').press('ArrowLeft');
   await map.getByRole('button',{name:'Fit delivery'}).click();
   await map.locator('.prediction').filter({hasText:'by road'}).waitFor();
   const distance=Number(await map.getAttribute('data-metres'));
   assert(distance>600);
   await a.waitForTimeout(1500);
   const destination=require('path').join(__dirname,'../../rendered');
   require('fs').mkdirSync(destination,{recursive:true});
   if(process.env.CHECK_HOME){
    await a.setViewportSize({width:390,height:1100});
    await a.evaluate(()=>document.querySelector('#trip').scrollIntoView({block:'start'}));
    await a.locator('#trip').screenshot({path:require('path').join(destination,'tracking.png')});
    await a.setViewportSize({width:390,height:844});
   }
   await map.screenshot({path:require('path').join(destination,'delivery.png')});
   await r.context().setGeolocation({latitude:28.6139,longitude:77.2172,accuracy:10});
   await a.waitForFunction(m=>{const d=Number(document.querySelector('#routeMap')?.dataset.metres);return d>0&&d<m},distance);
   console.log('Street map and updated road distance verified.');
   await r.context().setGeolocation({latitude:28.6139,longitude:77.2100,accuracy:10});
   await map.locator('.prediction').filter({hasText:'Near drop-off'}).waitFor();
   await a.getByText('On the way',{exact:true}).waitFor();
   assert.equal(await map.getAttribute('data-metres'),'0');
   console.log('Near drop-off cleared the ETA without closing the order.');
   await r.getByRole('button',{name:'Stop sharing'}).click();
   await a.locator('#progressGPS').filter({hasText:'Waiting for a recent'}).waitFor();
   await map.getByText('Order route').waitFor();assert(!await map.getByText('● Partner').isVisible());
   console.log('GPS movement and withdrawal reached the customer.');
   await a.route('**/events',route=>route.abort());
   await a.reload();
   await a.click('[data-page=orders]');
   await a.getByText('On the way',{exact:true}).waitFor();
   assert(!await a.evaluate(()=>window.liveConnected));
  }
  await click(r,'deliver');
  if(input.automatic&&process.env.CHECK_HOME){
   await k.bringToFront();
   await r.locator('#runs summary').filter({hasText:'35'}).waitFor();
   await k.locator('#sales summary').filter({hasText:'250'}).waitFor();
   await a.bringToFront();
  }
  if(input.urls){
   await r.getByRole('button',{name:'Go offline'}).click();
   await r.getByText('Ready to deliver?').waitFor();
  }
  await a.locator('#trip h2').getByText('Delivered',{exact:true}).waitFor();
  if(process.env.CHECK_HOME){
   await a.click('[data-test=stars-4]');
   await a.fill('#feedback','Great spice level');
   await a.click('[data-test=submit-rating]');
   await a.getByText('Thanks for rating your meal').waitFor();
   await a.locator('#trip').screenshot({path:require('path').join(__dirname,'../../rendered/rating.png')});
  }
  if(input.automatic){
   await a.unroute('**/events');
   await a.waitForFunction(()=>window.liveConnected===true);
   console.log('Customer tracked delivery without stream and reconnected.');
  }
  for(const p of pages){
   await p.setViewportSize({width:320,height:800});
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  if(input.urls){
   const b=await ctx.newPage();
   await b.goto(urls[0]);
   await b.fill('[name=username]','local0');
   await b.fill('[name=password]',input.secret);
   await b.click('#submit');
   await b.waitForURL('**/app');
   await b.click('[data-page=orders]');
   await b.locator('#trip h2').getByText('Delivered',{exact:true}).waitFor();
   if(process.env.CHECK_HOME)await b.getByText('Thanks for rating your meal').waitFor();
   await b.click('#account summary');
   await b.getByRole('button',{name:'Sign out everywhere'}).click();
   await Promise.all([a.waitForURL(urls[0]),b.waitForURL(urls[0])]);
   assert(!await a.locator('#trip').count());
   assert.equal(await k.locator('#account').count(),1);
   console.log('Signed in on two tabs. Sign out everywhere removed both customer views.');
  }
  assert.deepEqual(errors,[]);
  console.log('Three portals passed checkout, reload, acceptance, arrival, handoff, delivery, automatic tracking and narrow widths');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
