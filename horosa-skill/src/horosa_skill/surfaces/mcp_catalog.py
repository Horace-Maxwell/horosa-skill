"""MCP 资源与提示词：只读目录与高频工作流，由 `create_mcp_server` 注册，不占 tools/list。"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import anyio
from mcp.server.mcpserver import MCPServer

from horosa_skill.agent_guidance import build_technique_catalog
from horosa_skill.config import Settings
from horosa_skill.exports.registry import build_export_registry


def register_resources(mcp: MCPServer, settings: Settings) -> None:
    """MCP resources：只读目录以资源形态暴露（客户端可 @ 引用，不占 tools/list）。"""

    @mcp.resource(
        "horosa://catalog/techniques",
        name="horosa-technique-catalog",
        title="Horosa 技法目录 / technique catalog",
        description="All callable Horosa technique tools with one-line bilingual descriptions.",
        mime_type="text/markdown",
    )
    def technique_catalog_resource() -> str:
        return build_technique_catalog()

    @mcp.resource(
        "horosa://catalog/export-registry",
        name="horosa-export-registry",
        title="Horosa 导出契约注册表 / export contract registry",
        description="Machine-readable export contract (per-technique snapshot sections) mirrored from Xingque aiExport.",
        mime_type="application/json",
    )
    def export_registry_resource() -> str:
        return json.dumps(build_export_registry(), ensure_ascii=False, indent=2)

    @mcp.resource(
        "horosa://runtime/status",
        name="horosa-runtime-status",
        title="Horosa 本机 runtime 状态 / local runtime status",
        description=(
            "Where THIS server process looks for the offline runtime and local data (installed / runtime_root / "
            "data_dir / mode / version / knowledge_vectors). Read-only, never starts the runtime; `setup` compares it with the host."
        ),
        mime_type="application/json",
    )
    def runtime_status_resource() -> str:
        # 🔴 只读文件系统，绝不 start_local_services：这是 setup 的 stdio 探针在「客户端形状的环境」里读的第一样东西，
        # 用来抓「server 算出的 runtime 根 ≠ 终端里装的」（Codex 不转发 shell 环境 / GUI 客户端不读 shell 配置）。
        from horosa_skill import __version__ as _pkg_version
        from horosa_skill.knowledge import vectors as _vectors
        from horosa_skill.runtime.manager import HorosaRuntimeManager as _Manager

        manager = _Manager(settings)
        return json.dumps(
            {
                "installed": settings.runtime_current_dir.exists(),
                "runtime_root": str(settings.runtime_root),
                "data_dir": str(settings.data_dir),
                "mode": manager.runtime_mode(),
                "package_version": _pkg_version,
                "server_root": settings.server_root,
                "chart_server_root": settings.chart_server_root,
                # `setup --vectors` 的探针读这一项：依赖在不在这个 server 的环境里，只有这个进程自己知道。
                "knowledge_vectors": _vectors.status(settings),
                # 这个进程环境里不认识的 HOROSA_*（拼错 = 那一项没生效），带最接近的正确名字。
                "unknown_env": __import__("horosa_skill.config", fromlist=["unknown_env_names"]).unknown_env_names(),
            },
            ensure_ascii=False,
            indent=2,
        )


def register_library(mcp: MCPServer, service: Any) -> None:
    """资源模板：古籍与技法手册按地址直接引用（客户端里 @ 一本书）。与 horosa_knowledge_read 是同一份内容。"""

    def page(payload: dict[str, Any]) -> str:
        entry = service._local_knowledge_read(payload)
        text = entry.get("text") or entry.get("rendered_text") or "\n".join(entry.get("lines") or [])
        source = entry.get("text_source") or {}
        tail = [entry.get("citation"), " · ".join(f"{source[key]}" for key in ("name", "license", "url") if source.get(key)), entry.get("source_note"), entry.get("hint")]
        contents = [f"- {row['title']}：horosa://classics/{quote(entry['key'])}/{row['key'].rsplit('/', 1)[-1]}" for row in entry.get("chapters") or []]
        return "\n\n".join(part for part in (f"# {entry.get('title')}", "\n".join(contents) or text, "---", *(line for line in tail if line)) if part)

    @mcp.resource(
        "horosa://classics/{book}", name="horosa-classic", title="古籍目录 / a classic text",
        description="One of the 186 classics (三命通会, 滴天髓, 增删卜易…): edition and volumes. `book` = title or id.", mime_type="text/markdown",
    )
    async def classic_book(book: str) -> str:
        return await anyio.to_thread.run_sync(page, {"domain": "classics", "key": book})

    @mcp.resource(
        "horosa://classics/{book}/{volume}{?from_line}", name="horosa-classic-volume", title="古籍正文 / a volume of a classic",
        description="The text of one volume, with citation and source. `volume` = its name or number; long volumes continue with from_line.", mime_type="text/markdown",
    )
    async def classic_volume(book: str, volume: str, from_line: str = "") -> str:
        return await anyio.to_thread.run_sync(page, {"domain": "classics", "key": f"{book}/{volume}", "from_line": from_line or None})

    @mcp.resource(
        "horosa://manual/{domain}/{chapter}", name="horosa-manual", title="技法手册 / technique manual",
        description="One chapter of a 星阙 technique manual (every input and setting explained).", mime_type="text/markdown",
    )
    async def manual_chapter(domain: str, chapter: str) -> str:
        return await anyio.to_thread.run_sync(page, {"domain": domain, "key": chapter})


# 每个提示词都要求回答写明所用口径，并接上技法依据卡（结果里的 data.technique_card）。
_BASIS_RULE = (
    "口径要写明：回答开头用一行列出所用口径——技法、流派 / 分宫制 / 黄道等设置、起盘时刻与地点——取自结果里的 "
    "technique_card.settings 与 export_snapshot.settings_used，不要凭记忆写；回答末尾附上技法依据卡（technique_card）的要点。"
)


def register_prompts(mcp: MCPServer) -> None:
    """MCP prompts：高频工作流按钮化（Claude Code 里成为 /mcp__horosa__… 斜杠命令）。"""

    @mcp.prompt(
        name="quick_cast",
        title="快速起盘并解读 / quick cast & read",
        description="Cast one Horosa technique for a moment/birth and explain from the export snapshot.",
    )
    def prompt_quick_cast(technique: str = "", question: str = "") -> str:
        target = technique or "（按用户意图选择技法）"
        asked = question or "（用户尚未给出具体问题）"
        return (
            f"请用 Horosa 工具起一个「{target}」盘并解读。用户的问题：{asked}。\n"
            "流程：1) 若时间/地点/性别/流派等会改变结果的设置缺失，先按 horosa_agent_guidance 问我；"
            "2) 调用对应技法工具（用户确认后带 agent_confirmed_settings/defaults_accepted）；"
            "3) 只根据返回的 export_snapshot.export_text 分段解读——先结论、再证据段、再机会/风险/时机/建议；"
            "4) 不要手算任何术数结果。"
        )

    @mcp.prompt(
        name="natal_overview",
        title="本命总论 / natal overview",
        description="Cast a birth chart (Western / 八字 / 紫微) and write a whole-life overview that names the settings it used.",
    )
    def prompt_natal_overview(system: str = "", birth: str = "") -> str:
        return (
            f"请为我做一份本命总论（体系：{system or '按我的意图选：西洋本命盘 / 八字 / 紫微斗数，可多选'}；"
            f"出生信息：{birth or '待我提供'}）。\n"
            "流程：1) 出生日期、时刻、地点（时区）、性别、流派 / 分宫制等会改变结果的设置，缺了先按 horosa_agent_guidance 问我，"
            "不要自己补默认；2) 调用对应的本命工具（西洋 horosa_astro_chart、八字 horosa_cn_bazi_birth、紫微 horosa_cn_ziwei_birth；"
            "多个体系互相印证可用 horosa_hecan）；3) 只根据返回的 export_snapshot.export_text 写，分 性格与天赋 / 事业财富 / 感情关系 / "
            "健康作息提醒 / 人生阶段 几段，每段先结论、再引盘面证据；4) 不要手算任何盘面结果。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="annual_fortune",
        title="流年运势 / annual forecast",
        description="Run the right predictive tools for a target year and produce a structured reading that names the settings it used.",
    )
    def prompt_annual_fortune(year: str = "", birth: str = "") -> str:
        return (
            f"请为我做{year or '目标年份'}的流年运势分析（出生信息：{birth or '待我提供'}）。\n"
            "流程：1) 先确认目标年份、出生数据、地点时区等必需设置（缺了就问我）；"
            "2) 选择合适的推运工具（如 profection / solarreturn / firdaria / bazi_birth 的大运流年 / liureng_runyear），"
            "预测类必须带目标 datetime / dirZone 等字段；3) 每个结论都引用返回快照里的具体段落，按季度或月份给出时机；"
            "4) 最后按 机会 / 风险 / 时机 / 建议 汇总；不要手算任何推运结果。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="period_digest",
        title="今日 / 本周 / 本月运势 / daily, weekly or monthly digest",
        description="Read one day, week or month in BaZi, Zi Wei and transits together, with exact dates and the settings used.",
    )
    def prompt_period_digest(period: str = "", birth: str = "", focus: str = "") -> str:
        return (
            f"请为我看这段时间的运势：{period or '今天（也可以说本周 / 下周 / 本月 / 明年 3 月 / 某一天）'}；"
            f"出生信息：{birth or '待我提供'}；重点：{focus or '整体'}。\n"
            "流程：1) 出生日期、时刻、地点、性别缺了先问我；今天的日期与我所在的城市放进 context（你知道现在几号，不用问我）；"
            "2) 调 horosa_hecan，query 里照原话写时段：八字与紫微会列出那一段的流年 / 流月 / 流日，星历列出同一段的天象与行运触发本命的日期；"
            "也可以分别调 horosa_cn_bazi_birth / horosa_cn_ziwei_birth（period 给 from、to 两个公历日期）与 horosa_predict_ephemeris（startDate、endDate）；"
            "3) 只根据返回的正文写：先一句总评，再按日期列出值得注意的几天（写明是哪家给出的依据），几家说法一致的放前面，不一致的如实说明；"
            "4) 最后给宜做、少做各两三条；不要手算干支、星曜或相位，不要写吓人的断语。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="synastry",
        title="合盘 / relationship synastry",
        description="Compare two people's charts (Western synastry / composite, BaZi matching, Zi Wei comparison) and name the settings used.",
    )
    def prompt_synastry(person_a: str = "", person_b: str = "", relation: str = "") -> str:
        return (
            f"请为两个人做合盘分析（甲：{person_a or '待我提供'}；乙：{person_b or '待我提供'}；"
            f"关系：{relation or '待我说明，如伴侣 / 合作 / 亲子'}）。\n"
            "流程：1) 两个人的出生日期、时刻、地点都要齐，缺哪一方的哪一项就问我，不要替任何一方补；"
            "2) 用 horosa_astro_relative，一次可排三门：modes 含 western（西洋合盘；比较盘 / 组合盘 / 时空中点盘按我的意图选，选不准先问）、"
            "bazi（八字合婚对照）、ziwei（紫微合盘对照）；我没点名就三门都排，各门分开说，不一致的如实写明；3) 只根据返回的 export_snapshot.export_text 写："
            "吸引点、摩擦点、相处建议，每条引盘面证据；4) 不替任何一方下宿命式结论，不手算。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="single_question",
        title="一事一卦 / one question, one cast",
        description="Cast one divination (六爻 / 大六壬 / 奇门 / 卜卦 / 塔罗) for a single concrete question at its moment and name the settings used.",
    )
    def prompt_single_question(question: str = "", method: str = "") -> str:
        return (
            f"我想就一件事起一卦：{question or '（我会说明要问的具体事情）'}；方法：{method or '按问题选，选不准先问我'}。\n"
            "流程：1) 一卦只问一件事：问题不具体就先请我说清楚（问什么、关于谁、时间范围）；"
            "2) 起卦时刻用我提问的这一刻（日期、时刻、地点），需要随机起卦的方法由工具取系统随机源，不要自己编数；"
            "方法可选六爻 horosa_cn_sixyao、大六壬 horosa_cn_liureng_gods、奇门 horosa_cn_qimen、西洋卜卦 horosa_chart_horary、"
            "塔罗 horosa_cn_tarot；3) 只根据返回的 export_snapshot.export_text 回答：先给明确的倾向（成 / 不成 / 条件），"
            "再列盘面依据，最后给应期与建议；4) 不要手算，不要为同一个问题反复重起直到满意。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="export_report",
        title="导出正式报告 / export a formal report",
        description="Turn the latest run into a report (DOCX / PDF) or an interactive chart page (HTML), with the AI analysis written back.",
    )
    def prompt_export_report(format: str = "docx") -> str:
        return (
            f"请把刚才的分析导出为 {format or 'docx'} 报告。\n"
            "流程：用已有 run_id 调 horosa_report_render（format + ai_report，分析会自动写回记忆；"
            "不要用 horosa_report_from_tool 重复起盘）。报告正文要像咨询报告：直接结论开头、"
            "引用盘面证据、机会/风险/时机/建议分列、保留「排盘规则」行；不要出现 run_id/JSON 等机器元数据。"
        )

    @mcp.prompt(
        name="choose_date",
        title="择日 / choose a date",
        description="Find good days or hours for something you plan to do, inside a time window, and say why each one was picked.",
    )
    def prompt_choose_date(purpose: str = "", window: str = "", person: str = "", method: str = "") -> str:
        return (
            f"请帮我择日：要做的事是{purpose or '（我会说明）'}；时间范围：{window or '待我提供，如 2027 年 3 月'}；"
            f"当事人：{person or '待我提供，可以不给'}；方法：{method or '按事情选，选不准先问我'}。\n"
            "流程：1) 事情、时间范围、地点缺了就问我；要配命主的方法再问出生信息；"
            "2) 只要普通宜忌用黄历 horosa_cn_huanglizeri，其余按方法选对应的择日工具（奇门 horosa_cn_qimenzeri、八字 horosa_cn_bazizeri、"
            "天星 horosa_chart_election 等，拿不准先问 horosa_agent_guidance）；3) 只列工具扫出来的日子，给 3–5 个，每个写清日期、时辰、"
            "为什么选它、有什么忌讳；一个都没有就直说，并告诉我放宽哪一条会有结果；4) 不要手算，不要自己添日子；"
            "5) 选定之后可以用 horosa_report_render(format=\"ics\") 存成日历。\n"
            + _BASIS_RULE
        )

    @mcp.prompt(
        name="ask_classics",
        title="问古籍 / ask the classics",
        description="Look a question up in the 186 classic texts, quote the original with book and volume, and explain it in plain words.",
    )
    def prompt_ask_classics(question: str = "", book: str = "") -> str:
        return (
            f"请查古籍原文回答：{question or '（我会说明要查什么）'}" + (f"；只查《{book.strip('《》')}》。\n" if book else "。\n")
            + "流程：1) 用 horosa_knowledge_search（domain=\"classics\"）检索，词用书里的说法，一个词查不到就换说法再查；"
            "2) 命中之后用 horosa_knowledge_read 把那一段连同前后文读完再引，不要只凭检索片段；"
            "3) 引原文逐字照抄并写明书名与卷次，再用白话解释；几本书说法不同就并列写出来，不要合成一种；"
            "4) 查不到就说查不到，不要凭记忆补原文；5) 末尾按结果里的 source_note 写明文本来源。"
        )
