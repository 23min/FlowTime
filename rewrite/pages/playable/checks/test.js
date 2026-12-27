require('./shot.js')(async p=>{
 const ok=(n,c,x='')=>console.log(c?'ok  ':'FAIL',n,x); const v=()=>p.evaluate(()=>demo.cm.getValue());
 const pos=async(name,dx,dy)=>{const b=await p.locator('#patch').boundingBox();const s=await p.evaluate(n=>({...demo.at(n),k:demo.scale}),name);return[b.x+(s.x+dx)*s.k,b.y+(s.y+dy)*s.k]};
 const drag=async(a,b)=>{await p.mouse.move(...a);await p.mouse.down();await p.mouse.move((a[0]+b[0])/2,(a[1]+b[1])/2,{steps:4});await p.mouse.move(...b,{steps:4});await p.mouse.up();await p.waitForTimeout(150)};
 const wait=async()=>{for(let i=0;i<100&&await p.evaluate(()=>demo.jobs);i++)await p.waitForTimeout(100)};
 const t0=Date.now();await p.click('#reset');await wait();
 if(process.env.PART!=='B'){
 // servers dial of pricing: first of 5 dials
 const MW=184,gap=34;let a=await pos('pricing',MW/2-2*gap,104);const tog=async(n,fn)=>{const h=await p.evaluate(([n,fn])=>{const h=demo.hits.find(h=>h.type==='toggle'&&h.name===n&&h.fn===fn);return{x:(h.x+h.w/2)*demo.scale,y:(h.y+h.h/2)*demo.scale}},[n,fn]);const b=await p.locator('#patch').boundingBox();return[b.x+h.x,b.y+h.y]};
 await drag(a,[a[0],a[1]-45]);let s=await v();ok('dial rewrites the score',/service\((3\d|4\d)\)\.takes\("150ms"\)/.test(s),s.match(/pricing: service\(\d+\)/)[0]+' lost '+(await p.evaluate(()=>demo.out.lost)).toFixed(3));
 await p.click('#undo');ok('undo restores in one press',(await v()).includes('pricing: service(24)'));
 // step bar
 a=await pos('orders',9+(MW-18)*(4.5/12),75);await drag(a,[a[0],a[1]-8]);s=await v();ok('bar rewrites one number',!s.includes('70 70 70 70'),s.match(/demand\("(.*?)"/)[1]);await p.click('#reset');
 // toggles
 a=await tog('pricing','breaker');await p.mouse.click(...a);s=await v();ok('breaker switch adds a call',s.includes('.breaker(0.5)'));await p.waitForTimeout(100);a=await tog('pricing','breaker');await p.mouse.click(...a);ok('and removes it',!(await v()).includes('breaker'));
 // wire: cart -> mail
 await drag(await pos('cart',MW,30),await pos('mail',60,60));s=await v();ok('cable adds a target',/bank, mail/.test(s),(s.match(/cart:.*/)||[])[0]);
 await p.click('#undo');
 // loop refused
 await drag(await pos('bank',MW,30),await pos('gateway',60,60));s=await v();ok('a loop is refused and undone',!/bank:.*gateway/.test(s),await p.locator('#error').textContent());
 // cut cable orders->gateway at midpoint: hover then click
 {const A=await pos('cart',MW,30),B=await pos('bank',0,30);const m=await p.evaluate(()=>0)||[(A[0]+B[0])/2,(A[1]+B[1])/2+14];await p.mouse.move(...m);await p.waitForTimeout(200);await p.mouse.move(m[0]+1,m[1]);await p.waitForTimeout(100);await p.mouse.click(...m);s=await v();ok('clicking a cable unplugs it',!/to\("bank"\)/.test(s),(s.match(/cart:.*/)||[])[0]);await p.click('#undo')}
 // error keeps playing
 await p.evaluate(()=>{const i=demo.cm.getValue().indexOf('150ms');demo.cm.replaceRange('oops',demo.cm.posFromIndex(i),demo.cm.posFromIndex(i+5))});ok('bad edit keeps the last model',await p.evaluate(()=>!!demo.err&&!!demo.out),await p.locator('#error').textContent());await p.click('#undo');ok('recovers',await p.evaluate(()=>!demo.err));
 // add service
 await p.click('#add');ok('add a service',await p.evaluate(()=>!!demo.spots.extra1));await p.click('#reset');await wait();
 // spectrogram click
 {const b=await p.locator('#strip').boundingBox();await p.mouse.move(b.x+400,b.y+70+20+26+20);await p.waitForTimeout(150);await p.mouse.click(b.x+400,b.y+70+20+26+20);s=await v();ok('picking a row sets the dial',!s.includes('pricing: service(24)'),s.match(/pricing: service\(\d+\)/)[0]+' lost '+(await p.evaluate(()=>demo.out.lost)).toFixed(3));}
 }
 if(process.env.PART!=='A'){
 // every "try"
 for(const k of (process.env.TUNES||'checkout,calls,parcels,market').split(',')){await p.click('#tune-'+k);await wait();const n=await p.locator('#tries button').count();for(let i=0;i<n;i++){await p.click('#try-'+i);await p.waitForTimeout(2600);const r=await p.evaluate(()=>[demo.out.lost,demo.base.lost,demo.out.meanLine,demo.base.meanLine,demo.err?.message]);ok(k+' try '+i,!r[4]&&(r[0]<r[1]||r[2]<r[3]),r.slice(0,4).map(x=>+x.toFixed(3)).join(' ')+' pressed='+await p.locator('#try-'+i).getAttribute('aria-pressed'));await p.click('#reset')}}
 }
 // rings agree with a direct run
 await p.click('#tune-checkout');await wait();ok('ring equals a direct run',await p.evaluate(()=>{const r=demo.rings['pricing servers'];const m=demo.model;return Math.abs(r.v[22]-FT.run(m,{name:'pricing',key:'servers',value:58}).lost*1.5)<1e-9}));
 const f=await p.evaluate(()=>new Promise(d=>{let n=0,t=performance.now();const g=()=>{if(++n===60)d((performance.now()-t)/60);else requestAnimationFrame(g)};g()}));console.log('ms per frame (software rendering)',f.toFixed(1));
});
