#!/usr/bin/env python3
"""Validate the JSON contract for grounded-intro-related-work.

Usage:
    python3 scripts/validate_output.py OUTPUT.json [--input NORMALIZED_INPUT.json]

Mechanical checks cover schema, citation closure, verbatim evidence provenance,
route locality, gap evidence links, and contribution alignment. They do not
prove semantic entailment. Exit status is 0 on success and 1 on failure.
"""

import argparse
import json
import re
import sys
from pathlib import Path


CITATION_RE = re.compile(r"\[C\d{3,}\]")
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?%?")
ROUTE_HEADING_RE = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.MULTILINE)
MISSING_CITATION = "[引用缺失: 需人工补充]"
TITLE_ONLY = "[仅基于标题]"
INSUFFICIENT_ROUTE = "[文献不足，未做比较]"
STATUSES = {"完成", "需人工补充", "无法判断"}
BASES = {"title", "keywords", "abstract", "full_text", "user_notes"}
ROLES = {"review", "foundational", "research", "unknown"}
GAP_TYPES = {
    "common_limitation",
    "uncovered_scenario",
    "conflicting_findings",
    "insufficient_evidence",
}
PRESENT_WORK_FIELDS = {"method_description", "result_description", "scope"}
TOP_LEVEL = {
    "case_id",
    "introduction",
    "related_work",
    "citation_map",
    "research_gap",
    "route_analysis",
    "contribution_alignment",
    "flag_issues",
    "status",
    "uncertainties",
}


def load_json(path):
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取 JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} 的顶层必须是 JSON object")
    return value


def is_nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def normalize_text(value):
    return re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else ""


def excerpt_in(excerpt, source):
    excerpt = normalize_text(excerpt)
    source = normalize_text(source)
    return bool(excerpt) and excerpt in source


def citations_in(text):
    return CITATION_RE.findall(text)


def has_detailed_evidence(record):
    return any(is_nonempty_string(record.get(field)) for field in ("abstract", "full_text", "notes"))


def source_for_basis(record, basis):
    if basis == "title":
        return record.get("title", "")
    if basis == "keywords":
        keywords = record.get("keywords", [])
        return "\n".join(keywords) if isinstance(keywords, list) else ""
    if basis == "user_notes":
        return record.get("notes", "")
    return record.get(basis, "")


def parse_route_sections(related_work):
    matches = list(ROUTE_HEADING_RE.finditer(related_work))
    sections = {}
    duplicate_names = []
    for index, match in enumerate(matches):
        name = match.group(1).strip()
        if name in sections:
            duplicate_names.append(name)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(related_work)
        sections[name] = related_work[match.end():end]
    return matches, sections, duplicate_names


def validate(output, normalized_input=None):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    missing_keys = sorted(TOP_LEVEL - set(output))
    require(not missing_keys, "缺少顶层字段: " + ", ".join(missing_keys))
    if missing_keys:
        return errors

    require(output["case_id"] is None or isinstance(output["case_id"], str), "case_id 必须是 string 或 null")
    for field in ("introduction", "related_work"):
        require(isinstance(output[field], str), f"{field} 必须是 string")
    require(isinstance(output["citation_map"], dict), "citation_map 必须是 object")
    require(isinstance(output["research_gap"], dict), "research_gap 必须是 object")
    require(isinstance(output["route_analysis"], list), "route_analysis 必须是 array")
    require(isinstance(output["contribution_alignment"], list), "contribution_alignment 必须是 array")
    require(isinstance(output["flag_issues"], list), "flag_issues 必须是 array")
    require(output["status"] in STATUSES, "status 值无效")
    require(string_list(output["uncertainties"]), "uncertainties 必须是 string array")
    if errors:
        return errors

    introduction = output["introduction"]
    related_work = output["related_work"]
    citation_map = output["citation_map"]
    routes = output["route_analysis"]
    alignments = output["contribution_alignment"]
    issues = output["flag_issues"]
    status = output["status"]
    paragraphs = introduction.split("\n\n") if introduction else []

    sequence = citations_in(introduction + related_work)
    expected_sequence = [f"[C{index:03d}]" for index in range(1, len(sequence) + 1)]
    require(
        sequence == expected_sequence,
        "引用标记必须按正文出现顺序从 [C001] 连续编号，且每个标记只出现一次",
    )
    require(set(sequence) == set(citation_map), "正文引用标记与 citation_map 的键必须完全一致")

    cited_ids = set()
    title_only_cited_ids = set()
    for marker, entry in citation_map.items():
        require(isinstance(entry, dict), f"{marker} 的映射必须是 object")
        if not isinstance(entry, dict):
            continue
        required = {
            "literature_id",
            "claim",
            "evidence_basis",
            "evidence_excerpt",
            "source_role",
            "flags",
        }
        require(required <= set(entry), f"{marker} 缺少字段: " + ", ".join(sorted(required - set(entry))))
        if not required <= set(entry):
            continue
        literature_id = entry["literature_id"]
        require(is_nonempty_string(literature_id), f"{marker}.literature_id 必须非空")
        if isinstance(literature_id, str):
            cited_ids.add(literature_id)
        require(is_nonempty_string(entry["claim"]), f"{marker}.claim 必须非空")
        require(entry["evidence_basis"] in BASES, f"{marker}.evidence_basis 值无效")
        require(is_nonempty_string(entry["evidence_excerpt"]), f"{marker}.evidence_excerpt 必须非空")
        require(entry["source_role"] in ROLES, f"{marker}.source_role 值无效")
        require(string_list(entry["flags"]), f"{marker}.flags 必须是 string array")
        if not string_list(entry["flags"]):
            continue
        if TITLE_ONLY in entry["flags"]:
            title_only_cited_ids.add(literature_id)
            require(
                entry["evidence_basis"] in {"title", "keywords"},
                f"{marker} 标题-only 引用的 evidence_basis 只能是 title 或 keywords",
            )
            require(status != "完成", f"使用 {marker} 的标题-only 证据时状态不得为完成")

    issue_tags = []
    for index, issue in enumerate(issues):
        require(isinstance(issue, dict), f"flag_issues[{index}] 必须是 object")
        if not isinstance(issue, dict):
            continue
        required = {"issue", "location", "literature_id", "detail"}
        require(required <= set(issue), f"flag_issues[{index}] 缺少字段: " + ", ".join(sorted(required - set(issue))))
        if required <= set(issue):
            require(is_nonempty_string(issue["issue"]), f"flag_issues[{index}].issue 必须非空")
            require(is_nonempty_string(issue["location"]), f"flag_issues[{index}].location 必须非空")
            require(is_nonempty_string(issue["detail"]), f"flag_issues[{index}].detail 必须非空")
            issue_tags.append(issue["issue"])
    if status == "完成":
        require(not issues, "完成状态不得包含未解决的 flag_issues")
    if MISSING_CITATION in introduction + related_work:
        require("[引用缺失]" in issue_tags, "正文存在引用缺失标记但未登记 flag_issues")
        require(status != "完成", "存在引用缺失时状态不得为完成")
    if TITLE_ONLY in issue_tags:
        require(status != "完成", "存在标题-only 问题时状态不得为完成")

    if introduction:
        require(len(paragraphs) == 4, "introduction 必须由空行分隔为四段")
        first_paragraph_citations = citations_in(paragraphs[0])
        has_foundation = any(
            isinstance(citation_map.get(marker), dict)
            and citation_map[marker].get("source_role") in {"review", "foundational"}
            for marker in first_paragraph_citations
        )
        if not has_foundation:
            require(MISSING_CITATION in paragraphs[0], "背景段缺少综述或基础文献时必须显式标记引用缺失")
            require("[引用缺失]" in issue_tags, "背景段证据不足未登记 flag_issues")
            require(status != "完成", "背景段无综述或基础文献时状态不得为完成")
    elif status != "无法判断":
        errors.append("非空文献库分支不得静默省略 introduction；无法写作时须说明原因")

    gap = output["research_gap"]
    gap_required = {
        "statement",
        "derived_from",
        "derivation_type",
        "evidence_links",
        "mapping_to_contribution",
    }
    require(gap_required <= set(gap), "research_gap 缺少字段: " + ", ".join(sorted(gap_required - set(gap))))
    derived_from = []
    evidence_links = []
    gap_type = None
    if gap_required <= set(gap):
        require(isinstance(gap["statement"], str), "research_gap.statement 必须是 string")
        require(string_list(gap["derived_from"]), "research_gap.derived_from 必须是 string array")
        require(gap["derivation_type"] in GAP_TYPES, "research_gap.derivation_type 值无效")
        require(isinstance(gap["evidence_links"], list), "research_gap.evidence_links 必须是 array")
        require(isinstance(gap["mapping_to_contribution"], str), "research_gap.mapping_to_contribution 必须是 string")
        gap_type = gap["derivation_type"]
        if string_list(gap["derived_from"]):
            derived_from = gap["derived_from"]
            require(len(derived_from) == len(set(derived_from)), "research_gap.derived_from 不得含重复 ID")
            require(set(derived_from) <= cited_ids, "research_gap.derived_from 只能包含正文已引用的文献 ID")
        if isinstance(gap["evidence_links"], list):
            evidence_links = gap["evidence_links"]
        if gap_type == "insufficient_evidence":
            require(not derived_from, "证据不足时 derived_from 必须为空")
            require(not evidence_links, "证据不足时 evidence_links 必须为空")
            require("[引用缺失]" in issue_tags, "空白证据不足必须登记 [引用缺失]")
            require(status != "完成", "空白证据不足时状态不得为完成")
        else:
            require(is_nonempty_string(gap["statement"]), "确定性空白 statement 必须非空")
            require(is_nonempty_string(gap["mapping_to_contribution"]), "确定性空白 mapping_to_contribution 必须非空")
            require(len(derived_from) >= 2, "确定性研究空白至少需要两条已引文献")
            require(len(evidence_links) >= 2, "确定性研究空白至少需要两条 evidence_links")
            require(not (set(derived_from) & title_only_cited_ids), "标题-only 文献不得支撑确定性研究空白")
            link_ids = []
            shared_dimensions = []
            third_paragraph_citations = set(citations_in(paragraphs[2])) if len(paragraphs) == 4 else set()
            for index, link in enumerate(evidence_links):
                require(isinstance(link, dict), f"research_gap.evidence_links[{index}] 必须是 object")
                if not isinstance(link, dict):
                    continue
                required = {"literature_id", "citation_marker", "limitation_excerpt", "shared_dimension"}
                require(required <= set(link), f"evidence_links[{index}] 缺少必要字段")
                if not required <= set(link):
                    continue
                literature_id = link["literature_id"]
                marker = link["citation_marker"]
                link_ids.append(literature_id)
                shared_dimensions.append(link["shared_dimension"])
                require(is_nonempty_string(literature_id), f"evidence_links[{index}].literature_id 必须非空")
                require(is_nonempty_string(link["limitation_excerpt"]), f"evidence_links[{index}].limitation_excerpt 必须非空")
                require(is_nonempty_string(link["shared_dimension"]), f"evidence_links[{index}].shared_dimension 必须非空")
                require(marker in third_paragraph_citations, f"evidence_links[{index}] 的引用必须位于引言第三段")
                require(
                    isinstance(citation_map.get(marker), dict)
                    and citation_map[marker].get("literature_id") == literature_id,
                    f"evidence_links[{index}] 的引用标记与文献 ID 不一致",
                )
            require(set(link_ids) == set(derived_from), "derived_from 必须与 evidence_links 的文献 ID 集合一致")
            require(
                bool(shared_dimensions) and len(set(shared_dimensions)) == 1,
                "确定性空白的所有 evidence_links 必须使用同一 shared_dimension",
            )

    headings, sections, duplicate_names = parse_route_sections(related_work)
    route_names = [route.get("route_name") for route in routes if isinstance(route, dict)]
    require(not duplicate_names, "related_work 路线标题不得重复: " + ", ".join(duplicate_names))
    if routes:
        require(bool(headings), "有 route_analysis 时 related_work 必须使用 ## 路线标题")
        require(related_work.lstrip().startswith("## "), "related_work 必须从第一个 ## 路线标题开始")
        require(set(route_names) == set(sections), "related_work 标题必须与 route_analysis.route_name 一一对应")
    route_ids = set()
    for index, route in enumerate(routes):
        require(isinstance(route, dict), f"route_analysis[{index}] 必须是 object")
        if not isinstance(route, dict):
            continue
        required = {
            "route_name",
            "basis",
            "literature_ids",
            "comparison_dimensions",
            "tradeoff_summary",
            "flags",
        }
        require(required <= set(route), f"route_analysis[{index}] 缺少字段: " + ", ".join(sorted(required - set(route))))
        if not required <= set(route):
            continue
        route_name = route["route_name"]
        require(is_nonempty_string(route_name), f"route_analysis[{index}].route_name 必须非空")
        require(is_nonempty_string(route["basis"]), f"route_analysis[{index}].basis 必须非空")
        require(string_list(route["literature_ids"]), f"route_analysis[{index}].literature_ids 必须是 string array")
        require(string_list(route["comparison_dimensions"]), f"route_analysis[{index}].comparison_dimensions 必须是 string array")
        require(isinstance(route["tradeoff_summary"], str), f"route_analysis[{index}].tradeoff_summary 必须是 string")
        require(string_list(route["flags"]), f"route_analysis[{index}].flags 必须是 string array")
        if not string_list(route["literature_ids"]) or not string_list(route["flags"]):
            continue
        ids = route["literature_ids"]
        route_ids.update(ids)
        section = sections.get(route_name, "")
        section_citations = citations_in(section)
        section_ids = {
            citation_map[marker].get("literature_id")
            for marker in section_citations
            if isinstance(citation_map.get(marker), dict)
        }
        require(set(ids) <= section_ids, f"路线 {route_name} 的文献必须在自己的路线标题下引用")
        require(bool(ids), f"route_analysis[{index}] 不得为空路线")
        require(len(ids) == len(set(ids)), f"route_analysis[{index}] 含重复文献 ID")
        require(len(ids) <= 4, f"route_analysis[{index}] 的代表性文献不得超过 4 条")
        insufficient = INSUFFICIENT_ROUTE in route["flags"]
        if insufficient:
            require(INSUFFICIENT_ROUTE in section, f"路线 {route_name} 的文献不足标记必须位于本路线段落")
            require(
                any(
                    isinstance(issue, dict)
                    and issue.get("issue") == INSUFFICIENT_ROUTE
                    and issue.get("location") == f"related_work.{route_name}"
                    for issue in issues
                ),
                f"路线 {route_name} 的文献不足问题位置必须为 related_work.{route_name}",
            )
            require(status != "完成", "存在文献不足路线时状态不得为完成")
            require(not route["comparison_dimensions"], f"文献不足路线 {route_name} 不得设置比较维度")
            require(is_nonempty_string(route["tradeoff_summary"]), f"文献不足路线 {route_name} 必须说明无法比较的原因")
        else:
            require(INSUFFICIENT_ROUTE not in section, f"可比较路线 {route_name} 不得出现文献不足标记")
            require(len(ids) >= 2, f"route_analysis[{index}] 可比较路线至少需要 2 条文献")
            require(bool(route["comparison_dimensions"]), f"route_analysis[{index}] 至少需要一个比较维度")
            require(is_nonempty_string(route["tradeoff_summary"]), f"route_analysis[{index}] 需要非空的取舍综合说明")
    if status == "完成":
        require(bool(routes), "完成状态至少需要一条路线分析")

    for index, alignment in enumerate(alignments):
        require(isinstance(alignment, dict), f"contribution_alignment[{index}] 必须是 object")
        if not isinstance(alignment, dict):
            continue
        require({"contribution_excerpt", "evidence"} <= set(alignment), f"contribution_alignment[{index}] 缺少必要字段")
        if not {"contribution_excerpt", "evidence"} <= set(alignment):
            continue
        require(is_nonempty_string(alignment["contribution_excerpt"]), f"contribution_alignment[{index}].contribution_excerpt 必须非空")
        if len(paragraphs) == 4:
            require(
                excerpt_in(alignment["contribution_excerpt"], paragraphs[3]),
                f"contribution_alignment[{index}] 的贡献摘录必须逐字来自引言第四段",
            )
        require(isinstance(alignment["evidence"], list) and bool(alignment["evidence"]), f"contribution_alignment[{index}].evidence 必须非空")
        if isinstance(alignment["evidence"], list):
            for evidence_index, evidence in enumerate(alignment["evidence"]):
                require(isinstance(evidence, dict), f"contribution_alignment[{index}].evidence[{evidence_index}] 必须是 object")
                if not isinstance(evidence, dict):
                    continue
                require({"source_field", "source_excerpt"} <= set(evidence), "贡献证据缺少 source_field 或 source_excerpt")
                if {"source_field", "source_excerpt"} <= set(evidence):
                    require(evidence["source_field"] in PRESENT_WORK_FIELDS, "贡献证据 source_field 值无效")
                    require(is_nonempty_string(evidence["source_excerpt"]), "贡献证据 source_excerpt 必须非空")
    if status == "完成":
        require(bool(alignments), "完成状态至少需要一条 contribution_alignment")

    if normalized_input is not None:
        require(output["case_id"] == normalized_input.get("case_id"), "输出 case_id 必须与输入完全一致")
        library = normalized_input.get("literature_library")
        require(isinstance(library, list), "归一化输入必须包含 literature_library array")
        if isinstance(library, list):
            records = {}
            for index, record in enumerate(library):
                if not isinstance(record, dict) or not is_nonempty_string(record.get("id")):
                    errors.append(f"输入 literature_library[{index}] 缺少非空 id")
                    continue
                literature_id = record["id"]
                if literature_id in records:
                    errors.append(f"输入文献 ID 重复: {literature_id}")
                records[literature_id] = record
                if record.get("source_type", "unknown") not in ROLES:
                    errors.append(f"输入文献 {literature_id} 的 source_type 无效")
            allowed_ids = set(records)
            require(cited_ids <= allowed_ids, "citation_map 含文献库之外的 ID: " + ", ".join(sorted(cited_ids - allowed_ids)))
            require(route_ids <= allowed_ids, "route_analysis 含文献库之外的 ID: " + ", ".join(sorted(route_ids - allowed_ids)))
            for index, issue in enumerate(issues):
                if isinstance(issue, dict) and issue.get("literature_id") is not None:
                    require(issue.get("literature_id") in allowed_ids, f"flag_issues[{index}] 含文献库之外的 literature_id")

            for marker, entry in citation_map.items():
                if not isinstance(entry, dict):
                    continue
                record = records.get(entry.get("literature_id"))
                if record is None:
                    continue
                basis = entry.get("evidence_basis")
                require(
                    basis in BASES and excerpt_in(entry.get("evidence_excerpt"), source_for_basis(record, basis)),
                    f"{marker}.evidence_excerpt 不是所声明输入字段的逐字片段",
                )
                require(
                    entry.get("source_role") == record.get("source_type", "unknown"),
                    f"{marker}.source_role 必须与输入 source_type 一致",
                )
                if not has_detailed_evidence(record):
                    flags = entry.get("flags", [])
                    require(TITLE_ONLY in flags, f"{marker} 对应记录缺少摘要，必须标记 [仅基于标题]")
                    require(
                        any(
                            isinstance(issue, dict)
                            and issue.get("issue") == TITLE_ONLY
                            and issue.get("literature_id") == record["id"]
                            for issue in issues
                        ),
                        f"{marker} 的标题-only 文献必须按文献 ID 登记 flag_issues",
                    )

            for route in routes:
                if not isinstance(route, dict) or not string_list(route.get("literature_ids")):
                    continue
                ids = route["literature_ids"]
                detailed_ids = [literature_id for literature_id in ids if literature_id in records and has_detailed_evidence(records[literature_id])]
                title_only_ids = set(ids) - set(detailed_ids)
                insufficient = INSUFFICIENT_ROUTE in route.get("flags", [])
                if len(detailed_ids) < 2 or title_only_ids:
                    require(insufficient, f"路线 {route.get('route_name')} 缺少两条详细证据或含标题-only 记录，必须标记文献不足")
                else:
                    require(not insufficient, f"路线 {route.get('route_name')} 具有两条以上详细证据，不得伪标文献不足")

            if gap_type and gap_type != "insufficient_evidence":
                for index, link in enumerate(evidence_links):
                    if not isinstance(link, dict):
                        continue
                    record = records.get(link.get("literature_id"))
                    if record is None:
                        errors.append(f"evidence_links[{index}] 含文献库之外的 ID")
                        continue
                    require(has_detailed_evidence(record), f"evidence_links[{index}] 不得使用标题-only 文献")
                    detailed_sources = [record.get(field, "") for field in ("abstract", "full_text", "notes")]
                    require(
                        any(excerpt_in(link.get("limitation_excerpt"), source) for source in detailed_sources),
                        f"evidence_links[{index}].limitation_excerpt 不是该文献详细证据的逐字片段",
                    )

            if not library:
                require(status == "无法判断", "空文献库必须返回 status: 无法判断")
                require(introduction == "" and related_work == "", "空文献库不得生成正文")
                require(not citation_map and not routes and not alignments, "空文献库不得生成引用、路线或贡献对齐")
                require(not derived_from and not evidence_links, "空文献库的空白证据必须为空")
                require(gap.get("statement") == "未提供文献库", "空文献库 statement 必须为未提供文献库")
                require(gap.get("derivation_type") == "insufficient_evidence", "空文献库 derivation_type 必须为 insufficient_evidence")
                require(gap.get("mapping_to_contribution") == "", "空文献库 mapping_to_contribution 必须为空")
                expected_issue = {
                    "issue": "[引用缺失]",
                    "location": "literature_library",
                    "literature_id": None,
                    "detail": "未提供文献库",
                }
                require(issues == [expected_issue], "空文献库 flag_issues 必须严格符合输出契约")
                require(output["uncertainties"] == ["未提供文献库"], "空文献库 uncertainties 必须仅含未提供文献库")
            else:
                require(status != "无法判断", "非空文献库不得使用空文献库的无法判断分支")
                present_work = normalized_input.get("present_work")
                require(isinstance(present_work, dict), "非空文献库输入必须包含 present_work object")
                if isinstance(present_work, dict):
                    method_missing = not is_nonempty_string(present_work.get("method_description"))
                    result_missing = not is_nonempty_string(present_work.get("result_description"))
                    if method_missing:
                        require("[方法材料缺失]" in issue_tags, "方法材料为空时必须登记 [方法材料缺失]")
                        require(status != "完成", "方法材料为空时状态不得为完成")
                    if result_missing:
                        require("[结果材料缺失]" in issue_tags, "结果材料为空时必须登记 [结果材料缺失]")
                        require(status != "完成", "结果材料为空时状态不得为完成")
                    aligned_source_texts = []
                    for alignment_index, alignment in enumerate(alignments):
                        if not isinstance(alignment, dict) or not isinstance(alignment.get("evidence"), list):
                            continue
                        for evidence_index, evidence in enumerate(alignment["evidence"]):
                            if not isinstance(evidence, dict):
                                continue
                            source_field = evidence.get("source_field")
                            source_excerpt = evidence.get("source_excerpt")
                            if source_field in PRESENT_WORK_FIELDS:
                                require(
                                    excerpt_in(source_excerpt, present_work.get(source_field, "")),
                                    f"contribution_alignment[{alignment_index}].evidence[{evidence_index}] 不是 present_work.{source_field} 的逐字片段",
                                )
                                aligned_source_texts.append(source_excerpt if isinstance(source_excerpt, str) else "")
                    if len(paragraphs) == 4:
                        aligned_text = " ".join(aligned_source_texts)
                        for token in NUMBER_RE.findall(paragraphs[3]):
                            require(token in aligned_text, f"引言第四段数值 {token} 未出现在贡献对齐证据中")

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="待校验的输出 JSON")
    parser.add_argument("--input", dest="normalized_input", help="归一化输入 JSON，用于证据与贡献来源检查")
    args = parser.parse_args()
    try:
        output = load_json(args.output)
        normalized_input = load_json(args.normalized_input) if args.normalized_input else None
    except ValueError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    errors = validate(output, normalized_input)
    if errors:
        print("FAIL:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("OK: JSON 结构、引用闭环、证据来源、路线定位、空白证据链与贡献对齐检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
