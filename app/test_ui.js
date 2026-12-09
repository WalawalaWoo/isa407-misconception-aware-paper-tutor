// jsdom-based runtime test for the chat-layout app/index.html.
// Run from the repo root: node app/test_ui.js
const fs = require('fs');
const path = require('path');
const { JSDOM } = require(path.resolve(process.cwd(), '../eval_replay/node_modules/jsdom'));

const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');

const MOCK_PAPERS = {
  papers: [{
    paper_id: 'paper_01', title: 'Set Selection for RAG', venue: 'ACL', year: 2025, source: 'project',
    examples: [
      { question: 'What property should retrieved passages have?' },
      { question: 'Does this always hold?' },
      { question: 'Unknown thing?' },
    ],
  }],
};
function mockAnswer(system) {
  return {
    system, paper_id: 'paper_01', question: 'q',
    answer: 'Collectively comprehensive set [E1] and concise [E2].',
    evidence: [
      { label: 'E1', chunk_id: 'c1', page_start: 1, page_end: 1, text: 'comprehensive set', score: 0.5 },
      { label: 'E2', chunk_id: 'c2', page_start: 2, page_end: 2, text: 'conciseness', score: 0.4 },
    ],
    claims: [], claim_verdicts: [], elapsed_ms: 1800, model: 'deepseek-flash',
  };
}
function mockS3() {
  const r = mockAnswer('s3');
  r.claim_verdicts = [{ claim: 'X always holds', verdict: 'contradicted', evidence_ids: ['E1'], explanation: 'paper says conditional' }];
  return r;
}

let papersState = JSON.parse(JSON.stringify(MOCK_PAPERS));
let addCalls = 0;
function fetchMock(url, opts) {
  const ok = body => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  if (url === '/api/papers') return ok(JSON.parse(JSON.stringify(papersState)));
  if (url === '/api/health') return ok({ ok: true, chunks: 295, model: 'deepseek-flash', papers: papersState.papers.length });
  if (url.startsWith('/api/paper-pdf')) return Promise.resolve({ ok: true });
  if (url.startsWith('/api/paper-text')) return ok({ paper_id: 'paper_01', title: 'Set Selection for RAG', venue: 'ACL', year: 2025,
    pages: [{ page: 1, text: 'Abstract text here.' }, { page: 2, text: 'Introduction text here.' }] });
  if (url === '/api/papers/add') {
    addCalls += 1;
    papersState.papers.push({ paper_id: 'paper_02', title: 'Uploaded Paper', venue: 'CHI', year: 2024,
      source: 'user_upload', pages: 15, examples: [] });
    return ok({ paper: { paper_id: 'paper_02', title: 'Uploaded Paper', venue: 'CHI', year: 2024,
      source: 'user_upload', pages: 15, chunks: 62, examples: [] } });
  }
  if (url === '/api/ask') {
    const body = JSON.parse(opts.body);
    return ok(body.system === 's3' ? mockS3() : mockAnswer(body.system));
  }
  return Promise.reject(new Error('unexpected url ' + url));
}

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = fetchMock;
window.FileReader = class {
  readAsDataURL(file) {
    this.result = 'data:application/pdf;base64,' + Buffer.from('%PDF-1.4 test').toString('base64');
    setTimeout(() => this.onload && this.onload(), 0);
  }
};
const errors = [];
window.addEventListener('error', e => errors.push('window error: ' + e.message));
const origErr = console.error;
console.error = (...a) => { errors.push('console.error: ' + a.join(' ')); origErr(...a); };

const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
for (const src of scripts) window.eval(src);

const q = sel => window.document.querySelector(sel);
const qa = sel => [...window.document.querySelectorAll(sel)];
const wait = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  await wait(30);
  console.log('tabs:', qa('.tab').length, '| selected:', q('.tab[aria-selected="true"]')?.dataset.sys);
  console.log('papers rendered:', qa('.paper-opt').length);
  console.log('current paper:', q('#chipName')?.textContent);
  console.log('suggestions:', qa('.chip').length);
  console.log('layout: topbar=%s filebar(removed)=%s thread=%s composer=%s',
    !!q('.topbar'), !!q('.filebar'), !!q('.thread'), !!q('.composer'));
  console.log('system sub-titles:', qa('.tab small').length, '|', qa('.tab small').map(n => n.textContent).join('/'));
  console.log('hero add button:', !!q('#heroAdd'), '| chip row hidden initially:', q('#chipRow').hidden);

  q('#heroAdd').click();
  console.log('hero opens drawer:', q('#drawer').classList.contains('open'));
  window.document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));

  q('.tab[data-sys="s3"]').click();
  console.log('tab switch -> s3:', q('.tab[aria-selected="true"]')?.dataset.sys);

  // Select a corpus paper: confirm bar appears, chip row still hidden until confirmed.
  q('#heroAdd').click();
  qa('.paper-opt')[0].click();
  console.log('select -> confirm bar shown:', !q('#confirmBar').hidden, '| confirm name:', q('#confirmName').textContent,
    '| chip row still hidden:', q('#chipRow').hidden);
  q('#confirmBtn').click();
  console.log('confirm -> chip row shown:', !q('#chipRow').hidden, '| drawer closed:', !q('#drawer').classList.contains('open'),
    '| chip name:', q('#chipName').textContent);
  q('#changePaper').click();
  console.log('change paper reopens drawer:', q('#drawer').classList.contains('open'));
  window.document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  console.log('drawer closed by Esc:', !q('#drawer').classList.contains('open'));

  q('#changePaper').click();
  console.log('file drop is label (whole block clickable):', q('#fileDrop')?.tagName === 'LABEL',
    '| native button text removed:', !q('#fileDrop')?.textContent.includes('选择文件'),
    '| no visible file input button:', q('#pdfFile').classList.contains('sr-only'));
  const fileInput = q('#pdfFile');
  let mockFiles = [{ name: 'new.pdf', size: 1024 }];
  Object.defineProperty(fileInput, 'files', { get: () => mockFiles, configurable: true });
  const origVal = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value');
  Object.defineProperty(fileInput, 'value', {
    get() { return origVal.get.call(this); },
    set(v) { origVal.set.call(this, v); if (v === '') mockFiles = []; },
    configurable: true,
  });
  q('#pdfFile').dispatchEvent(new window.Event('change', { bubbles: true }));
  console.log('file name shown in block:', q('#fileDropText').textContent, '| has-file class:', q('#fileDrop').classList.contains('has-file'));
  q('#addForm').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true }));
  await wait(60);
  console.log('add API called:', addCalls === 1);
  console.log('add status:', q('#addStatus').textContent.slice(0, 60));
  console.log('papers after add:', qa('.paper-opt').length, '| file drop reset:', q('#fileDropText').textContent);

  // Ask in S3, then in S1: each system keeps its own thread; switching tabs swaps the view.
  const paperBefore = q('#chipName').textContent;
  q('.tab[data-sys="s3"]').click();
  q('#question').value = 'Does this always hold?';
  q('#run').click();
  await wait(80);
  console.log('user messages:', qa('.msg-user').length, '| ai messages:', qa('.msg-ai').length);
  console.log('nav cards:', qa('.nav-card').length, '| foot:', q('#railFoot').textContent,
    '| empty hidden:', q('#railEmpty').hidden);
  console.log('nav card summary:', q('.nav-card .nav-answer')?.textContent.slice(0, 40),
    '| sys:', q('.nav-card .nav-sys')?.textContent);
  q('.tab[data-sys="s1"]').click();
  console.log('switch to S1 -> messages in thread:', qa('.msg').length, '(S1 history should be empty)',
    '| chip unchanged:', q('#chipName').textContent === paperBefore);
  q('#question').value = 'Another question in S1';
  q('#run').click();
  await wait(80);
  console.log('S1 now has messages:', qa('.msg').length, '| nav cards total:', qa('.nav-card').length);
  q('.tab[data-sys="s3"]').click();
  console.log('back to S3 -> messages restored:', qa('.msg').length, '| nav sys labels:', qa('.nav-sys').map(n => n.textContent).join(','));
  // Clicking a nav card switches to that system (no per-question jump).
  const s1Card = qa('.nav-card').find(n => n.querySelector('.nav-sys').textContent === 'S1');
  s1Card.click();
  console.log('nav click -> switched to S1:', q('.tab[aria-selected="true"]')?.dataset.sys,
    '| view has S1 messages:', qa('.msg').length);
  q('.tab[data-sys="s3"]').click();
  console.log('rail collapsed by default:', q('#rail').classList.contains('collapsed'));
  q('#railBurger').click();
  console.log('burger -> rail expanded:', !q('#rail').classList.contains('collapsed'));
  q('#railBurger').click();
  console.log('burger again -> collapsed:', q('#rail').classList.contains('collapsed'));
  console.log('chip row shown in chat:', q('#chipRow').hidden === false, '|', q('#chipName').textContent);
  q('#fileChip').click();
  await wait(40);
  console.log('viewer opened:', q('#viewer').classList.contains('open'), '| embedded pdf iframe:', !!q('iframe.viewer-frame'),
    '| iframe src:', q('iframe.viewer-frame')?.getAttribute('src'), '| reflowed pages:', qa('.viewer-page').length);
  window.document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  console.log('viewer closed by Esc:', !q('#viewer').classList.contains('open'));
  console.log('answer system:', q('.msg-ai')?.dataset.system);
  console.log('status:', q('.status-tag')?.textContent);
  console.log('citations:', qa('.msg-ai .eref').length, '| evidence items:', qa('.ev-item').length);
  console.log('audit rows:', qa('.audit-row').length, '| verdict:', q('.verdict')?.textContent.trim());
  console.log('send restored:', q('#run').disabled === false, q('#run').textContent.trim());

  q('.msg-ai .eref').dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
  await wait(20);
  console.log('evidence opened on cite:', !!q('.ev-list.open'));

  q('#clear').click();
  console.log('after clear -> messages:', qa('.msg').length, '| empty visible:', !q('#empty').hidden, '| chip row hidden:', q('#chipRow').hidden,
    '| nav cards:', qa('.nav-card').length, '| foot:', q('#railFoot').textContent);
  // Switching paper clears history (history is only for the current paper).
  q('#changePaper').click();
  qa('.paper-opt')[0].click();
  q('#confirmBtn').click();
  console.log('after paper switch -> nav cards:', qa('.nav-card').length, '| messages:', qa('.msg').length);

  console.log('RUNTIME ERRORS:', errors.length ? errors.join(' | ') : 'none');
  dom.window.close();
  if (errors.length) process.exit(1);
})().catch(e => { console.error('TEST FAIL', e); process.exit(1); });
