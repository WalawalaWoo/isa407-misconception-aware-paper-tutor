"""Render ISA407_Project_Report.tex into a print-ready HTML page.

The supported LaTeX subset covers everything the report uses: sectioning,
itemize/enumerate, booktabs tables, one pgfplots figure (substituted by the
pre-rendered PNG), thebibliography, and the inline commands that appear in the
source (textbf, texttt, textsuperscript, cite, ref, and inline math).

Usage:
    python report/build_report_html.py
"""

from __future__ import annotations

import html
import re
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parent
TEX_PATH = REPORT_DIR / "ISA407_Project_Report.tex"
OUT_DIR = REPORT_DIR / "output"
HTML_PATH = OUT_DIR / "_report_preview.html"
FIG_NAME = "fig_success_rates.png"

SUPERSCRIPT = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "-": "⁻", "+": "⁺", "n": "ⁿ", "i": "ⁱ",
}

TOKEN = "\x00"


# --------------------------------------------------------------------------
# brace-aware helpers
# --------------------------------------------------------------------------
def read_group(text: str, start: int) -> tuple[str, int]:
    """Return the content of the brace group whose opening brace is text[start]."""
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : index], index + 1
    raise ValueError("unbalanced brace group")


def field(text: str, name: str) -> str:
    match = re.search(r"\\" + name + r"\{", text)
    if not match:
        return ""
    content, _ = read_group(text, match.end() - 1)
    return " ".join(content.split())


# --------------------------------------------------------------------------
# inline rendering
# --------------------------------------------------------------------------
def render_math(source: str) -> str:
    text = source
    text = text.replace(r"\times", "×").replace(r"\approx", "≈")
    text = re.sub(
        r"\^\{(-?\d+)\}",
        lambda m: "".join(SUPERSCRIPT.get(char, char) for char in m.group(1)),
        text,
    )
    text = re.sub(r"\^\{([A-Za-z])\}", lambda m: SUPERSCRIPT.get(m.group(1), m.group(1)), text)
    text = re.sub(r"_\{([^}]*)\}", r"\1", text)
    text = text.replace("{", "").replace("}", "")
    text = text.replace(r"\%", "%")
    text = text.replace("-", "−")
    text = re.sub(r"\s+", " ", text).strip()
    return '<span class="math">' + html.escape(text) + "</span>"


class Inline:
    """Expand inline LaTeX into HTML, protecting generated markup from escaping."""

    def __init__(self, cite_index: dict[str, int], ref_index: dict[str, str]):
        self.cite_index = cite_index
        self.ref_index = ref_index
        self.store: list[str] = []

    def stash(self, fragment: str) -> str:
        self.store.append(fragment)
        return f"{TOKEN}{len(self.store) - 1}{TOKEN}"

    def expand_command(self, text: str, command: str, wrapper) -> str:
        """Expand \\command{...} using brace matching so nested groups survive."""
        out: list[str] = []
        cursor = 0
        needle = "\\" + command + "{"
        while True:
            found = text.find(needle, cursor)
            if found < 0:
                out.append(text[cursor:])
                break
            out.append(text[cursor:found])
            content, after = read_group(text, found + len(needle) - 1)
            out.append(self.stash(wrapper(self.run(content))))
            cursor = after
        return "".join(out)

    def run(self, text: str) -> str:
        # 1. inline math
        text = re.sub(
            r"\\\((.+?)\\\)|\$([^$]+)\$",
            lambda m: self.stash(render_math(m.group(1) or m.group(2))),
            text,
            flags=re.S,
        )
        # 2. citations
        text = re.sub(
            r"\\cite\{([^}]*)\}",
            lambda m: self.stash(
                "["
                + ", ".join(str(self.cite_index[key.strip()]) for key in m.group(1).split(","))
                + "]"
            ),
            text,
        )
        # 3. cross references
        text = re.sub(
            r"\\ref\{([^}]*)\}",
            lambda m: self.stash(self.ref_index.get(m.group(1).strip(), "??")),
            text,
        )
        # 4. bold, monospace, superscript
        text = self.expand_command(
            text, "textbf", lambda inner: "<b>" + inner + "</b>"
        )
        text = self.expand_command(
            text, "texttt", lambda inner: '<code class="mono">' + inner + "</code>"
        )
        text = re.sub(
            r"\\textsuperscript\{([^}]*)\}",
            lambda m: self.stash("<sup>" + html.escape(m.group(1)) + "</sup>"),
            text,
        )
        # 5. escapes and typography
        text = text.replace(r"\%", "%").replace(r"\_", "_").replace(r"\&", "&")
        text = text.replace(r"\#", "#").replace(r"\$", "$")
        text = text.replace("---", "—").replace("--", "–")
        text = text.replace("``", "“").replace("''", "”")
        text = text.replace("~", " ")
        # 6. escape the remainder, then restore stashed markup
        text = html.escape(text)
        for index, fragment in enumerate(self.store):
            text = text.replace(f"{TOKEN}{index}{TOKEN}", fragment)
        return text


# --------------------------------------------------------------------------
# block rendering
# --------------------------------------------------------------------------
def render_table(block: str, inline: Inline) -> str:
    caption = field(block, "caption")
    tabular = re.search(
        r"\\begin\{tabular\}\{[^}]*\}(.*?)\\end\{tabular\}", block, re.S
    )
    if not tabular:
        return ""
    groups: list[list[list[str]]] = []
    current: list[list[str]] = []
    for chunk in tabular.group(1).split(r"\\"):
        chunk = chunk.strip()
        if not chunk:
            continue
        rules: list[str] = []
        for rule in (r"\toprule", r"\midrule", r"\bottomrule"):
            if rule in chunk:
                chunk = chunk.replace(rule, "").strip()
                rules.append(rule)
        for rule in rules:
            groups.append(current)
            current = []
        if not chunk:
            continue
        current.append([cell.strip() for cell in chunk.split("&")])
    groups.append(current)

    parts = ['<table class="booktabs">']
    if caption:
        parts.append("<caption>" + inline.run(caption) + "</caption>")
    if groups and groups[0]:
        parts.append(
            "<thead>"
            + "".join(
                "<tr>" + "".join(f"<th>{inline.run(cell)}</th>" for cell in row) + "</tr>"
                for row in groups[0]
            )
            + "</thead>"
        )
    for group in groups[1:]:
        if not group:
            continue
        parts.append(
            "<tbody>"
            + "".join(
                "<tr>" + "".join(f"<td>{inline.run(cell)}</td>" for cell in row) + "</tr>"
                for row in group
            )
            + "</tbody>"
        )
    parts.append("</table>")
    return "".join(parts)


def render_bibliography(block: str, inline: Inline) -> tuple[str, dict[str, int]]:
    block = re.sub(r"\\end\{thebibliography\}.*$", "", block, flags=re.S)
    items: list[tuple[str, str]] = []
    for match in re.finditer(r"\\bibitem\{([^}]*)\}(.*?)(?=\\bibitem\{|\Z)", block, re.S):
        key = match.group(1).strip()
        text = match.group(2).replace(r"\newblock", " ")
        items.append((key, " ".join(text.split())))
    cite_index = {key: index + 1 for index, (key, _) in enumerate(items)}
    parts = ["<h2>References</h2>", '<ol class="bibliography">']
    for _, text in items:
        parts.append("<li>" + inline.run(text) + "</li>")
    parts.append("</ol>")
    return "".join(parts), cite_index


def render_list(block: str, inline: Inline, ordered: bool) -> str:
    block = re.sub(r"\\end\{(?:itemize|enumerate)\}.*$", "", block, flags=re.S)
    items = re.split(r"\\item\b", block)[1:]
    tag = "ol" if ordered else "ul"
    parts = [f"<{tag}>"]
    for item in items:
        parts.append("<li>" + inline.run(" ".join(item.split())) + "</li>")
    parts.append(f"</{tag}>")
    return "".join(parts)


def render_figure(caption: str) -> str:
    return (
        '<figure class="float">'
        f'<img src="{FIG_NAME}" alt="Locked-test complete success by system.">'
        "<figcaption>" + caption + "</figcaption>"
        "</figure>"
    )


# --------------------------------------------------------------------------
# document assembly
# --------------------------------------------------------------------------
def build() -> None:
    tex = TEX_PATH.read_text(encoding="utf-8")
    title = field(tex, "title")
    author = field(tex, "author")
    date = field(tex, "date")

    body = tex[tex.index(r"\begin{document}") + len(r"\begin{document}") : tex.index(r"\end{document}")]
    body = body.replace(r"\maketitle", "")

    fragments: dict[str, str] = {}
    counter = 0

    def token() -> str:
        nonlocal counter
        counter += 1
        return f"{TOKEN}BLOCK{counter}{TOKEN}"

    # bibliography first: it defines the citation numbering
    inline = Inline({}, {})
    bibliography_html = ""
    bib_match = re.search(
        r"\\begin\{thebibliography\}\{[^}]*\}.*?\\end\{thebibliography\}", body, re.S
    )
    if bib_match:
        bibliography_html, cite_index = render_bibliography(bib_match.group(0), inline)
        inline.cite_index = cite_index
        body = body[: bib_match.start()] + token() + body[bib_match.end() :]
        fragments[body[bib_match.start() : bib_match.start() + len(token())]] = bibliography_html
    else:
        cite_index = {}
    inline.cite_index = cite_index

    # abstract
    abs_match = re.search(r"\\begin\{abstract\}.*?\\end\{abstract\}", body, re.S)
    if abs_match:
        raw = abs_match.group(0)
        content = raw[raw.index("}") + 1 : raw.rindex(r"\end{abstract}")]
        mark = token()
        body = body[: abs_match.start()] + mark + body[abs_match.end() :]
        fragments[mark] = (
            '<div class="abstract"><p class="abstract-title">Abstract</p><p>'
            + inline.run(" ".join(content.split()))
            + "</p></div>"
        )

    # figures and tables, in document order, so the numbers match the source
    ref_index: dict[str, str] = {}
    figure_number = 0
    table_number = 0
    for kind in ("figure", "table"):
        pattern = r"\\begin\{" + kind + r"\}.*?\\end\{" + kind + r"\}"
        while True:
            match = re.search(pattern, body, re.S)
            if not match:
                break
            block = match.group(0)
            caption = field(block, "caption")
            label = re.search(r"\\label\{([^}]*)\}", block)
            if kind == "figure":
                figure_number += 1
                if label:
                    ref_index[label.group(1)] = f"Figure {figure_number}"
                rendered = render_figure(inline.run(caption))
            else:
                table_number += 1
                if label:
                    ref_index[label.group(1)] = f"Table {table_number}"
                rendered = render_table(block, inline)
            mark = token()
            body = body[: match.start()] + mark + body[match.end() :]
            fragments[mark] = rendered

    # lists
    for env, ordered in (("itemize", False), ("enumerate", True)):
        pattern = r"\\begin\{" + env + r"\}.*?\\end\{" + env + r"\}"
        while True:
            match = re.search(pattern, body, re.S)
            if not match:
                break
            mark = token()
            body = body[: match.start()] + mark + body[match.end() :]
            fragments[mark] = render_list(match.group(0), inline, ordered)

    inline.ref_index = ref_index

    # headings and paragraphs
    rendered: list[str] = []
    section_number = 0
    subsection_number = 0
    for paragraph in re.split(r"\n\s*\n", body):
        chunk = paragraph.strip()
        if not chunk:
            continue
        if chunk.startswith(TOKEN):
            rendered.append(chunk)
            continue
        section = re.match(r"\\section\*?\{", chunk)
        subsection = re.match(r"\\subsection\*?\{", chunk)
        if section or subsection:
            command = "section" if section else "subsection"
            content, _ = read_group(chunk, chunk.index("{"))
            title_text = " ".join(content.split())
            starred = "\\section*{" in chunk or "\\subsection*{" in chunk
            if command == "section":
                if starred:
                    label = ""
                else:
                    section_number += 1
                    subsection_number = 0
                    label = f"{section_number} "
                level = "h2"
            else:
                if starred:
                    label = ""
                else:
                    subsection_number += 1
                    label = f"{section_number}.{subsection_number} "
                level = "h3"
            rendered.append(
                f'<{level}><span class="num">{label}</span>{inline.run(title_text)}</{level}>'
            )
            continue
        rendered.append("<p>" + inline.run(" ".join(chunk.split())) + "</p>")

    html_parts = "".join(rendered)
    for mark, fragment in fragments.items():
        html_parts = html_parts.replace(mark, fragment)

    page = (
        PAGE.replace("{{TITLE}}", html.escape(title))
        .replace("{{AUTHOR}}", html.escape(author))
        .replace("{{DATE}}", html.escape(date))
        .replace("{{BODY}}", html_parts)
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    HTML_PATH.write_text(page, encoding="utf-8")
    print(f"wrote {HTML_PATH} ({len(page)} chars)")


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{{TITLE}}</title>
<style>
@page { size: letter; margin: 0.72in; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body {
  margin: 0; padding: 0;
  font-family: "Times New Roman", Times, serif;
  font-size: 10pt; line-height: 1.22; color: #111; background: #fff;
  hyphens: auto; -webkit-hyphens: auto;
}
.cols { column-count: 2; column-gap: 0.22in; }
.titleblock, .abstract { column-span: all; }
.titleblock { text-align: center; margin: 0 0 10pt; }
.titleblock h1 { font-size: 15pt; line-height: 1.2; margin: 0 0 7pt; font-weight: bold; }
.titleblock .author { font-size: 10.5pt; margin: 0 0 2pt; text-align: center; }
.titleblock .date { font-size: 9.5pt; color: #444; text-align: center; }
.abstract {
  font-size: 9.5pt; line-height: 1.28; margin: 8pt 0 4pt; padding: 7pt 10pt;
  background: #f4f8f7; border-left: 2.5pt solid #0F766E; text-align: justify;
}
.abstract p { margin: 0; }
.abstract .abstract-title { text-align: center; font-weight: bold; margin-bottom: 4pt; }
h2 { font-size: 11pt; color: #0F766E; margin: 11pt 0 4pt; break-after: avoid; }
h2 .num, h3 .num { font-weight: bold; }
h3 { font-size: 10pt; margin: 8pt 0 3pt; break-after: avoid; }
p { margin: 0 0 4pt; text-align: justify; }
ul, ol { margin: 2pt 0 5pt 13pt; padding: 0; }
li { margin: 0 0 2.5pt; text-align: justify; }
code.mono { font-family: "Courier New", monospace; font-size: 8.6pt; hyphens: none; }
.math { font-family: "Times New Roman", serif; font-style: italic; white-space: nowrap; }
table.booktabs { border-collapse: collapse; width: 100%; margin: 6pt 0 7pt; font-size: 8.6pt; }
table.booktabs caption {
  caption-side: top; text-align: left; font-size: 8.6pt; padding-bottom: 3pt;
  color: #333; font-style: italic;
}
table.booktabs thead th {
  font-weight: normal; border-bottom: 0.6pt solid #000; padding: 2.5pt 3pt; text-align: left;
}
table.booktabs tbody td { padding: 2pt 3pt; text-align: left; }
table.booktabs tbody + tbody tr:first-child td { border-top: 0.4pt solid #000; }
table.booktabs tbody:last-of-type tr:last-child td { border-bottom: 0.6pt solid #000; }
figure.float { margin: 7pt 0; break-inside: avoid; text-align: center; }
figure.float img { width: 100%; max-width: 100%; }
figure.float figcaption {
  font-size: 8.6pt; color: #333; text-align: left; padding-top: 3pt; font-style: italic;
}
ol.bibliography { font-size: 9pt; margin-left: 15pt; }
ol.bibliography li { margin-bottom: 3pt; text-align: left; }
</style>
</head>
<body>
<div class="cols">
<div class="titleblock">
<h1>{{TITLE}}</h1>
<p class="author">{{AUTHOR}}</p>
<p class="date">{{DATE}}</p>
</div>
{{BODY}}
</div>
</body>
</html>
"""


if __name__ == "__main__":
    build()
