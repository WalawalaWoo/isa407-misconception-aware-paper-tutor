"""从重跑后的分析 JSON 生成独立 HTML 统计仪表盘。"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
current = json.loads((HERE / "test_current.json").read_text(encoding="utf-8"))
historical = json.loads((HERE / "test_historical.json").read_text(encoding="utf-8"))
dev = json.loads((HERE / "dev_ablation.json").read_text(encoding="utf-8"))

LABELS = {
    "s0": "S0 直接 LLM",
    "s1": "S1 标准 RAG",
    "s2": "S2 新手 RAG",
    "s3": "S3 感知 Agent",
    "s1_strict": "S1-strict",
    "s2_strict": "S2-strict",
}
TYPE_LABELS = {
    "factual": "事实型",
    "method": "方法型",
    "result": "结果型",
    "misconception": "误解纠正",
    "insufficient": "证据不足",
}

data = {
    "labels": [LABELS[s["system"]] for s in current["systems"]],
    "systems": current["systems"],
    "historical": historical["systems"],
    "pairs": current["paired_comparisons"],
    "devLabels": [LABELS[s["system"]] for s in dev["systems"]],
    "devRates": [round(s["success_rate"] * 100, 1) for s in dev["systems"]],
}

heat_rows = []
for type_key, type_name in TYPE_LABELS.items():
    n = current["systems"][0]["by_question_type"][type_key]["n"]
    cells = []
    for s in current["systems"]:
        item = s["by_question_type"].get(type_key, {"n": 0, "success_rate": 0})
        value = item["success_rate"] * 100
        opacity = round(0.10 + 0.75 * (value / 100) ** 1.2, 3)
        cells.append(
            f'<div class="heat-cell"><span class="heat-fill" style="opacity:{opacity}"></span>'
            f'<span class="heat-value">{value:g}%</span></div>'
        )
    heat_rows.append(
        f'<div class="heat-label">{type_name} <span class="heat-n">({n})</span></div>'
        + "".join(cells)
    )

kpi_cards = "".join(
    f'<div class="kpi"><div class="kpi-label">{LABELS[s["system"]]}</div>'
    f'<div class="kpi-value">{s["success_rate"]*100:.1f}%</div>'
    f'<div class="kpi-sub">95% CI {s["success_rate_ci95"][0]*100:.1f}–{s["success_rate_ci95"][1]*100:.1f}%</div></div>'
    for s in current["systems"]
)

template = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>论文导师项目 · 评估结果重跑仪表盘</title>
<style>
:root {
  --bg: #f5f6f8; --card: #ffffff; --fg: #1d2430; --muted: #667085; --border: #e3e7ed;
  --s1: #2563eb; --s2: #0d9488; --s3: #d97706; --s4: #7c3aed; --s5: #94a3b8;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #11151c; --card: #1a2029; --fg: #e7ebf2; --muted: #98a2b3; --border: #2d3542;
    --s1: #60a5fa; --s2: #2dd4bf; --s3: #fbbf24; --s4: #a78bfa; --s5: #94a3b8;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; line-height: 1.6; }
.wrap { max-width: 1080px; margin: 0 auto; padding: 32px 20px 64px; }
h1 { font-size: 24px; font-weight: 600; margin: 0 0 6px; }
h2 { font-size: 17px; font-weight: 600; margin: 0 0 4px; }
.lead { color: var(--muted); font-size: 13px; margin: 0 0 24px; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 20px; }
.card p { color: var(--muted); font-size: 13px; margin: 0 0 16px; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px; }
.kpi { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; }
.kpi-label { color: var(--muted); font-size: 12px; }
.kpi-value { font-size: 26px; font-weight: 600; margin: 4px 0 2px; }
.kpi-sub { color: var(--muted); font-size: 11px; }
.legend { display: flex; flex-wrap: wrap; gap: 16px; font-size: 12px; color: var(--muted); margin-bottom: 12px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.bar { height: 3px; width: 16px; display: inline-block; background: var(--muted); }
.chart { position: relative; width: 100%; height: 330px; }
.heat { display: grid; grid-template-columns: 120px repeat(4, minmax(0, 1fr)); gap: 6px; font-size: 12px; }
.heat > div:first-child { visibility: hidden; }
.heat-head { text-align: center; color: var(--muted); padding: 2px 0 6px; }
.heat-label { padding: 12px 4px; }
.heat-n { color: var(--muted); }
.heat-cell { position: relative; min-height: 44px; border: 1px solid var(--border); border-radius: 8px; display: flex; align-items: center; justify-content: center; overflow: hidden; }
.heat-fill { position: absolute; inset: 0; background: var(--s1); }
.heat-value { position: relative; font-weight: 500; }
ul { margin: 8px 0 0; padding-left: 20px; font-size: 13px; }
li { margin-bottom: 6px; }
code { font-family: ui-monospace, Consolas, monospace; font-size: 12px; background: var(--bg); padding: 1px 5px; border-radius: 4px; }
.foot { color: var(--muted); font-size: 12px; line-height: 1.8; }
</style>
</head>
<body>
<div class="wrap">
  <h1>论文导师项目 · 评估结果重跑仪表盘</h1>
  <p class="lead">数据源：<code>eval_replay/test_current.json</code>、<code>test_historical.json</code>、<code>dev_ablation.json</code>。统计由项目自带 <code>scripts/analyze_judgments.py</code> 重算，与仓库原始结果逐字节一致。</p>

  <div class="kpis">__KPI__</div>

  <div class="card">
    <h2>1. 锁定测试集成功率（30 题）</h2>
    <p>误差线为 5000 次 bootstrap 的 95% 置信区间。S1 与 S2 完全相同，S3 低一道题。</p>
    <div class="legend"><span><i class="dot" style="background:var(--s1)"></i>S0</span><span><i class="dot" style="background:var(--s2)"></i>S1</span><span><i class="dot" style="background:var(--s3)"></i>S2</span><span><i class="dot" style="background:var(--s4)"></i>S3</span><span><i class="bar"></i>95% CI</span></div>
    <div class="chart"><canvas id="c1" role="img" aria-label="四系统成功率与置信区间">四系统成功率与置信区间</canvas></div>
  </div>

  <div class="card">
    <h2>2. 证据对齐修正前后</h2>
    <p>旧裁判把系统证据标成 [S1] 而回答引用 [E1]，且丢失证据时回退到第一页，导致 S1/S2 被大量误判。修正后 S1 +73.4 pp、S2 +80.0 pp，S3 不变。</p>
    <div class="legend"><span><i class="dot" style="background:var(--s5)"></i>修正前</span><span><i class="dot" style="background:var(--s1)"></i>修正后</span></div>
    <div class="chart"><canvas id="c2" role="img" aria-label="修正前后成功率对比">修正前后成功率对比</canvas></div>
  </div>

  <div class="card">
    <h2>3. 按题型拆分</h2>
    <p>颜色越深成功率越高。S0 在方法型题目上 0/8；三个检索系统在四类题型上满分，唯一共同失分点是同一道误解纠正题。</p>
    <div class="heat"><div></div><div class="heat-head">S0 直接 LLM</div><div class="heat-head">S1 标准 RAG</div><div class="heat-head">S2 新手 RAG</div><div class="heat-head">S3 感知 Agent</div>__HEAT__</div>
  </div>

  <div class="card">
    <h2>4. 配对 McNemar 检验</h2>
    <p>左为“仅基线答对”的题数，右为“仅候选答对”的题数。S0 与三个检索系统的差异显著（p&lt;0.001）；S1/S2/S3 之间 p=1.0，无显著差异。</p>
    <div class="legend"><span><i class="dot" style="background:var(--s5)"></i>仅基线答对</span><span><i class="dot" style="background:var(--s1)"></i>仅候选答对</span></div>
    <div class="chart"><canvas id="c3" role="img" aria-label="配对检验分歧题数">配对检验分歧题数</canvas></div>
  </div>

  <div class="card">
    <h2>5. 回答质量指标</h2>
    <p>答案正确性、引用支持率、无依据断言率（均为 0–100%，越低越好的只有第三项）。修正后 S1/S2 的引用支持率从约 42–45% 跃升到 98%。</p>
    <div class="legend"><span><i class="dot" style="background:var(--s1)"></i>答案正确性</span><span><i class="dot" style="background:var(--s2)"></i>引用支持率</span><span><i class="dot" style="background:var(--s3)"></i>无依据断言率</span></div>
    <div class="chart"><canvas id="c4" role="img" aria-label="四系统质量指标对比">四系统质量指标对比</canvas></div>
  </div>

  <div class="card">
    <h2>6. 开发集 prompt 消融（10 题）</h2>
    <p>S1 与 S2 的严格版都达到 10/10，但样本只有 10 题，且严格版未在锁定测试集上运行，不能替代主结果。</p>
    <div class="chart" style="height:280px"><canvas id="c5" role="img" aria-label="开发集消融成功率">开发集消融成功率</canvas></div>
  </div>

  <div class="card">
    <h2>结论速览</h2>
    <ul>
      <li>检索是主因：S0 33.3% → 任一 RAG 约 93–97%，差异显著。</li>
      <li>误解感知 Agent（S3）并未超过普通 RAG，原先的优势是裁判证据错配造成的假象。</li>
      <li>S1 与 S2 在 30 题上 outcome 完全一致，新手版措辞没有带来可测差异。</li>
      <li>剩余失败集中在误解题（3 个系统均 90%），且是同一道 FAIR-RAG 题。</li>
      <li>样本仅 30 题、生成器与裁判同模型家族，结论仍属小样本证据。</li>
      <li>双人人工复核已完成：success 一致率 8/12、κ=-0.20；unsupported 一致率 10/12、κ=0.43；两名评审员各自与自动裁判一致 8/12，人工口径 S3 为 83.3%（低于自动 93.3%）。</li>
    </ul>
  </div>

  <div class="card foot">
    <strong>运行说明</strong><br>
    项目路径：<code>D:/APP/Work Buddy/缓存/2026-12-07-18-40-06/isa407-misconception-aware-paper-tutor</code><br>
    重跑命令：<code>python scripts/analyze_judgments.py &lt;judged.jsonl...&gt; --output &lt;out.json&gt;</code><br>
    裁判脚本 <code>scripts/evaluate_runs.py</code> 需要 <code>DEEPSEEK_API_KEY</code> 或 <code>OPENAI_API_KEY</code>；本次环境未配置密钥，因此没有重新调用 LLM 裁判，统计基于仓库已保存的逐条裁判记录（每组 30 条，字段完整）。<br>
    重跑结果：<code>eval_replay/test_current.json</code> 与仓库 <code>test_comparison_evidencefix.json</code> 完全一致。
  </div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js"></script>
<script>
const DATA = __DATA__;
const read = name => {
  const probe = document.createElement('span');
  probe.style.color = 'var(' + name + ')';
  probe.style.display = 'none';
  document.body.appendChild(probe);
  const v = getComputedStyle(probe).color;
  probe.remove();
  return v;
};
const charts = [];
const baseOpts = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: { ticks: { font: { size: 11 } }, grid: { display: false } },
    y: { ticks: { font: { size: 11 } }, grid: { drawBorder: false } }
  }
};
function labelsPlugin(values, colorVar, offset) {
  return {
    id: 'lbl' + Math.random(),
    afterDatasetsDraw(chart) {
      const ctx = chart.ctx;
      ctx.save();
      ctx.font = '500 12px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillStyle = read(colorVar);
      chart.getDatasetMeta(0).data.forEach((bar, i) => {
        ctx.fillText(values[i], bar.x, bar.y - (offset || 6));
      });
      ctx.restore();
    }
  };
}
const rates = DATA.systems.map(s => +(s.success_rate * 100).toFixed(1));
const cis = DATA.systems.map(s => s.success_rate_ci95.map(v => +(v * 100).toFixed(1)));
charts.push(new Chart(document.getElementById('c1'), {
  type: 'bar',
  plugins: [labelsPlugin(rates.map(v => v.toFixed(1) + '%'), '--fg', 14)],
  data: { labels: DATA.labels, datasets: [
    { data: rates, order: 2, barPercentage: 0.55, borderRadius: 4 },
    { data: cis, order: 1, barThickness: 4, borderSkipped: false }
  ]},
  options: { ...baseOpts, layout: { padding: { top: 24 } },
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => c.datasetIndex === 0 ? '成功率 ' + c.parsed.y + '%' : '95% CI ' + c.parsed[0] + '–' + c.parsed[1] + '%' } } },
    scales: { x: { ticks: { autoSkip: false, maxRotation: 0, font: { size: 11 } }, grid: { display: false } },
      y: { beginAtZero: true, max: 110, ticks: { callback: v => v + '%', font: { size: 11 } }, grid: { drawBorder: false } } } }
}));
charts.push(new Chart(document.getElementById('c2'), {
  type: 'bar',
  data: { labels: DATA.labels, datasets: [
    { label: '修正前', data: DATA.historical.map(s => +(s.success_rate*100).toFixed(1)), barPercentage: 0.8, categoryPercentage: 0.7, borderRadius: 3 },
    { label: '修正后', data: rates, barPercentage: 0.8, categoryPercentage: 0.7, borderRadius: 3 }
  ]},
  options: { ...baseOpts,
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => c.dataset.label + ' ' + c.parsed.y + '%' } } },
    scales: { x: { ticks: { autoSkip: false, maxRotation: 0, font: { size: 11 } }, grid: { display: false } },
      y: { beginAtZero: true, max: 110, ticks: { callback: v => v + '%', font: { size: 11 } }, grid: { drawBorder: false } } } }
}));
const pairLabels = DATA.pairs.map(p => p.baseline.toUpperCase() + ' → ' + p.candidate.toUpperCase() + ' (p=' + (p.mcnemar_exact_p < 0.001 ? '<0.001' : p.mcnemar_exact_p.toFixed(2)) + ')');
charts.push(new Chart(document.getElementById('c3'), {
  type: 'bar',
  data: { labels: pairLabels, datasets: [
    { data: DATA.pairs.map(p => -p.only_baseline_correct), stack: 's', barPercentage: 0.6, borderRadius: 3 },
    { data: DATA.pairs.map(p => p.only_candidate_correct), stack: 's', barPercentage: 0.6, borderRadius: 3 }
  ]},
  options: { ...baseOpts, indexAxis: 'y',
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => Math.abs(c.parsed.x) + ' 题' } } },
    scales: { x: { stacked: true, min: -3, max: 21, ticks: { callback: v => Math.abs(v) + ' 题', font: { size: 11 } }, grid: { drawBorder: false } },
      y: { stacked: true, ticks: { autoSkip: false, font: { size: 11 } }, grid: { display: false } } } }
}));
charts.push(new Chart(document.getElementById('c4'), {
  type: 'bar',
  data: { labels: DATA.labels, datasets: [
    { label: '答案正确性', data: DATA.systems.map(s => +(s.mean_answer_correctness*100).toFixed(1)), borderRadius: 3 },
    { label: '引用支持率', data: DATA.systems.map(s => +(s.mean_citation_support*100).toFixed(1)), borderRadius: 3 },
    { label: '无依据断言率', data: DATA.systems.map(s => +(s.unsupported_claim_rate*100).toFixed(1)), borderRadius: 3 }
  ]},
  options: { ...baseOpts,
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => c.dataset.label + ' ' + c.parsed.y + '%' } } },
    scales: { x: { ticks: { autoSkip: false, maxRotation: 0, font: { size: 11 } }, grid: { display: false } },
      y: { beginAtZero: true, max: 105, ticks: { callback: v => v + '%', font: { size: 11 } }, grid: { drawBorder: false } } } }
}));
charts.push(new Chart(document.getElementById('c5'), {
  type: 'bar',
  plugins: [labelsPlugin(DATA.devRates.map(v => v.toFixed(0) + '%'), '--fg', 6)],
  data: { labels: DATA.devLabels, datasets: [{ data: DATA.devRates, barPercentage: 0.6, borderRadius: 4 }] },
  options: { ...baseOpts, layout: { padding: { top: 20 } },
    scales: { x: { ticks: { autoSkip: false, maxRotation: 0, font: { size: 11 } }, grid: { display: false } },
      y: { beginAtZero: true, max: 110, ticks: { callback: v => v + '%', font: { size: 11 } }, grid: { drawBorder: false } } } }
}));
function paint() {
  const pal = ['--s1','--s2','--s3','--s4','--s5'];
  charts.forEach((chart, ci) => {
    chart.data.datasets.forEach((ds, di) => {
      const token = ci === 2 ? (di === 0 ? '--s5' : '--s1') : pal[di];
      ds.backgroundColor = read(token);
      if (ci === 0 && di === 1) ds.backgroundColor = read('--muted');
    });
    Object.values(chart.options.scales).forEach(scale => {
      scale.ticks.color = read('--muted');
      scale.grid.color = read('--border');
    });
    chart.update();
  });
}
paint();
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', paint);
</script>
</body>
</html>
"""

html = (
    template.replace("__KPI__", kpi_cards)
    .replace("__HEAT__", "".join(heat_rows))
    .replace("__DATA__", json.dumps(data, ensure_ascii=False))
)
out = HERE / "dashboard.html"
out.write_text(html, encoding="utf-8")
print(f"Saved {out} ({len(html)} chars)")
