// Run from the project root:  node tests/frontend_logic.test.js
const fs=require('fs'), vm=require('vm');
const legal=JSON.parse(require('child_process').execSync(`python3 -c "import json,importlib.util as u;s=u.spec_from_file_location('lc','backend/app/legal_content.py');m=u.module_from_spec(s);s.loader.exec_module(m);print(json.dumps({'terms':m.TERMS_V1,'privacy':m.PRIVACY_V1}))"`).toString());
function stubEl(id){ return {id,checked:false,disabled:false,value:'',innerHTML:'',textContent:'',style:{},_l:{},
  classList:{add(){},remove(){},toggle(){}}, addEventListener(e,f){(this._l[e]=this._l[e]||[]).push(f)},
  querySelector(){return reg['submitbtn']||stubEl('x')}, setAttribute(){}, remove(){}, scrollIntoView(){}}; }
function run(path, extra){
  const reg={}; global.reg=reg;
  const doc={ getElementById:id=>reg[id]||(reg[id]=stubEl(id)), querySelector:s=>({value:'parent'}), createElement:()=>stubEl('c'), body:{appendChild(){}}, addEventListener(){}, title:'' ,
    querySelectorAll:()=>[] };
  const ctx={document:doc, location:Object.assign({pathname:path,search:'',hash:'',href:'',replace(){}},extra||{}), URLSearchParams, setTimeout, clearTimeout, console,
    fetch:async(u)=>({ok:true,status:200,json:async()=>{ if(u.includes('/api/policies/current')) return {terms:{version:'1.0'},privacy:{version:'1.0'}}; const t=u.includes('privacy')?'privacy':'terms';
       return {title:t,version:'1.0',published_at:'2026-12-20T00:00:00Z',is_current:true,change_summary:null,body:legal[t]+'\n## 99. Inject\n<script>alert(1)</script> **bold**'};}}),
    navigator:{}, isSecureContext:false, window:{}, Date, Math, JSON, Object, Promise, encodeURIComponent, RegExp};
  ctx.window=ctx; vm.createContext(ctx);
  vm.runInContext(fs.readFileSync('frontend/static/js/common.js','utf8'),ctx);
  return {ctx,reg,doc};
}
// 1. register gating
let {ctx,reg}=run('/register');
reg.yr=stubEl('yr'); reg.card=stubEl('card'); reg.featbar=stubEl('featbar');
vm.runInContext(fs.readFileSync('frontend/static/js/auth.js','utf8'),ctx);
const btn=reg['submitbtn'], t=reg['acc_t'], p=reg['acc_p'];
const fire=(el)=> (el._l.change||[]).forEach(f=>f());
let r=[];
r.push(['button disabled initially', btn.disabled===true]);
r.push(['boxes not preselected', t.checked===false && p.checked===false]);
t.checked=true; fire(t); r.push(['terms only -> still disabled', btn.disabled===true]);
t.checked=false; p.checked=true; fire(p); fire(t); r.push(['privacy only -> still disabled', btn.disabled===true]);
t.checked=true; fire(t); r.push(['both -> enabled', btn.disabled===false]);
p.checked=false; fire(p); r.push(['untick one -> disabled again', btn.disabled===true]);
const html=reg['card'].innerHTML;
r.push(['terms+privacy links present', html.includes('href="/terms"')&&html.includes('href="/privacy"')&&html.includes('Terms of Service')&&html.includes('Privacy Policy')]);
r.push(['checkboxes unchecked in markup', !/id="acc_[tp]"[^>]*checked/.test(html)]);
// 2. legal renderer
(async()=>{
  for (const [path,type] of [['/terms','terms'],['/privacy','privacy']]){
    const x=run(path); x.reg.yr=stubEl('yr'); x.reg.toc=stubEl('toc'); x.reg.doc=stubEl('doc'); x.reg['nav-terms']=stubEl('n'); x.reg['nav-privacy']=stubEl('n2'); x.reg.prt=stubEl('prt');
    vm.runInContext(fs.readFileSync('frontend/static/js/legal.js','utf8'),x.ctx);
    await new Promise(r=>setTimeout(r,50));
    const d=x.reg.doc.innerHTML, toc=x.reg.toc.innerHTML;
    r.push([type+': renders headings/lists', (d.match(/<h2 /g)||[]).length>=15 && d.includes('<ul>') && toc.includes('href="#s1"')]);
    r.push([type+': script tag escaped (XSS)', !d.includes('<script>') && d.includes('&lt;script&gt;') && d.includes('<b>bold</b>')]);
  }
  let bad=0; for(const [n,ok] of r){ console.log((ok?'PASS ':'FAIL ')+n); if(!ok) bad++; }
  process.exit(bad?1:0);
})();
