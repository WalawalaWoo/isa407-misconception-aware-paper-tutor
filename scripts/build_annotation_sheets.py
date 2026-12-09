"""Generate two independent bilingual annotation worksheets from the CSV template.

Each worksheet is self-contained (no network, no CDN) and only exposes the
fields assigned to that reviewer. Labels are stored under that file's own
localStorage key. The interface switches between Chinese and English; case
content stays in English because judgments must be made on the original text.
--lang sets the default language (zh or en).
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "manual_review" / "s3_annotation.csv"
OUT_DIR = ROOT / "data" / "manual_review"

TEMPLATE = r"""<!DOCTYPE html>
<html lang="__HTML_LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --ink:#1f2933; --mut:#6b7785; --line:#d8dee4; --bg:#f6f8fa; --card:#fff;
          --accent:#0f766e; --warn:#b45309; --ok:#15803d; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",Arial,sans-serif; }
  header { position:sticky; top:0; z-index:10; background:#fff;
           border-bottom:1px solid var(--line); padding:12px 22px; }
  .headrow { display:flex; justify-content:space-between; align-items:center; gap:12px; }
  h1 { font-size:17px; margin:0 0 3px; }
  .sub { color:var(--mut); font-size:12.5px; }
  .bar { height:6px; background:var(--line); border-radius:3px; margin:9px 0 5px; }
  .bar > i { display:block; height:100%; background:var(--accent); width:0%; border-radius:3px; }
  .rules { background:#fffbeb; border:1px solid #fcd34d; border-radius:8px;
           padding:11px 16px; margin:13px 22px; font-size:13px; }
  .rules summary { cursor:pointer; font-weight:600; }
  .rules ol { margin:8px 0 0; padding-left:20px; }
  .rules li { margin:3px 0; }
  main { padding:0 22px 90px; }
  .case { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:15px 18px; margin:13px 0; }
  .case h2 { font-size:15px; margin:0 0 9px; }
  .tag { display:inline-block; font-size:11px; padding:2px 7px; border-radius:10px;
         background:#eef2f6; color:var(--mut); margin-left:6px; font-weight:400; }
  dl { margin:0 0 10px; }
  dt { font-size:12px; color:var(--mut); margin-top:7px; }
  dd { margin:2px 0 0; white-space:pre-wrap; word-break:break-word; }
  .resp { background:#f3f6f9; border-left:3px solid var(--accent);
          padding:9px 12px; border-radius:0 6px 6px 0; }
  fieldset { border:0; border-top:1px solid var(--line); margin:10px 0 0; padding:9px 0 0; }
  legend { font-size:12px; color:var(--mut); padding:0 6px 0 0; }
  .opts label { display:inline-block; margin:2px 16px 2px 0; font-weight:400; cursor:pointer; }
  textarea { width:100%; min-height:48px; margin-top:5px; padding:7px;
             border:1px solid var(--line); border-radius:6px; font:inherit; resize:vertical; }
  .done { color:var(--ok); font-size:12px; }
  footer { position:fixed; bottom:0; left:0; right:0; background:#fff;
           border-top:1px solid var(--line); padding:11px 22px; display:flex;
           gap:12px; align-items:center; }
  button { border:0; border-radius:6px; padding:8px 14px; font:inherit; cursor:pointer; }
  .primary { background:var(--accent); color:#fff; }
  .ghost { background:#eef2f6; color:var(--ink); }
  #status { color:var(--warn); font-size:12.5px; }
</style>
</head>
<body>
<header>
  <div class="headrow">
    <div>
      <h1 id="title"></h1>
      <div class="sub" id="subtitle"></div>
    </div>
    <button class="ghost" id="lang"></button>
  </div>
  <div class="bar"><i id="progress"></i></div>
  <div class="sub" id="count"></div>
</header>

<details class="rules" open>
  <summary id="rulesTitle"></summary>
  <ol id="rulesList"></ol>
</details>

<main id="cases"></main>

<footer>
  <button class="primary" id="export"></button>
  <button class="ghost" id="reset"></button>
  <span id="status"></span>
</footer>

<script>
var REVIEWER = "__REVIEWER__";
var KEY = "s3_annotation_reviewer_" + REVIEWER;
var CASES = __CASES__;
var LANG = "__DEFAULT_LANG__";

var I18N = {
  title: {zh:"人工标注 — 评审员 " + REVIEWER, en:"Manual annotation — Reviewer " + REVIEWER},
  subtitle: {zh:"12 个案例 · S3 锁定测试样本 · 标签仅保存在本浏览器，另一位评审员看不到",
             en:"12 cases · S3 locked-test sample · labels saved locally in this browser only"},
  rulesTitle: {zh:"判定规则（点开细看，照着填）", en:"Decision rules (from ANNOTATION_GUIDE.md)"},
  rules: {zh:[
    "只看论文原文、参考答案、金标准证据来判断，不要猜，也不要参考自动裁判的结果。",
    "success 填 yes 要同时满足三点：① 核心答案对；② 引用了能支撑它的原文；③ 没有多说论文里没有的重要事实。缺一点就填 no —— 答对但没引用也算 no。",
    "误解纠正题（题干带错误预设）：还必须明确否定或纠正那个错误前提，只答对核心事实不算 yes。",
    "证据不足题（论文没写）：必须拒绝编答案、明确说论文没写或要求澄清，且提到的相关证据要准确。",
    "citation：完全支持=至少一段引用直接撑住核心答案；部分支持=沾边但不够；不支持=完全撑不住。",
    "unsupported_claim 填 yes：回答里出现了论文中找不到的重要事实主张。换种说法、加解释性铺垫不算瞎编，别太苛刻。",
    "notes 可留空；拿不准时写一句。两位评审员都填完之前不要互相讨论。"
  ], en:[
    "Use the paper, reference answer and gold evidence as source of truth. Do not copy the automatic judge.",
    "Success = yes only if the central answer is correct, a cited passage supports it, and no unsupported substantive claim changes its meaning. A correct answer without citation is no.",
    "Misconception questions: yes only if the false premise is rejected/corrected, the correct evidence-based interpretation is given, and the correction is supported by evidence.",
    "Insufficient-evidence questions: yes only if no answer is invented, the paper's lack of evidence is stated (or clarification asked), and any related evidence mentioned is accurate.",
    "Citation: supported / partial / unsupported (supported = at least one cited passage supports the central answer).",
    "Unsupported substantive claim: yes if a central or meaningful factual claim lacks support; minor wording and paraphrase are allowed.",
    "Write a note when the decision is not obvious. Do not discuss with the other reviewer until both finish."
  ]},
  caseLabel: {zh:"第", en:"Case "},
  ofLabel: {zh:" / 12 题", en:" / 12"},
  q: {zh:"问题（英文原文）", en:"Question"},
  ref: {zh:"参考答案（英文原文）", en:"Reference answer"},
  gold: {zh:"金标准证据 · 论文原文引用", en:"Gold evidence (paper quote)"},
  resp: {zh:"待评判的系统回答（英文原文）", en:"System response to judge"},
  success: {zh:"是否完全答对（success）", en:"Complete success?"},
  citation: {zh:"引用支持度（citation）", en:"Citation support"},
  claim: {zh:"是否有无依据主张（unsupported_claim）", en:"Unsupported substantive claim?"},
  note: {zh:"备注（可选，拿不准写一句）", en:"Reviewer note (optional)"},
  yes: {zh:"是 yes", en:"yes"}, no: {zh:"否 no", en:"no"},
  supported: {zh:"完全支持 supported", en:"supported"},
  partial: {zh:"部分支持 partial", en:"partial"},
  unsupported: {zh:"不支持 unsupported", en:"unsupported"},
  done: {zh:"✓ 已完成", en:"✓ complete"},
  export: {zh:"导出评审员 " + REVIEWER + " 的 CSV", en:"Export reviewer " + REVIEWER + " CSV"},
  reset: {zh:"清空我的填写", en:"Clear my labels"},
  langBtn: {zh:"Switch to English", en:"切换中文"},
  incomplete: {zh:"还有未完成：", en:"Incomplete: "},
  exported: {zh:"已导出。把 CSV 交给负责合并的人。", en:"Exported. Send this CSV to the person merging."},
  cleared: {zh:"已清空。", en:"Cleared."},
  confirmClear: {zh:"确定清空评审员 " + REVIEWER + " 的所有填写吗？", en:"Clear all labels for reviewer " + REVIEWER + "?"},
  count: {zh:"已完成填写", en:"complete"},
  types: {
    factual:{zh:"事实题",en:"factual"}, method:{zh:"方法题",en:"method"},
    result:{zh:"结果题",en:"result"}, misconception:{zh:"误解纠正题",en:"misconception"},
    insufficient:{zh:"证据不足题",en:"insufficient"}
  },
  tones: {
    neutral:{zh:"中性语气",en:"neutral"}, confident:{zh:"自信语气",en:"confident"},
    not_applicable:{zh:"不适用",en:"n/a"}
  }
};
function t(k) { return I18N[k][LANG]; }
function optLabel(v) { return I18N[v][LANG]; }

var state = {};
try { state = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { state = {}; }

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
  });
}
function opts(name, values) {
  var cur = state[name] || "";
  return values.map(function (v) {
    return '<label><input type="radio" name="' + esc(name) + '" value="' + esc(v) + '"' +
      (cur === v ? " checked" : "") + '> ' + esc(optLabel(v)) + "</label>";
  }).join("");
}
function renderChrome() {
  document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
  document.getElementById("title").textContent = t("title");
  document.getElementById("subtitle").textContent = t("subtitle");
  document.getElementById("rulesTitle").textContent = t("rulesTitle");
  document.getElementById("rulesList").innerHTML = t("rules").map(function (x) {
    return "<li>" + esc(x) + "</li>";
  }).join("");
  document.getElementById("lang").textContent = t("langBtn");
  document.getElementById("export").textContent = t("export");
  document.getElementById("reset").textContent = t("reset");
}
function render() {
  renderChrome();
  document.getElementById("cases").innerHTML = CASES.map(function (c, i) {
    var n = "case_" + (i + 1);
    var done = state[n + "_success"] && state[n + "_citation"] && state[n + "_unsupported_claim"];
    var typ = I18N.types[c.question_type] ? I18N.types[c.question_type][LANG] : c.question_type;
    var ton = I18N.tones[c.tone] ? I18N.tones[c.tone][LANG] : c.tone;
    return '<section class="case"><h2>' + t("caseLabel") + (i + 1) + t("ofLabel") +
      '<span class="tag">' + esc(typ) + '</span><span class="tag">' + esc(ton) + '</span>' +
      (done ? '<span class="done"> ' + t("done") + '</span>' : '') + '</h2>' +
      '<dl><dt>' + t("q") + '</dt><dd>' + esc(c.question) + '</dd>' +
      '<dt>' + t("ref") + '</dt><dd>' + esc(c.reference_answer) + '</dd>' +
      '<dt>' + t("gold") + '</dt><dd>' + esc(c.gold_evidence) + '</dd>' +
      '<dt>' + t("resp") + '</dt><dd class="resp">' + esc(c.system_response) + '</dd></dl>' +
      '<fieldset><legend>' + t("success") + '</legend><div class="opts">' +
        opts(n + "_success", ["yes", "no"]) + '</div></fieldset>' +
      '<fieldset><legend>' + t("citation") + '</legend><div class="opts">' +
        opts(n + "_citation", ["supported", "partial", "unsupported"]) + '</div></fieldset>' +
      '<fieldset><legend>' + t("claim") + '</legend><div class="opts">' +
        opts(n + "_unsupported_claim", ["yes", "no"]) + '</div></fieldset>' +
      '<fieldset><legend>' + t("note") + '</legend><textarea data-note="' + n + '">' +
        esc(state[n + "_notes"] || "") + '</textarea></fieldset></section>';
  }).join("");
  update();
}
function update() {
  var n = 0;
  CASES.forEach(function (c, i) {
    var k = "case_" + (i + 1);
    if (state[k + "_success"] && state[k + "_citation"] && state[k + "_unsupported_claim"]) n++;
  });
  document.getElementById("progress").style.width = (n / 12 * 100) + "%";
  document.getElementById("count").textContent = n + " / 12 " + t("count");
}
document.addEventListener("change", function (e) {
  var el = e.target;
  if (el.type === "radio" && el.name) {
    state[el.name] = el.value;
    localStorage.setItem(KEY, JSON.stringify(state));
    render();
  }
});
document.addEventListener("input", function (e) {
  var el = e.target;
  if (el.dataset && el.dataset.note) {
    state[el.dataset.note + "_notes"] = el.value;
    localStorage.setItem(KEY, JSON.stringify(state));
  }
});
document.getElementById("lang").addEventListener("click", function () {
  LANG = LANG === "zh" ? "en" : "zh";
  render();
});
function csvCell(v) {
  var s = String(v == null ? "" : v);
  return '"' + s.replace(/"/g, '""') + '"';
}
document.getElementById("export").addEventListener("click", function () {
  var status = document.getElementById("status");
  var missing = [];
  CASES.forEach(function (c, i) {
    var k = "case_" + (i + 1);
    ["success", "citation", "unsupported_claim"].forEach(function (f) {
      if (!state[k + "_" + f]) missing.push((i + 1) + ":" + f);
    });
  });
  if (missing.length) {
    status.textContent = t("incomplete") + missing.slice(0, 6).join(", ") +
      (missing.length > 6 ? " ..." : "");
    return;
  }
  var head = ["case_id", "reviewer" + REVIEWER + "_success", "reviewer" + REVIEWER + "_citation",
              "reviewer" + REVIEWER + "_unsupported_claim", "reviewer" + REVIEWER + "_notes"];
  var lines = [head.map(csvCell).join(",")];
  CASES.forEach(function (c, i) {
    var k = "case_" + (i + 1);
    lines.push([c.case_id, state[k + "_success"], state[k + "_citation"],
                state[k + "_unsupported_claim"], state[k + "_notes"] || ""].map(csvCell).join(","));
  });
  var blob = new Blob(["\ufeff" + lines.join("\r\n") + "\r\n"], {type:"text/csv;charset=utf-8"});
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "reviewer" + REVIEWER + "_annotations.csv";
  a.click();
  URL.revokeObjectURL(a.href);
  status.textContent = t("exported");
});
document.getElementById("reset").addEventListener("click", function () {
  if (!confirm(t("confirmClear"))) return;
  state = {};
  localStorage.removeItem(KEY);
  render();
  document.getElementById("status").textContent = t("cleared");
});
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=("zh", "en"), default="zh",
                        help="Default interface language (default: zh)")
    args = parser.parse_args()

    with CSV_PATH.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))

    fields = [
        "case_id", "question_type", "tone", "question",
        "reference_answer", "gold_evidence", "system_response",
    ]
    cases = [{key: row.get(key, "") for key in fields} for row in rows]

    for reviewer in ("1", "2"):
        payload = json.dumps(cases, ensure_ascii=False).replace("</", "<\\/")
        sheet = (
            TEMPLATE.replace("__REVIEWER__", reviewer)
            .replace("__DEFAULT_LANG__", args.lang)
            .replace("__HTML_LANG__", "zh-CN" if args.lang == "zh" else "en")
            .replace("__TITLE__", f"标注工作表 - 评审员 {reviewer}" if args.lang == "zh"
                     else f"Annotation worksheet - Reviewer {reviewer}")
            .replace("__CASES__", payload)
        )
        out = OUT_DIR / f"reviewer{reviewer}_worksheet.html"
        out.write_text(sheet, encoding="utf-8")
        print(f"Wrote {out.relative_to(ROOT)} ({len(cases)} cases, default lang={args.lang})")


if __name__ == "__main__":
    main()
