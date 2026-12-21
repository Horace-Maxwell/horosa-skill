"""生成 data/mcp_fields.json：每个输入模型的顶层字段 schema（surfaces/mcp_fields.py 启动时读它）。改了输入模型就重跑。"""
from __future__ import annotations

import json
from pathlib import Path

from horosa_skill.schemas.tools import facades
from horosa_skill.surfaces.mcp_fields import PREBUILT, TECHNIQUE_MODELS, model_field_schemas

TARGET = Path(__file__).resolve().parents[1] / "src" / "horosa_skill" / "data" / PREBUILT


def build() -> str:
    """相同的 schema 只存一份，字段按编号引用；一行一个 schema / 模型，改动看得清。"""
    named = [value for value in vars(facades).values() if isinstance(value, type) and issubclass(value, facades.FlexibleModel)]
    models = {model.__name__: model for model in (*TECHNIQUE_MODELS, *named)}
    schemas: dict[str, int] = {}
    rows = {}
    for name in sorted(models):
        fields = model_field_schemas(models[name])
        rows[name] = [[key, schemas.setdefault(json.dumps(value, ensure_ascii=False), len(schemas))] for key, value in fields.items()]
    models_text = ",\n".join(f"{json.dumps(name)}: {json.dumps(row, separators=(',', ':'))}" for name, row in rows.items())
    return '{"schemas": [\n' + ",\n".join(schemas) + '\n], "models": {\n' + models_text + "\n}}\n"


if __name__ == "__main__":
    TARGET.write_text(build(), encoding="utf-8")
    print(f"wrote {TARGET}")
