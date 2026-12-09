# `grounded-intro-related-work` 使用与方法说明

## 1. 用途与边界

本 Skill 用于依据用户提供的**封闭文献库**以及本文方法、结果材料，生成论文引言与相关工作，并返回可核验的 JSON。适用于需要限制引用来源、按方法路线或问题设定比较文献、追溯研究空白及核对贡献边界的写作任务。

不适用于脱离输入文献库的自由检索综述、单纯语言润色、参考文献元数据补全或其他章节写作。Skill 不会主动补充池外文献，也不会用先验知识填补证据缺口。

## 2. 文件组成

```text
 SKILL.md
references/
├── input-and-evidence.md
├── output-contract.md
└── source-notes.md
 scripts/
└── validate_output.py
```

- `SKILL.md`：执行流程、判断规则、异常分支和交付前检查。
- `references/input-and-evidence.md`：输入字段、文献卡、证据映射、贡献对齐和段落蓝图。
- `references/output-contract.md`：JSON 字段、引用格式、空白证据链、路线定位及贡献对齐要求。
- `references/source-notes.md`：方法参考及采用范围，不是可引用文献库。
- `scripts/validate_output.py`：输出校验器，仅使用 Python 标准库。

## 3. 方法说明

Skill 按以下顺序执行：

1. **归一化输入**：读取 `case_id`、`literature_library`、`present_work` 和输出语言，保留输入标识，不补造未知元数据。
2. **建立文献卡与证据映射**：提取 ID、题名、年份、来源类型、方法关键词、核心结论、限制和原文摘录。每个拟写论断先关联文献库内 ID 与证据位置。
3. **路线聚类**：根据摘要或关键词中的方法特征、问题设定分组。每条可比较路线选取 2–4 篇具有详细证据的文献，围绕共同维度比较取舍，不按年份或逐篇摘要排列。
4. **推导研究空白**：至少两条已引文献必须明示共同限制、共同未覆盖场景或可比条件下的冲突结论。`derived_from` 与逐来源 `evidence_links` 必须一致；真实但无关的摘录不得拼接成空白。
5. **生成四段式引言与路线化相关工作**：引言依次为领域背景、已有路线、未解决瓶颈、本文贡献。相关工作以唯一 `## <route_name>` 标题组织各路线。
6. **对齐贡献并输出 JSON**：第四段贡献通过 `contribution_alignment` 回指 `present_work` 的方法、结果和适用范围；数值必须有输入依据。输出前执行引用、证据、路线、空白和异常状态检查。

### 证据不足时的处理

- 缺少对应文献：在正文标记 `[引用缺失: 需人工补充]`，不得引入外部引用。
- 只有标题：标记 `[仅基于标题]`，只能作主题存在性陈述，不得支撑结论、有效比较或确定性空白。
- 路线不足两条详细证据：标记 `[文献不足，未做比较]`，不强行凑数。
- 空白证据不足：`derivation_type` 设为 `insufficient_evidence`，不得写成确定性“尚未研究”。
- 文献库为空：返回 `status: "无法判断"`，原因为 `未提供文献库`，不生成正文。
- 背景缺少综述或基础文献：保留引用缺失标记，状态不得为 `完成`。

## 4. 输入要求

调用时提供以下结构。字段名不同的材料应先归一化；不得为了补齐字段而添加材料中没有的事实。

| 字段 | 必需性 | 内容 |
|---|---|---|
| `case_id` | 可选 | 案例标识；未提供时为 `null` |
| `literature_library` | 必需 | 文献记录数组；为空时进入无法判断分支 |
| `literature_library[].id` | 必需 | 文献库内唯一 ID |
| `title`、`year`、`keywords` | 按输入提供 | 仅复制已知信息，不推测缺失值 |
| `source_type` | 建议提供 | `review`、`foundational`、`research` 或 `unknown` |
| `abstract`、`full_text`、`notes` | 至少一项用于详细证据 | 三者均缺失时按标题-only 处理；笔记应保留页码或章节定位 |
| `present_work.method_description` | 贡献写作所需 | 本文方法、输入、步骤和适用条件 |
| `present_work.result_description` | 结果贡献所需 | 指标、数值、比较对象和实验条件 |
| `present_work.scope` | 建议提供 | 适用对象、实验范围和不可外推的边界 |
| `language` | 可选 | 输出语言 |

## 5. 最小调用方式

Skill 是由 Agent 执行的指令集，不是独立命令行程序。调用时将 Skill 文件夹提供给 Agent，并发送调用提示和归一化输入。

`minimal-invocation-example.json` 给出完整的最小示例：

- `request`：发送给 Agent 的调用提示；
- `input`：完全虚构的文献库与本文工作材料；
- `expected_output`：符合输出契约的示例结果，仅演示结构，不要求实际生成文本逐字一致。

调用提示的核心形式为：

```text
请仅依据 input.literature_library 撰写引言与相关工作，并根据 input.present_work 对齐贡献。
遵循 grounded-intro-related-work 的规则，返回规定 JSON；不得引入外部文献。
```

## 6. 输出说明

输出必须是可解析的 JSON，不使用 Markdown 代码围栏。核心字段包括：

| 字段 | 内容 |
|---|---|
| `case_id` | 与输入一致的案例标识 |
| `introduction` | 四段式引言全文 |
| `related_work` | 按路线组织的相关工作全文 |
| `citation_map` | 引用标记到文献 ID、论断和证据原文的映射 |
| `research_gap` | 空白陈述、`derived_from`、推导类型、逐来源证据及贡献映射 |
| `route_analysis` | 路线依据、代表文献、比较维度与不足标记 |
| `contribution_alignment` | 第四段贡献与本文输入材料的逐句对齐 |
| `flag_issues` | 引用缺失、标题-only、路线不足等问题的位置 |
| `status` | `完成`、`需人工补充` 或 `无法判断` |
| `uncertainties` | 尚需保留的不确定性 |

正文引用采用 `[C001]`、`[C002]`……，按出现顺序连续编号。一个标记对应一个具体论断；同一文献支撑另一处论断时使用新标记。

## 7. 输出校验

环境要求：Python 3，无第三方 Python 依赖。将 Agent 输出和归一化输入分别保存后，在提交包根目录运行：

```bash
python3 skill/grounded-intro-related-work/scripts/validate_output.py \
  <输出.json> \
  --input <归一化输入.json>
```

返回 `OK` 表示结构、引用闭环、摘录来源、路线定位、空白证据链和贡献对齐的机械检查通过。校验器不能自动证明自然语言语义蕴含，仍须检查论断是否忠实于原文、路线取舍是否成立、空白是否确实由共同证据推出，以及贡献是否存在非数值夸大。
