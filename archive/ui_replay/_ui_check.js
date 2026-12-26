
(function(){
  'use strict';
  var state={papers:[],selected:'paper_01',system:'s1',busy:false,adding:false,seq:0};
  var $=function(id){return document.getElementById(id);};
  var esc=function(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});};
  var NAMES={s0:'直接回答',s1:'标准 RAG',s2:'新手版 RAG',s3:'误解感知 Agent'};

  function init(){
    document.querySelectorAll('.tab').forEach(function(btn){
      btn.addEventListener('click',function(){
        state.system=btn.dataset.sys;
        document.querySelectorAll('.tab').forEach(function(b){b.setAttribute('aria-selected',String(b===btn));});
      });
    });
    $('run').addEventListener('click',send);
    $('question').addEventListener('keydown',function(e){if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();send();}});
    $('clear').addEventListener('click',clearThread);
    $('heroAdd').addEventListener('click',openDrawer);
    $('drawerClose').addEventListener('click',closeDrawer);
    $('backdrop').addEventListener('click',closeDrawer);
    $('fileChip').addEventListener('click',openViewer);
    $('viewerClose').addEventListener('click',closeViewer);
    $('viewerBackdrop').addEventListener('click',closeViewer);
    document.addEventListener('keydown',function(e){
      if(e.key!=='Escape')return;
      if(isViewerOpen())closeViewer();else if(isOpen())closeDrawer();
    });
    $('addForm').addEventListener('submit',addPaper);
    $('pdfFile').addEventListener('change',syncFileDrop);
    loadMeta();
  }

  function isOpen(){return $('drawer').classList.contains('open');}
  function drawerTrigger(){return $('fileChip').hidden?$('heroAdd'):$('fileChip');}
  function openDrawer(){$('drawer').classList.add('open');$('backdrop').classList.add('open');
    $('drawer').setAttribute('aria-hidden','false');$('drawerClose').focus();}
  function closeDrawer(){$('drawer').classList.remove('open');$('backdrop').classList.remove('open');
    $('drawer').setAttribute('aria-hidden','true');drawerTrigger().focus();}

  function loadMeta(){
    fetch('/api/papers').then(function(r){return r.json();}).then(function(d){
      state.papers=d.papers||[];
      if(!state.papers.some(function(p){return p.paper_id===state.selected;})&&state.papers.length)state.selected=state.papers[0].paper_id;
      renderPapers();renderCurrent();renderSuggest();
    }).catch(function(e){
      $('papers').innerHTML='<p class="status-tag err">无法连接后端：'+esc(e.message)+'</p>';
    });
  }
  function refreshPapers(){
    return fetch('/api/papers').then(function(r){return r.json();}).then(function(d){state.papers=d.papers||[];});
  }
  function renderPapers(){
    var box=$('papers');box.innerHTML='';
    state.papers.forEach(function(p){
      var b=document.createElement('button');b.className='paper-opt';b.type='button';
      b.setAttribute('aria-pressed',String(p.paper_id===state.selected));
      var badge=p.source==='user_upload'?'<span class="badge-upload">新上传</span>':'';
      b.innerHTML='<span class="pid">'+esc(p.paper_id.toUpperCase())+badge+'</span>'+
        '<span class="ptitle">'+esc(p.title)+'</span>'+
        '<span class="pvenue">'+esc(p.venue||'—')+' · '+esc(p.year||'—')+' · '+(p.pages||0)+' 页</span>';
      b.addEventListener('click',function(){state.selected=p.paper_id;renderPapers();renderCurrent();renderSuggest();});
      box.appendChild(b);
    });
  }
  function renderCurrent(){
    var p=state.papers.find(function(x){return x.paper_id===state.selected;});
    $('chipName').textContent=p?p.title:'—';
    $('chipSub').textContent=p?((p.venue||'—')+' · '+(p.year||'—')+' · '+(p.pages||0)+' 页'):'—';
  }

  /* Paper text viewer */
  function isViewerOpen(){return $('viewer').classList.contains('open');}
  function openViewer(){
    var p=state.papers.find(function(x){return x.paper_id===state.selected;});
    $('viewerTitle').textContent=p?p.title:'论文原文';
    $('viewerBody').innerHTML='<p class="viewer-loading">正在读取原文…</p>';
    $('viewer').classList.add('open');$('viewerBackdrop').classList.add('open');
    $('viewer').setAttribute('aria-hidden','false');$('viewerClose').focus();
    fetch('/api/paper-text?paper_id='+encodeURIComponent(state.selected))
      .then(function(r){return r.json();})
      .then(function(d){
        if(!d.pages||!d.pages.length){$('viewerBody').innerHTML='<p class="viewer-loading">该论文暂无可读取的正文。</p>';return;}
        var box=document.createElement('div');
        d.pages.forEach(function(pg){
          var sec=document.createElement('section');sec.className='viewer-page';
          var h=document.createElement('h3');h.textContent='第 '+pg.page+' 页';
          var t=document.createElement('p');t.textContent=pg.text||'（空白页）';
          sec.appendChild(h);sec.appendChild(t);box.appendChild(sec);
        });
        $('viewerBody').innerHTML='';$('viewerBody').appendChild(box);
      })
      .catch(function(e){$('viewerBody').innerHTML='<p class="viewer-loading">读取失败：'+esc(e.message)+'</p>';});
  }
  function closeViewer(){$('viewer').classList.remove('open');$('viewerBackdrop').classList.remove('open');
    $('viewer').setAttribute('aria-hidden','true');$('fileChip').focus();}
  function renderSuggest(){
    var box=$('suggest');box.innerHTML='';
    var p=state.papers.find(function(x){return x.paper_id===state.selected;});
    var picks=p&&p.examples?p.examples.slice(0,3):[];
    picks.forEach(function(e){
      var b=document.createElement('button');b.className='chip';b.type='button';
      b.textContent=e.question.length>96?e.question.slice(0,93)+'…':e.question;
      b.title=e.question;
      b.addEventListener('click',function(){$('question').value=e.question;$('question').focus();});
      box.appendChild(b);
    });
  }

  function readFileAsBase64(file){
    return new Promise(function(resolve,reject){
      var reader=new FileReader();
      reader.onload=function(){resolve(String(reader.result).split(',')[1]||'');};
      reader.onerror=function(){reject(reader.error||new Error('read failed'));};
      reader.readAsDataURL(file);
    });
  }
  function setAddStatus(msg,kind){var el=$('addStatus');el.textContent=msg||'';el.className='add-status'+(kind?' '+kind:'');}
  function syncFileDrop(){
    var f=$('pdfFile').files&&$('pdfFile').files[0];
    $('fileDropText').textContent=f?f.name:'点击选择 PDF 文件';
    $('fileDrop').classList.toggle('has-file',!!f);
  }
  function addPaper(e){
    e.preventDefault();if(state.adding)return;
    var file=$('pdfFile').files&&$('pdfFile').files[0];
    if(!file){setAddStatus('请先选择 PDF 文件','err');return;}
    if(file.size>30*1024*1024){setAddStatus('文件超过 30 MB 上限','err');return;}
    state.adding=true;$('addBtn').disabled=true;$('addBtn').textContent='处理中…';setAddStatus('正在读取并切块…');
    readFileAsBase64(file).then(function(data){
      return fetch('/api/papers/add',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({filename:file.name,data:data,title:$('newTitle').value.trim(),
          venue:$('newVenue').value.trim(),year:$('newYear').value.trim()})})
        .then(function(r){return r.json().then(function(d){return {ok:r.ok,data:d};});});
    }).then(function(res){
      if(!res.ok||res.data.error)throw new Error(res.data.error||'添加失败');
      state.selected=res.data.paper.paper_id;
      return refreshPapers().then(function(){
        renderPapers();renderCurrent();renderSuggest();
        setAddStatus('✓ 已添加「'+res.data.paper.title+'」：'+res.data.paper.pages+' 页 / '+res.data.paper.chunks+' 块','ok');
        $('addForm').reset();
        syncFileDrop();
      });
    }).catch(function(err){setAddStatus('添加失败：'+err.message,'err');})
      .finally(function(){state.adding=false;$('addBtn').disabled=false;$('addBtn').textContent='添加到检索库';});
  }

  function clearThread(){
    $('thread').querySelectorAll('.msg').forEach(function(n){n.remove();});
    $('empty').hidden=false;
    $('fileChip').hidden=true;
  }

  function send(){
    if(state.busy)return;
    var q=$('question').value.trim();if(!q)return;
    state.busy=true;$('run').disabled=true;$('run').textContent='发送中';
    $('empty').hidden=true;
    renderCurrent();
    $('fileChip').hidden=false;
    appendUser(q);
    var slot=appendAi(state.system);
    $('question').value='';
    ask(state.system,q,slot);
  }

  function appendUser(q){
    var wrap=document.createElement('div');wrap.className='msg msg-user';
    var bub=document.createElement('div');bub.className='bubble';bub.textContent=q;
    wrap.appendChild(bub);$('thread').appendChild(wrap);scrollDown();
  }
  function appendAi(sys){
    var wrap=document.createElement('div');wrap.className='msg msg-ai';wrap.dataset.system=sys;wrap.id='msg-'+(++state.seq);
    var head=document.createElement('div');head.className='ai-head';
    head.innerHTML='<span class="ai-code">'+sys.toUpperCase()+'</span><span class="ai-name">'+NAMES[sys]+'</span>'+
      '<span class="status-tag loading">生成中</span><span class="ai-time">—</span>';
    var body=document.createElement('div');body.className='answer-text';
    var think=document.createElement('div');think.className='thinking';think.textContent='正在检索原文并生成回答';
    var sk=document.createElement('div');sk.className='skeleton';sk.innerHTML='<span style="width:92%"></span><span style="width:70%"></span>';
    wrap.appendChild(head);wrap.appendChild(think);wrap.appendChild(sk);wrap.appendChild(body);
    $('thread').appendChild(wrap);scrollDown();return wrap;
  }
  function scrollDown(){var t=$('thread');t.scrollTop=t.scrollHeight;}

  function markdownLite(text,sys){
    var out=esc(text);
    out=out.replace(/\[E(\d+)\]/g,function(m,n){
      return '<a class="eref" href="#ev-'+sys+'-'+n+'" data-ev="E'+n+'">[E'+n+']</a>';
    });
    out=out.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
    out=out.replace(/\n{2,}/g,'<br><br>');
    return out;
  }

  function ask(sys,q,slot){
    fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({paper_id:state.selected,question:q,system:sys})})
      .then(function(r){return r.json().then(function(d){return {ok:r.ok,data:d};});})
      .then(function(res){paint(sys,slot,res.data,res.ok);})
      .catch(function(e){paintError(slot,'网络错误：'+e.message);})
      .finally(function(){
        state.busy=false;$('run').disabled=false;$('run').textContent='发送';scrollDown();
      });
  }
  function paintError(slot,msg){
    var tag=slot.querySelector('.status-tag');tag.className='status-tag err';tag.textContent='失败';
    var th=slot.querySelector('.thinking');if(th)th.remove();
    var sk=slot.querySelector('.skeleton');if(sk)sk.remove();
    slot.querySelector('.answer-text').textContent=msg;
  }
  function paint(sys,slot,r,ok){
    if(!ok||r.error){paintError(slot,r.error||'请求失败');return;}
    var tag=slot.querySelector('.status-tag');tag.textContent='完成';
    slot.querySelector('.ai-time').textContent=(r.elapsed_ms/1000).toFixed(1)+'s';
    var th=slot.querySelector('.thinking');if(th)th.remove();
    var sk=slot.querySelector('.skeleton');if(sk)sk.remove();
    var body=slot.querySelector('.answer-text');
    body.innerHTML=markdownLite(r.answer||'（无回答）',sys);

    if(r.claim_verdicts&&r.claim_verdicts.length){
      var audit=document.createElement('div');audit.className='audit';
      audit.innerHTML='<div class="audit-h">主张审查 · Claim audit</div>';
      r.claim_verdicts.forEach(function(v){
        var row=document.createElement('div');row.className='audit-row';
        var vv=String(v.verdict||'insufficient');
        row.innerHTML='<span class="claim">“'+esc(v.claim||'')+'”</span>'+
          '<span class="verdict '+esc(vv)+'">'+esc(vv)+'</span>'+
          (v.evidence_ids&&v.evidence_ids.length?' <span class="ev-loc">'+esc(v.evidence_ids.join(', '))+'</span>':'')+
          '<span class="audit-why">'+esc(v.explanation||'')+'</span>';
        audit.appendChild(row);
      });
      slot.appendChild(audit);
    }

    if(r.evidence&&r.evidence.length){
      var ev=document.createElement('div');ev.className='ev-block';
      var btn=document.createElement('button');btn.className='ev-toggle';btn.type='button';
      btn.setAttribute('aria-expanded','false');
      btn.innerHTML='<span class="caret">▸</span><span>原文证据 · '+r.evidence.length+' 段</span>';
      var list=document.createElement('div');list.className='ev-list';
      r.evidence.forEach(function(e,idx){
        var item=document.createElement('div');item.className='ev-item';item.id='ev-'+sys+'-'+(idx+1);
        item.innerHTML='<span class="ev-label">['+esc(e.label)+']</span>'+
          '<span class="ev-loc">p.'+esc(e.page_start)+' · '+esc(e.chunk_id)+'</span>'+
          '<div class="ev-text">'+esc(e.text)+'</div>';
        list.appendChild(item);
      });
      btn.addEventListener('click',function(){
        var open=list.classList.toggle('open');btn.setAttribute('aria-expanded',String(open));
      });
      ev.appendChild(btn);ev.appendChild(list);slot.appendChild(ev);
    } else {
      var note=document.createElement('div');note.className='ev-loc';note.style.marginTop='.6rem';
      note.textContent='S0 无检索证据 — 仅提供首页摘要';slot.appendChild(note);
    }

    slot.querySelectorAll('.eref').forEach(function(a){
      a.addEventListener('click',function(ev){
        ev.preventDefault();
        var target=slot.querySelector('#ev-'+sys+'-'+a.dataset.ev.replace('E',''));
        if(!target)return;
        var toggle=target.closest('.ev-block').querySelector('.ev-toggle');
        if(toggle.getAttribute('aria-expanded')!=='true')toggle.click();
        if(typeof target.scrollIntoView==='function')target.scrollIntoView({behavior:'smooth',block:'center'});
        target.style.background='var(--accent-soft)';
        setTimeout(function(){target.style.background='';},1400);
      });
    });
    scrollDown();
  }

  init();
})();
