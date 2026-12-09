# Paper Tutor · 交互界面

一个可交互的论文阅读助手演示界面，调用本项目**真实的**检索与问答代码（`TfidfRetriever`、S0–S3 四个系统），不是历史数据回放。

## 启动

```bash
python app/server.py
```

然后打开 <http://127.0.0.1:8765/>。

服务默认监听 `127.0.0.1:8765`，只在本机可访问。可用环境变量 `PAPER_TUTOR_UI_PORT` 改端口。

## 配置

API 密钥放在 `app/.env.local`（已被 `.gitignore` 的 `.env.*` 规则忽略，不会提交）：

```
DEEPSEEK_API_KEY=你的密钥
PAPER_TUTOR_MODEL=deepseek-flash
OPENAI_BASE_URL=https://api.deepseek.com
```

也可以直接设成系统环境变量，优先级高于 `.env.local`。**密钥只由后端读取，前端 HTML/JS 里没有任何密钥字符串**，浏览器拿到的响应也不含密钥。

## 界面功能

按用户提供的草图重做为**聊天式布局**（全屏四层）：顶部系统标签 → 添加文件栏 → 对话区 → 底部输入栏。

- **顶部系统标签**：S0 直接回答 / S1 标准 RAG / S2 新手版 RAG / S3 误解感知，四个等宽标签单选切换（选中态朱红底）。
- **添加文件栏**：显示当前论文标题，点击打开左侧弹窗：
  - 弹窗内切换论文；点击遮罩、✕ 或 `Esc` 关闭；
  - 弹窗底部可**添加新论文**：选 PDF（≤30 MB）→ 填标题/会议/年份（可选）→ 提交。后端复用项目的 `clean_text` / `split_page_text` 切块，写入 `data/processed/` 与 `metadata.json`，重建 TF-IDF 检索器，新论文立即可被四个系统查询。
- **对话区**：用户问题以深色气泡靠右，系统回答靠左带系统色条；多轮累积，可「清空对话」。空状态给出 3 条示例题（取自 benchmark 开发集）。
- **底部输入栏**：`Ctrl/Cmd + Enter` 或点「发送」提交；回答中的 `[E1]` 引用可点击，展开证据并定位；S3 额外展示「主张审查」表（claim → verdict → evidence → 解释）；S0 标注"无检索证据"。

## API

| 端点 | 说明 |
|---|---|
| `GET /api/health` | 模型名、语料块数、论文数 |
| `GET /api/papers` | 论文列表（含 `source: user_upload` 标记）+ 每篇的开发集示例题 |
| `POST /api/papers/add` | body: `{filename, data(base64 PDF), title, venue, year}`，切块入库并重建检索器，返回新论文信息与块数 |
| `POST /api/ask` | body: `{paper_id, question, system}`，返回 answer / evidence / claim_verdicts / elapsed_ms |

后端用标准库 `http.server` 实现，无 Flask/FastAPI 依赖。新增论文会真实写入项目数据目录（PDF、pages、chunks、metadata），paper_id 自动递增；仅支持文本可提取的 PDF，扫描版会明确报错。

## 验证

```bash
node app/test_ui.js     # jsdom DOM 与交互测试（需 ../eval_replay/node_modules/jsdom）
```

已验证：四层布局渲染、系统标签切换、左侧弹窗开关（触发器/Esc）、添加论文表单与自动选中、聊天消息累积与清空、引用锚点唯一性、证据抽屉展开、claim 审查表、无运行时错误；真实 API 下 S1 提问端到端通过（1.1 秒 / 5 段证据 / 正确引用 [E1][E2][E3]）。此前真实上传验证：4.7 MB PDF → 15 页 / 62 块，0.8 秒。

## 设计说明

暖纸编辑风格（Fraunces 衬线展示 + Newsreader 正文 + IBM Plex Mono 标注），朱红作证据锚点，避免通用 AI 审美。WCAG AA 对比度、键盘焦点环、`prefers-reduced-motion` 支持。
