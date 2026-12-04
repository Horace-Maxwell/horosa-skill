"""天文馆取数（SkyAPI，上游 v3.15.0 AI 工具 sky_at）：门面 horosa_sky_at。

上游工具（utils/aiTools/tools/skyAt.js）= 解析时间地点 → 天文馆同一个后端接口 /planetarium/state（纯天文口径）→
skyStateText 排版。时间地点解析走 skill 自己的那条（`place` 与技法载荷同一管线）；请求体照上游 run() 逐键；排版跑上游
skyStateText 原函数（报告盘图 bundle 的 app-text 通道 sky_state，那份文件拖着 AI 助手壳不能整份 vendor），skill 不手抄。
回包是工具正文，不是技法快照（上游小标题用「■」不用 [段头]）：不进导出段目录、不存档。
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from horosa_skill.civil_calendar import _parse_date_parts, _to_slash_date
from horosa_skill.errors import ToolTransportError, ToolValidationError, bilingual, validation_errors
from horosa_skill.input_normalization import normalize_request_payload

# 上游 skyAt.js SKY_BODIES（只要这几颗的取值域；bundle 的 sky_bodies 入口与之对拍，tests/test_sync315_sky_at.py）
SKY_BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node", "South Node")
SKY_BRIGHTEST_MAX = 60  # 上游 inputSchema brightestStars maximum
# 上游 v3.16.0 sky_at 两种新模式（skyAt.js SKY_CENTERS / SKY_FIND_KINDS——bundle 的 sky_meta 入口与之对拍）。
SKY_CENTERS = ("geo", "helio", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto")
SKY_FIND_KINDS = ("azimuth", "solarEclipse", "lunarEclipse")
# 上游 skyAt.js FIND_BODY（后端方位搜索收的单字）+ BODY_CN（排版用中文名）——两张表上游没导出，这里照抄七颗（test 逐项对上游源）。
SKY_FIND_BODIES = {"Sun": ("日", "太阳"), "Moon": ("月", "月亮"), "Mercury": ("水", "水星"), "Venus": ("金", "金星"),
                   "Mars": ("火", "火星"), "Jupiter": ("木", "木星"), "Saturn": ("土", "土星")}
SKY_STARS_MAX = 12
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")


def _invalid(zh: str, en: str, **details: Any) -> ToolValidationError:
    return ToolValidationError(bilingual(zh, en), code="sky.invalid_payload", details=details)


class SkyAPI:
    def sky_at(self, payload: dict[str, Any]) -> dict[str, Any]:
        from horosa_skill.schemas.tools.facades import SkyAtInput

        placed = self.resolve_place_fields(payload, tool_name="sky_at") if isinstance(payload, dict) else payload
        # 与 MCP 层同一道归一（十进制坐标 → 31n13 + gpsLat/gpsLon、IANA → 当日偏移、时刻补秒、越界日期 / 时刻报错）：CLI / 直调同口径。
        if isinstance(placed, dict):
            placed = normalize_request_payload(placed, model=SkyAtInput)
        try:
            req = SkyAtInput.model_validate(placed)
        except ValidationError as exc:
            raise _invalid("天文馆取数的参数不对。", "Invalid payload for sky_at.", errors=validation_errors(exc)) from exc
        date = f"{req.date or ''}".strip()
        if _parse_date_parts(date) is None:
            raise _invalid(f"date 须为 YYYY-MM-DD：{req.date!r}", f"date must be YYYY-MM-DD: {req.date!r}", field="date")
        assumptions: list[str] = []
        time = f"{req.time or ''}".strip()
        if not time:
            # 上游 run()：时刻只有日期 → 12:00:00
            time = "12:00:00"
            assumptions.append(bilingual("没给时刻，按当日 12:00:00 取数。", "No time given: using 12:00:00 on that date."))
        tm = _TIME_RE.match(time)
        if not tm or int(tm.group(1)) > 23 or int(tm.group(2)) > 59 or int(tm.group(3) or 0) > 59:
            raise _invalid(f"time 须为 HH:mm[:ss]：{req.time!r}", f"time must be HH:mm[:ss]: {req.time!r}", field="time")
        time = f"{int(tm.group(1)):02d}:{tm.group(2)}:{tm.group(3) or '00'}"
        missing = [k for k in ("lat", "lon", "zone") if not f"{getattr(req, k) or ''}".strip()]
        if missing:
            raise ToolValidationError(
                bilingual(f"缺观测地点：{'/'.join(missing)}。给 place（地名）或 lat/lon/zone。",
                          f"Observer location missing: {', '.join(missing)}. Give place, or lat/lon/zone."),
                code="sky.location_missing",
                details={"missing": missing},
            )
        div_time = f"{date} {time}"
        if req.find is not None:
            return self._sky_find(req, date, time, div_time, placed, assumptions)
        center = f"{req.center or 'geo'}".strip().lower()
        if center not in SKY_CENTERS:
            raise _invalid(f"center 认不出：{req.center!r}（可选：{' / '.join(SKY_CENTERS)}）", f"unknown center: {req.center!r}",
                           field="center", allowed=list(SKY_CENTERS))
        if center != "geo":
            return self._sky_center(req, date, time, div_time, center, placed, assumptions)
        stars = None
        if req.stars is not None:
            stars = [f"{x}".strip() for x in req.stars if f"{x}".strip()]
            if not stars or len(stars) > SKY_STARS_MAX or any(len(x) > 30 for x in stars):
                raise _invalid(f"stars 须为 1–{SKY_STARS_MAX} 个星名（每个 ≤30 字）：{req.stars!r}",
                               f"stars must be 1-{SKY_STARS_MAX} names (≤30 chars each)", field="stars")
        bodies = None
        if req.bodies is not None:
            by_fold = {b.casefold().replace(" ", ""): b for b in SKY_BODIES}
            picked, unknown = [], []
            for item in req.bodies:
                hit = by_fold.get(f"{item}".casefold().replace(" ", "").replace("_", ""))
                (picked if hit else unknown).append(hit or item)
            if unknown or not picked:
                raise _invalid(f"bodies 认不出：{unknown or req.bodies}（可选：{' / '.join(SKY_BODIES)}）",
                               f"unknown bodies: {unknown or req.bodies}", field="bodies", allowed=list(SKY_BODIES))
            bodies = list(dict.fromkeys(picked))
        n = req.brightestStars or 0
        if not 0 <= n <= SKY_BRIGHTEST_MAX:
            raise _invalid(f"brightestStars 须为 0–{SKY_BRIGHTEST_MAX}：{req.brightestStars!r}",
                           f"brightestStars must be 0-{SKY_BRIGHTEST_MAX}", field="brightestStars")
        # 上游 skyAt.run() 的请求体逐键（天文馆同一口径：hsys 1 / 回归黄道 / 无岁差制 / 不倒置；要亮星才带星表、恒带升中落）。
        body = {
            "date": _to_slash_date(date), "time": time, "zone": req.zone,
            "lat": req.lat, "lon": req.lon, "gpsLat": req.gpsLat, "gpsLon": req.gpsLon, "pos": req.pos or None,
            "hsys": 1, "zodiacal": 0, "siderealAyanamsa": "", "doubingSu28": 0, "southchart": 0,
            "starLimit": 9000 if n > 0 or stars else 0, "includeRiseSet": True,
        }
        rsp = self._call_remote("/planetarium/state", {k: v for k, v in body.items() if v is not None})
        data = rsp.get("Result") if isinstance(rsp, dict) and isinstance(rsp.get("Result"), dict) else rsp
        if not isinstance(data, dict) or not isinstance(data.get("bodies"), list):
            raise ToolTransportError(
                bilingual("天文馆数据没取到（需本机计算服务在线）。", "The planetarium backend returned no sky state."),
                code="sky.backend_failed",
                details={"backend_error": rsp.get("err") if isinstance(rsp, dict) else None},
            )
        opts = {k: v for k, v in {"bodies": bodies, "fixedStars": req.fixedStars, "brightestStars": n or None,
                                  "visibleOnly": req.visibleOnly, "stars": stars}.items() if v}
        runs = self.js_client.run_app_texts([{"name": "sky_state", "args": {"data": data, "opts": opts}}])
        out = runs[0] if isinstance(runs, list) and runs else None
        content = self._sky_text(out)
        if not content:
            raise ToolTransportError(
                bilingual("天文馆正文排版不可用（报告盘图 bundle / Node 不可用）：跑 horosa-skill doctor。",
                          "The sky-state text builder is unavailable (app-charts bundle / Node): run `horosa-skill doctor`."),
                code="sky.render_unavailable",
                details={"error": out.get("error") if isinstance(out, dict) else "no bundle"},
            )
        result: dict[str, Any] = {
            "content": content,
            "date": date, "time": time, "zone": req.zone, "lat": req.lat, "lon": req.lon,
            "summary": f"天象 {date} {time}",
        }
        if isinstance(placed, dict) and placed.get("placeResolution"):
            result["placeResolution"] = placed["placeResolution"]
        if assumptions:
            result["assumptions"] = assumptions
        return result

    # ── 上游 v3.16.0 sky_at：center（以某天体为中心）与 find（天象搜索）──────────────────────────────────────

    @staticmethod
    def _sky_text(out: Any) -> str:
        return f"{out.get('value') or ''}".strip() if isinstance(out, dict) and out.get("ok") else ""

    def _sky_render(self, name: str, args: dict[str, Any]) -> str:
        runs = self.js_client.run_app_texts([{"name": name, "args": args}])
        out = runs[0] if isinstance(runs, list) and runs else None
        content = self._sky_text(out)
        if not content:
            raise ToolTransportError(
                bilingual("天文馆正文排版不可用（报告盘图 bundle / Node 不可用）：跑 horosa-skill doctor。",
                          "The sky-state text builder is unavailable (app-charts bundle / Node): run `horosa-skill doctor`."),
                code="sky.render_unavailable",
                details={"error": out.get("error") if isinstance(out, dict) else "no bundle", "builder": name},
            )
        return content

    @staticmethod
    def _sky_result(content: str, date: str, time: str, req: Any, placed: Any, assumptions: list[str], **extra: Any) -> dict[str, Any]:
        result: dict[str, Any] = {"content": content, "date": date, "time": time, "zone": req.zone, "lat": req.lat, "lon": req.lon, **extra}
        if isinstance(placed, dict) and placed.get("placeResolution"):
            result["placeResolution"] = placed["placeResolution"]
        if assumptions:
            result["assumptions"] = assumptions
        return result

    def _sky_center(self, req: Any, date: str, time: str, div_time: str, center: str, placed: Any, assumptions: list[str]) -> dict[str, Any]:
        """上游 run()：center≠geo → /chart3d/state {date, time, zone, lat, lon, center, orbitSamples: 8} → centerStateText。"""
        rsp = self._call_remote("/chart3d/state", {"date": _to_slash_date(date), "time": time, "zone": req.zone,
                                                   "lat": req.lat, "lon": req.lon, "center": center, "orbitSamples": 8})
        st = rsp.get("Result") if isinstance(rsp, dict) and rsp.get("Result") is not None else rsp
        if not isinstance(st, dict) or st.get("err") or not isinstance(st.get("bodies"), list) or not st["bodies"]:
            raise ToolTransportError(bilingual("行星中心盘数据没取到（需本机计算服务在线）。", "The multi-centre (3D) backend returned no state."),
                                     code="sky.backend_failed", details={"endpoint": "/chart3d/state", "center": center})
        content = self._sky_render("sky_center", {"data": st, "center": center, "divTime": div_time})
        return self._sky_result(content, date, time, req, placed, assumptions, center=center, summary=f"{center} 天象 {div_time}")

    def _sky_find(self, req: Any, date: str, time: str, div_time: str, placed: Any, assumptions: list[str]) -> dict[str, Any]:
        """上游 run()：给了 find 就只回搜索结果——azimuth 走 /qizhengelection/azimuthsearch，日食 / 月食走 /qizhengelection/eclipses；
        参数域照上游 inputSchema（body 七曜、targetAz 0–359.9、days 1–30、count 1–12），认不出的值报错不回落。"""
        f = req.find or {}
        kind = f"{f.get('kind') or ''}"
        if kind not in SKY_FIND_KINDS:
            raise _invalid(f"find.kind 认不出：{f.get('kind')!r}（可选：{' / '.join(SKY_FIND_KINDS)}）", "unknown find.kind",
                           field="find.kind", allowed=list(SKY_FIND_KINDS))

        def _num(key: str, default: float, lo: float, hi: float, *, integer: bool) -> float:
            raw = f.get(key)
            if raw in (None, ""):
                return default
            try:
                val = float(raw)
            except (TypeError, ValueError):
                val = float("nan")
            if not (lo <= val <= hi) or (integer and val != int(val)):
                raise _invalid(f"find.{key} 须为 {lo:g}–{hi:g}{'的整数' if integer else ''}：{raw!r}", f"find.{key} out of range", field=f"find.{key}")
            return int(val) if integer else val

        if kind == "azimuth":
            body = f"{f.get('body') or 'Sun'}"
            if body not in SKY_FIND_BODIES:
                raise _invalid(f"find.body 认不出：{body!r}（可选：{' / '.join(SKY_FIND_BODIES)}）", "unknown find.body",
                               field="find.body", allowed=list(SKY_FIND_BODIES))
            target, days = _num("targetAz", 0, 0, 359.9, integer=False), _num("days", 3, 1, 30, integer=True)
            rsp = self._call_remote("/qizhengelection/azimuthsearch", {
                "date": date, "time": time or "00:00:00", "zone": req.zone, "gpsLat": req.gpsLat, "gpsLon": req.gpsLon,
                "body": SKY_FIND_BODIES[body][0], "targetAz": target, "days": days})
            opts = {"bodyCn": SKY_FIND_BODIES[body][1], "targetAz": target, "days": days, "from": div_time, "zone": req.zone}
        else:
            count = _num("count", 6, 1, 12, integer=True)
            rsp = self._call_remote("/qizhengelection/eclipses", {"date": date, "zone": req.zone,
                                                                  "kind": "lunar" if kind == "lunarEclipse" else "solar", "count": count})
            opts = {"zone": req.zone}
        rows = rsp.get("Result") if isinstance(rsp, dict) and isinstance(rsp.get("Result"), list) else rsp
        if not isinstance(rows, list):
            raise ToolTransportError(bilingual("天象搜索没取到（需本机计算服务在线）。", "The sky search backend returned nothing."),
                                     code="sky.backend_failed", details={"find": kind})
        content = self._sky_render("sky_find", {"kind": kind, "rows": rows, "opts": opts})
        return self._sky_result(content, date, time, req, placed, assumptions, find=kind, count=len(rows), summary=f"天象搜索 {kind}")

