# JSON 输出契约

最终回复只输出一个可解析的 JSON 对象，不使用 Markdown 代码围栏，不在 JSON 前后添加说明。除下列字段外不要输出自由文本报告。

## 1. 顶层字段

| 字段 | 类型 | 要求 |
|---|---|---|
| `case_id` | `string` 或 `null` | 与输入案例标识完全一致；未提供时为 `null` |
| `introduction` | `string` | 四段式引言全文，段间使用一个空行，即 `\n\n` |
| `related_work` | `string` | 按方法路线或问题设定组织的相关工作全文 |
| `citation_map` | `object` | 每个正文引用标记对应一条证据记录 |
| `research_gap` | `object` | 空白陈述、来源 ID、推导类型、逐来源证据和贡献映射 |
| `route_analysis` | `array` | 路线聚类及代表性文献选择记录 |
| `contribution_alignment` | `array` | 第四段贡献与 `present_work` 的逐句证据对齐 |
| `flag_issues` | `array` | 所有缺失、弱证据、路线不足及输入冲突的位置 |
| `status` | `string` | `完成`、`需人工补充` 或 `无法判断` |
| `uncertainties` | `array` | 字符串列表；保留不能由输入消除的不确定性 |

## 2. 引用标记与 `citation_map`

- 正文引用统一使用 `[C001]`、`[C002]`……，按 `introduction` 后 `related_work` 的首次出现顺序连续编号。
- 一个标记只在正文出现一次，只对应一个具体论断。同一文献支撑另一处不同论断时使用新标记。
- 不得使用文献库外的作者—年份、DOI、链接或参考文献编号替代该标记。
- 每个正文标记必须在 `citation_map` 中恰好有一项，且 `citation_map` 不得包含未在正文出现的项。
- 缺文献支撑时不创建映射，在正文原位置写 `[引用缺失: 需人工补充]`，并登记 `[引用缺失]` 问题。

每项 `citation_map` 的结构为：

```json
{
  "literature_id": "<文献库内 ID>",
  "claim": "<该处论断的简述>",
  "evidence_basis": "<title|keywords|abstract|full_text|user_notes>",
  "evidence_excerpt": "<支撑该论断的输入原文短摘录>",
  "source_role": "<review|foundational|research|unknown>",
  "flags": []
}
```

`evidence_excerpt` 必须是 `evidence_basis` 所指定输入字段的逐字片段；校验时只归一化空白，不允许以改写、相似句或另一字段替代。`source_role` 必须与输入 `source_type` 一致；输入未明确时只能为 `unknown`。

标题-only 引用的 `evidence_basis` 只能是 `title` 或 `keywords`，`flags` 必须包含 `[仅基于标题]`，摘录只能来自输入标题或关键词。每个被引用的标题-only 文献都必须在 `flag_issues` 中有相同 `literature_id` 的问题项。标题-only 文献不得支撑核心结论、性能取舍、有效路线比较或确定性研究空白。

## 3. 研究空白

`research_gap` 固定包含：

```json
{
  "statement": "<空白陈述>",
  "derived_from": ["<至少两条已在正文引用的文献 ID>"],
  "derivation_type": "<common_limitation|uncovered_scenario|conflicting_findings|insufficient_evidence>",
  "evidence_links": [
    {
      "literature_id": "<文献库内 ID>",
      "citation_marker": "<引言第三段中的引用标记>",
      "limitation_excerpt": "<该来源摘要、全文或用户笔记中的限制原文>",
      "shared_dimension": "<各来源共同的限制或未覆盖场景维度>"
    }
  ],
  "mapping_to_contribution": "<本文方法或结果如何回应空白及其边界>"
}
```

确定性空白使用前三类 `derivation_type`，并满足：

- `derived_from` 至少有两条不同 ID，与 `evidence_links` 中的 ID 集合完全一致。
- 每条链接的 `citation_marker` 必须出现在引言第三段，且映射到相同文献 ID。
- `limitation_excerpt` 必须逐字来自该文献的 `abstract`、`full_text` 或 `notes`，不得来自标题-only 记录。
- 所有链接使用相同且非空的 `shared_dimension`，明确共同限制、共同未覆盖场景或冲突比较的对象与条件。
- `statement` 和 `mapping_to_contribution` 均非空，论断强度不得超出链接证据。

脚本检查上述结构与摘录来源，但不能自动判断两条摘录在语义上是否真正构成共同限制或冲突；交付前必须人工核查这一蕴含关系。

证据不足时使用 `derivation_type: "insufficient_evidence"`，`derived_from` 和 `evidence_links` 均为空，`statement` 说明材料不足，并登记 `[引用缺失]`。不得用单篇文献、标题-only 记录或泛泛的“尚未研究”充数。

## 4. 路线分析与正文定位

`related_work` 中每条路线以唯一二级标题开头，标题文本与 `route_analysis.route_name` 完全一致：

```text
## <路线名称>
<该路线的比较正文>
```

每条路线记录为：

```json
{
  "route_name": "<方法路线或问题设定名称>",
  "basis": "<来自摘要或关键词的分组依据>",
  "literature_ids": ["<该路线选入正文比较的文献 ID>"],
  "comparison_dimensions": ["<同组共用的比较维度>"],
  "tradeoff_summary": "<同维度取舍的综合说明>",
  "flags": []
}
```

- 可比较路线选取 2–4 篇具有摘要、全文或笔记的代表性文献，所有 ID 均须在自己的路线标题下被引用。
- 同组至少设置一个比较维度；取舍说明必须针对这些维度，而不是逐篇摘要。
- 路线只有一条记录，或含标题-only 记录而无法形成两条有效证据时，`flags` 加入 `[文献不足，未做比较]`；对应路线段落必须出现同一标记，`flag_issues.location` 必须为 `related_work.<route_name>`。
- 文献不足时 `comparison_dimensions` 为空，`tradeoff_summary` 只说明无法比较的原因；不得输出性能或方法取舍。
- 不得为达到两篇而跨路线拉入不相关记录，也不得按年份串联路线。

## 5. 贡献对齐

`contribution_alignment` 将引言第四段的每条贡献逐字锚定到 `present_work`：

```json
{
  "contribution_excerpt": "<引言第四段中一条贡献的逐字片段>",
  "evidence": [
    {
      "source_field": "<method_description|result_description|scope>",
      "source_excerpt": "<该输入字段中的逐字片段>"
    }
  ]
}
```

每项贡献至少有一条证据。方法、结果和适用范围分别使用对应字段，不用文献库中的他人结果支撑本文贡献。第四段出现的每个阿拉伯数字及百分比必须能在对齐证据中找到；不能使用材料未提供的数值。`present_work.method_description` 或 `result_description` 为空时，分别登记 `[方法材料缺失]` 或 `[结果材料缺失]`，状态不得为 `完成`。

脚本检查摘录和数值来源，但不能保证所有自然语言释义完全忠实；比较对象、条件和限定强度仍须人工核查。

## 6. 问题标记与状态

`flag_issues` 每项至少包含：

```json
{
  "issue": "<[引用缺失]|[仅基于标题]|[文献不足，未做比较]|[方法材料缺失]|[结果材料缺失]|[输入冲突]>",
  "location": "<introduction.paragraph_1、related_work.<路线名>、literature_library 等>",
  "literature_id": "<相关文献 ID；不适用时为 null>",
  "detail": "<具体问题及需要人工补充的内容>"
}
```

状态判定：

- `完成`：背景有合格综述或基础文献支撑，至少一条路线完成有效比较，空白有两条以上已引文献支撑，贡献与本文材料一致，且无未解决的 `flag_issues`。
- `需人工补充`：可以形成部分或全部草稿，但存在缺引用、标题-only 引用、路线不足、空白证据不足、方法或结果材料缺失、输入冲突等未解决问题。
- `无法判断`：文献库为空。此时不生成正文。

存在任何 `flag_issues` 时不得使用 `完成`。`uncertainties` 记录需要保留的限定或不确定信息，不用它掩盖应登记在 `flag_issues` 中的问题。

## 7. 空文献库返回形态

```json
{
  "case_id": null,
  "introduction": "",
  "related_work": "",
  "citation_map": {},
  "research_gap": {
    "statement": "未提供文献库",
    "derived_from": [],
    "derivation_type": "insufficient_evidence",
    "evidence_links": [],
    "mapping_to_contribution": ""
  },
  "route_analysis": [],
  "contribution_alignment": [],
  "flag_issues": [
    {
      "issue": "[引用缺失]",
      "location": "literature_library",
      "literature_id": null,
      "detail": "未提供文献库"
    }
  ],
  "status": "无法判断",
  "uncertainties": ["未提供文献库"]
}
```

若输入提供了 `case_id`，保留该值。其余字段不得因空文献库而虚构内容。

## 8. 机械校验

从 Skill 根目录运行：

```bash
python3 scripts/validate_output.py <输出.json> --input <归一化输入.json>
```

校验失败时先修复 JSON 并重新运行。脚本检查结构、引用闭环、文献 ID 白名单、摘录来源、来源角色、标题-only 使用范围、四段引言、背景证据、路线归属与文献数量、空白证据链、贡献对齐及空库形态。语义蕴含、路线取舍和贡献释义仍须按 `SKILL.md` 人工核查，不能以脚本通过代替内容审查。
