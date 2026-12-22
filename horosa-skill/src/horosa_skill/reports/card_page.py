"""盘面页（data/mcp_apps/chart-card.html）：能点、能查字、能看正文的那一页，拼好名表与释义交出去。

两处用同一页：客户端里的交互盘面卡片（surfaces/mcp_apps.py，数据由宿主给）与存成文件的盘面网页（reports/web_page.py，数据写在文件里）。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from horosa_skill.textscript import SIMPLIFIED, convert

# 广告名 → (技法键, 盘面种类, 卡片标题)。
# 每多绑一个工具，tools/list 多约 50 B（`_meta.ui.resourceUri`），全量面预算见 scripts/verify_mcp_list_budget.py。
CARD_TOOLS: dict[str, tuple[str, str, str]] = {
    "horosa_astro_chart": ("chart", "natal_wheel", "本命星盘"),
    "horosa_cn_ziwei_birth": ("ziwei_birth", "ziwei", "紫微命盘"),
    "horosa_cn_qimen": ("qimen", "qimen", "奇门盘"),
    "horosa_cn_liureng_gods": ("liureng_gods", "liureng", "六壬天地盘"),
    "horosa_cn_bazi_birth": ("bazi_birth", "bazi", "八字命盘"),
    "horosa_cn_sixyao": ("sixyao", "liuyao", "六爻卦象"),
    "horosa_astro_relative": ("relative", "bi_wheel", "合盘"),
}
CARD_TITLES_EN: dict[str, str] = {
    "horosa_astro_chart": "Natal chart", "horosa_cn_ziwei_birth": "Zi Wei chart", "horosa_cn_qimen": "Qi Men chart",
    "horosa_cn_liureng_gods": "Da Liu Ren chart", "horosa_cn_bazi_birth": "BaZi chart", "horosa_cn_sixyao": "Liu Yao hexagram",
    "horosa_astro_relative": "Synastry chart",
}

# 盘上只印一个字的名字 → 全名（按盘种）；点盘查含义、查正文都用全名（单字会命中满篇）。繁体输出时键与值一并转写（card_html）。
# 奇门：门、星、神、马星。六壬：十二天将（上游 LRConst.TIANJIANG_SHORT）与三传的六亲（子孙印「子」，与地支子同形，不收）。
# 八字：十神（上游 REL_FULL_NAME）。紫微：星名下的四化标记。
SHORT_NAMES: dict[str, dict[str, str]] = {"qimen": {
    "休": "休门", "生": "生门", "伤": "伤门", "杜": "杜门", "景": "景门", "死": "死门", "惊": "惊门", "开": "开门",
    "蓬": "天蓬", "任": "天任", "冲": "天冲", "辅": "天辅", "英": "天英", "芮": "天芮", "柱": "天柱", "心": "天心", "禽": "天禽",
    "符": "值符", "蛇": "螣蛇", "阴": "太阴", "合": "六合", "虎": "白虎", "玄": "玄武", "地": "九地", "天": "九天", "雀": "朱雀", "陈": "勾陈",
    "马": "驿马", "马 驿马": "驿马",
}, "liureng": {
    "贵": "贵人", "蛇": "螣蛇", "雀": "朱雀", "合": "六合", "勾": "勾陈", "龙": "青龙", "空": "天空", "虎": "白虎", "常": "太常", "玄": "玄武",
    "阴": "太阴", "后": "天后", "父": "父母", "兄": "兄弟", "妻": "妻财", "官": "官鬼",
}, "bazi": {
    "比": "比肩", "劫": "劫财", "食": "食神", "伤": "伤官", "才": "偏财", "财": "正财", "杀": "七杀", "官": "正官", "枭": "偏印", "印": "正印",
}, "ziwei": {"禄": "化禄", "权": "化权", "科": "化科", "忌": "化忌"}}

_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "mcp_apps"


@lru_cache(maxsize=4)
def card_html(script: str = SIMPLIFIED) -> str:
    """查看器页面：模板 + 星体符号名表 + 单字名表 + 释义与英文名 + 符号字形路径表（不内联字体：缺省 CSP 拦 data URI 字体）。零外连。

    `script`：服务器的输出文字。繁体输出时正文与盘面都是繁体，点盘查正文用的名表也要转成同一种字，否则查不到。"""
    # 界面文字（按钮、提示、发给 AI 的那句话）也跟输出文字走；模板里的代码与数据只有 ASCII，转写不动它们。
    template = convert((_DATA_DIR / "chart-card.html").read_text(encoding="utf-8"), script)
    glyphs = json.loads((_DATA_DIR / "ywastro_glyphs.json").read_text(encoding="utf-8"))["glyphs"]
    glyphs = {letter: [convert(name, script) for name in names] for letter, names in glyphs.items()}
    short = {kind: {convert(key, script): convert(name, script) for key, name in names.items()} for kind, names in SHORT_NAMES.items()}
    notes = json.loads((_DATA_DIR / "notes.json").read_text(encoding="utf-8"))
    notes_js = json.dumps({key: notes[key] for key in ("aspects", "notes", "names")}, ensure_ascii=False, separators=(",", ":"))
    paths = json.loads((_DATA_DIR / "ywastro_paths.json").read_text(encoding="utf-8"))
    paths = {key: paths[key] for key in ("units_per_em", "ascent", "descent", "glyphs")}
    return (template.replace("/*@CARD_GLYPHS@*/{}", json.dumps(glyphs, ensure_ascii=False))
            .replace("/*@CARD_SHORT@*/{}", json.dumps(short, ensure_ascii=False))
            .replace("/*@CARD_NOTES@*/{ aspects: {}, notes: {}, names: {} }", convert(notes_js, script).replace("</", "<\\/"))
            .replace("/*@CARD_GLYPH_PATHS@*/null", json.dumps(paths, ensure_ascii=False, separators=(",", ":"))))
