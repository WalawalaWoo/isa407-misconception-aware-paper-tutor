const fs = require('fs');

function match(el, sel){
  if(sel.startsWith('#')) return el.id===sel.slice(1);
  if(sel.startsWith('.')) return (el.className||'').split(/\s+/).includes(sel.slice(1)) || (el.classList&&el.classList.contains(sel.slice(1)));
  return (el.tagName||'').toLowerCase()===sel.toLowerCase();
}
function findAllIn(root,sel){
  let out=[];
  (function walk(n){for(const c of (n.children||[])){if(match(c,sel))out.push(c);walk(c);}})(root);
  return out;
}
function makeEl(id){
  const el={
    id:id||'',tagName:'DIV',dataset:{},style:{},children:[],parentNode:null,
    _text:'',_html:'',attributes:{},hidden:false,disabled:false,value:'',title:'',className:'',
    classList:{_s:new Set(),add(c){this._s.add(c);},remove(c){this._s.delete(c);},contains(c){return this._s.has(c);},
      toggle(c){if(this._s.has(c)){this._s.delete(c);return false;}this._s.add(c);return true;}},
    handlers:{},addEventListener(ev,fn){this.handlers[ev]=fn;},
    setAttribute(k,v){this.attributes[k]=v;},getAttribute(k){return this.attributes[k];},
    appendChild(c){this.children.push(c);c.parentNode=this;return c;},
    remove(){if(this.parentNode){const i=this.parentNode.children.indexOf(this);if(i>=0)this.parentNode.children.splice(i,1);}},
    querySelector(sel){return findAllIn(this,sel)[0]||null;},
    querySelectorAll(sel){return findAllIn(this,sel);},
    scrollIntoView(){},focus(){},click(){if(this.handlers.click)this.handlers.click();},
    closest(sel){let n=this;while(n){if(match(n,sel))return n;n=n.parentNode;}return null;},
    get textContent(){return this._text;},set textContent(v){this._text=String(v);this.children=[];},
    get innerHTML(){return this._html;},set innerHTML(v){this._html=String(v);},
  };
  return el;
}

const registry={};
['run','clear','question','papers','examples','systems','answers','result-head','q-echo','empty-state',
 'm-papers','m-chunks','m-model'].forEach(id=>registry[id]=makeEl(id));
registry['result-head'].hidden=true;
const SYS_BTNS=['s0','s1','s2','s3'].map(s=>{const b=makeEl('btn-'+s);b.dataset.sys=s;b.attributes['aria-pressed']=String(s==='s1');return b;});
let CHIPS=[];

global.document={
  documentElement:{lang:''},
  getElementById:id=>registry[id]||(registry[id]=makeEl(id)),
  createElement:tag=>{const e=makeEl('');e.tagName=tag.toUpperCase();return e;},
  querySelectorAll:sel=> sel==='.sys-opt'?SYS_BTNS : sel==='.chip'?CHIPS : [],
  querySelector:sel=>{
    if(sel==='.status-tag.loading') return findAllIn(registry.answers,'.status-tag').filter(e=>e.classList.contains('loading'))[0]||null;
    return null;
  },
  addEventListener(){},
};
global.fetch=function(url,opts){
  if(url==='/api/papers') return Promise.resolve({json:()=>Promise.resolve({papers:[
    {paper_id:'paper_01',title:'Set Selection for RAG',venue:'ACL',year:2025,
     examples:[
       {id:'x',question:'What property should retrieved passages have?',question_type:'factual',tone:'na',answerable:true},
       {id:'y',question:'Does this always hold?',question_type:'misconception',tone:'confident',answerable:true},
       {id:'z',question:'Unknown thing?',question_type:'factual',tone:'na',answerable:false}]}
    ]})});
  if(url==='/api/health') return Promise.resolve({json:()=>Promise.resolve({chunks:295,model:'deepseek-flash'})});
  if(url==='/api/ask'){
    const body=JSON.parse(opts.body);
    return Promise.resolve({ok:true,json:()=>Promise.resolve({
      system:body.system,paper_id:body.paper_id,question:body.question,
      answer:'The passages should form a comprehensive set [E1] and be concise [E2].',
      evidence:[
        {label:'E1',chunk_id:'c1',page_start:1,page_end:1,text:'collectively form a comprehensive set',score:0.5},
        {label:'E2',chunk_id:'c2',page_start:2,page_end:2,text:'relevance and conciseness',score:0.4}
      ],
      claims:[],claim_verdicts:[],elapsed_ms:1800,model:'deepseek-flash'
    })});
  }
  return Promise.reject(new Error('bad url '+url));
};
global.window=global;

const js=fs.readFileSync('D:/APP/Work Buddy/缓存/2026-12-07-18-40-06/eval_replay/_ui_check.js','utf8');
eval(js);

(async()=>{
  await new Promise(r=>setImmediate(r));
  await new Promise(r=>setImmediate(r));
  console.log('INIT papers rendered:',registry.papers.children.length);
  console.log('INIT examples rendered:',registry.examples.children.length);
  console.log('INIT default s1 pressed:',SYS_BTNS[1].attributes['aria-pressed']);

  registry.question.value='What property should retrieved passages have?';
  registry.run.handlers.click();
  await new Promise(r=>setTimeout(r,30));

  const cols=registry.answers.children;
  console.log('RUN answer columns:',cols.length);
  const col=cols[0];
  const atag=findAllIn(col,'.eref')[0];
  console.log('RUN citation anchor:',!!atag,'href:',atag&&atag.attributes.href,'data-ev:',atag&&atag.dataset.ev);
  const evItems=findAllIn(col,'.ev-item');
  console.log('RUN evidence items:',evItems.length,'ids:',evItems.map(e=>e.id).join(','));
  const toggle=findAllIn(col,'.ev-toggle')[0];
  console.log('RUN evidence toggle:',!!toggle);
  if(toggle){toggle.handlers.click();console.log('RUN toggle open:',toggle.attributes['aria-expanded'],findAllIn(col,'.ev-list')[0].classList.contains('open'));}
  console.log('RUN button restored:',registry.run.disabled===false,JSON.stringify(registry.run.textContent));
  console.log('RUN result head shown:',registry['result-head'].hidden===false);
})().catch(e=>{console.error('TEST ERROR',e);process.exit(1);});
