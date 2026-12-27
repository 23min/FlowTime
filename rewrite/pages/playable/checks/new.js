
require('./shot.js')(async p=>{const ok=(n,c,x='')=>console.log(c?'ok  ':'FAIL',n,x);
 await p.click('#scheme');ok('picker opens',await p.locator('#schemes').isVisible());
 for(const k of ['paper','night','strudel','ember','violet','graphite']){await p.click('#scheme-'+k);const r=await p.evaluate(()=>[demo.scheme,getComputedStyle(document.body).backgroundColor,document.getElementById('scheme').textContent]);ok('scheme '+k,r[0]===k,r.slice(1).join(' '))}
 await p.click('#scheme-night');await p.keyboard.press('Escape');ok('escape closes it',!(await p.locator('#schemes').isVisible()));await p.reload();await p.waitForTimeout(900);ok('scheme is remembered',await p.evaluate(()=>demo.scheme==='night'));
 for(const m of ['scheme','sound']){await p.click('#'+m);const o=await p.locator(`#${m}s`).isVisible();const o2=await p.locator(m==='sound'?'#schemes':'#sounds').isVisible();await p.mouse.click(700,75);ok(m+' menu opens alone and closes on a click elsewhere',o&&!o2&&!await p.locator(`#${m}s`).isVisible())}
await p.click('#tune-market');await p.waitForTimeout(300);ok('big system starts small',await p.evaluate(()=>demo.small&&demo.open==='tokens'));
 const c=async n=>{const b=await p.locator('#patch').boundingBox();const s=await p.evaluate(n=>({...demo.at(n),k:demo.scale}),n);return[b.x+(s.x+40)*s.k,b.y+(s.y+12)*s.k]};
 await p.mouse.click(...await c('bank'));ok('click opens a module',await p.evaluate(()=>demo.open==='bank'));await p.waitForTimeout(200);
 const a=await c('stock');await p.mouse.move(...a);await p.mouse.down();await p.mouse.move(a[0]+40,a[1]+60,{steps:5});await p.mouse.up();ok('dragging moves without opening',await p.evaluate(()=>demo.open==='bank'));
 await p.mouse.click(...await c('bank'));ok('click again closes',await p.evaluate(()=>demo.open===null));
 await p.click('#size');ok('full size works on the big one',await p.evaluate(()=>!demo.small));await p.waitForTimeout(300);await p.click('#tune-checkout');await p.click('#size');await p.waitForTimeout(500);ok('small size works on the web shop',await p.evaluate(()=>demo.small));await p.evaluate(()=>demo.paint('ember'));await p.waitForTimeout(900);await p.screenshot({path:'out/small-shop.png'});
 const f=await p.evaluate(async()=>{document.getElementById('tune-market').click();await new Promise(r=>setTimeout(r,2500));return new Promise(d=>{let n=0,t=performance.now();const g=()=>{if(++n===60)d((performance.now()-t)/60);else requestAnimationFrame(g)};g()})});console.log('ms per frame, 26 modules, software rendering',f.toFixed(1));
},{width:1440,height:900});