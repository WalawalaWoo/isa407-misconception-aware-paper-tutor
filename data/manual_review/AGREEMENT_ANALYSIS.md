# 人工标注一致性重算与分析（2026-12-09 更新）

## 1. 输入与数据处理

- **评审员1**：真实人工标注，12/12 完整，已保存在主表 `s3_annotation.csv` 的 `reviewer1_*` 列。
- **评审员2**：真实人工复核，来自用户提供的 `D:/02.csv`。该文件的表头沿用模板写成 `reviewer1_success / reviewer1_citation / reviewer1_unsupported_claim / reviewer1_notes`，但按用户说明作为**评审员2**的标注处理；映射后写入主表 `reviewer2_*` 列。12 个 `case_id` 一一对应，标签值均在受控词表内。
- **自动裁判**：`data/system_runs/s3_test_deepseek-flash_top5_judged_evidencefix.jsonl` 的 `judgment.success`，即 RESULTS.md 主分析使用的自动判定。
- **备注字段**：`D:/02.csv` 的 notes 全为空，因此主表中 reviewer2 的备注列为空；标签列不受影响。
- **脚本更新**：`scripts/merge_annotations.py` 新增 `--reviewer2-prefix reviewer1`，用于这类未改表头的二号 worksheet 导出，避免今后手工改列名。

## 2. 重算结果（`scripts/compute_manual_agreement.py`）

| 指标 | 数值 | 解读 |
|---|---:|---|
| 双人 success 原始一致率 | **0.667（8/12）** | 两位评审员只在 8 题上一致 |
| 双人 success Cohen's κ | **−0.20** | 低于随机一致；rubric 对“成功”的定义明显不对齐 |
| 双人 unsupported claim 原始一致率 | **0.833（10/12）** | 相对更接近，但阳性样本很少 |
| 双人 unsupported claim Cohen's κ | **0.43** | 一般水平，受低发生率影响，置信区间会很宽 |
| 双人 citation 原始一致率（补充计算） | 0.583（7/12） | 引用质量判定分歧更大 |
| 双人 citation Cohen's κ（补充计算） | **−0.25** | 同样低于随机一致 |
| 评审员1 vs 自动裁判 success | **0.667（8/12）** | 分歧题：case_03、06、07、11 |
| 评审员2 vs 自动裁判 success | **0.667（8/12）** | 分歧题：case_07、08、11、12 |
| 两名评审员多数票 vs 自动裁判（补充） | 10/12（83.3%） | 仅在 case_07、case_11 上双人均与裁判相反 |

> success 的 κ = −0.20 表示两名评审员之间的一致性低于随机水平，属于**有效但很差**的一致性结果：可以写入报告，但结论只能是"一致性很差、rubric 需修订"，不能表述为"完美一致"。

## 3. 逐题对照

| case | 题型 | 评审员1 success | 评审员2 success | 自动裁判 | 关键分歧 |
|---|---|---|---|---|---|
| case_03 | method | no | yes | yes | 人1认为训练配置细节不全；人2认为已足够 |
| case_06 | result | no | yes | yes | 表格数值精确性要求不同；人1判 no |
| case_07 | method | yes | yes | no | 双人均判成功，自动裁判判失败；两人在 citation 粒度上也不同 |
| case_08 | method | yes | no | yes | 两人都标 unsupported=yes，但对“是否因此失败”判断相反 |
| case_11 | misconception | yes | yes | no | 双人均接受否定式回答，自动裁判判失败 |
| case_12 | misconception | yes | no | yes | 两人都标 unsupported=no，但人2认为回答不完整 |

其余 case_01、02、04、05、09、10 三人（人1、人2、自动裁判）在 success 上全部一致为 yes。

## 4. 分歧性质分析

1. **partial credit 没有统一口径**  
   case_03、case_06 中评审员1把“缺细节/数值对齐存疑”判为失败，评审员2与自动裁判判成功；case_12 则相反，人2因完整性判失败。说明“部分正确算不算成功”没有可操作定义。

2. **unsupported claim 是否直接否决 success 不一致**  
   case_08 两人均发现无依据主张，但人1仍判成功、人2判失败。这是 unsupported κ 尚可（0.43）但 success κ 为负的直接原因之一。

3. **自动裁判在 misconception 题上偏严**  
   case_07、case_11 两名评审员都判成功，裁判都判失败。裁判似乎对“纠正误解的充分性/证据覆盖”要求更高，或把额外对比误判为 unsupported。

4. **引用质量比正确性更不稳定**  
   citation κ = −0.25，说明“supported / partial / unsupported”的边界比 success 更模糊；这也会反过来影响 success 的判定。

## 5. 对研究结论的影响

- 报告中的人工一致性结论应为：**success κ = −0.20，unsupported κ = 0.43**，且明确指出这不构成对自动裁判的验证。
- 不能声称自动裁判已被人工验证：两名评审员各自与裁判只有 8/12 一致，虽然两人多数票与裁判达到 10/12，但分歧集中在 misconception 与 partial-credit 案例。
- 两名评审员各自的人工 success 率均为 **10/12 = 83.3%**。自动裁判在这同样 12 题上同样判为成功 10 题（83.3%），与人工总量完全一致；因此分歧不在于人工更宽松或更严格，而在于**逐题标签的不可复现**。不可与 30 题锁定测试集上的 S3 成功率 93.3%（28/30）直接比较——两者分母与样本均不同。
- 主要缺口不是“再找一个人签字”，而是**先统一 rubric**：明确 partial 是否计入 success、unsupported claim 的否决规则、数值题的精确匹配要求、误解题中“否定前提 + 反例证据”的最低标准。

## 6. 建议的后续动作

1. 对 case_03、06、07、08、11、12 六题做双人复议，记录裁定理由，形成 rubric 修订版本。
2. 扩大人工复核样本，至少覆盖全部 30 道 test 题，并报告 bootstrap 置信区间。
3. 在报告里把“人工一致性”表述为低一致性/需修订，而不是验证通过。

## 7. 复现命令

```bash
python scripts/merge_annotations.py <reviewer1.csv> D:/02.csv \
  --reviewer2-prefix reviewer1 --force
python scripts/compute_manual_agreement.py data/manual_review/s3_annotation.csv \
  --output data/manual_review/s3_agreement.json
```

其中 `<reviewer1.csv>` 为评审员1原始导出；若主表已包含 reviewer1 标签，也可直接用主表作为输入进行复现校验。
