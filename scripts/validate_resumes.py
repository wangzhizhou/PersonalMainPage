#!/usr/bin/env python3
"""校验 Orz/data/resumes/ 下的简历数据。

依赖：
    python3 -m pip install pyyaml jsonschema

用法：
    python3 scripts/validate_resumes.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - 依赖缺失时的友好提示
    sys.exit("缺少 PyYAML，请先运行：python3 -m pip install pyyaml jsonschema")

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    sys.exit("缺少 jsonschema，请先运行：python3 -m pip install pyyaml jsonschema")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "Orz" / "data" / "resumes"
SCHEMA_PATH = ROOT / "schemas" / "resume.schema.json"
CONFIG_PATH = ROOT / "Orz" / "config.toml"


def load_default_profile() -> str | None:
    try:
        text = CONFIG_PATH.read_text(encoding="utf-8")
    except OSError:
        return None

    try:
        import tomllib
    except ImportError:  # Python < 3.11：退化为只读取一个字段
        section = re.search(
            r"(?ms)^\s*\[params\.resume\]\s*$(.*?)(?=^\s*\[|\Z)", text
        )
        if not section:
            return None
        value = re.search(
            r'(?m)^\s*defaultProfile\s*=\s*"([^"]+)"', section.group(1)
        )
        return value.group(1) if value else None

    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None

    return (
        config.get("params", {})
        .get("resume", {})
        .get("defaultProfile")
    )


def main() -> int:
    if not SCHEMA_PATH.exists():
        print(f"缺少 schema 文件：{SCHEMA_PATH}", file=sys.stderr)
        return 1

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    files = sorted(
        path
        for path in DATA_DIR.glob("*.yaml")
        if not path.name.startswith((".", "_"))
    )
    if not files:
        print(f"没有找到简历数据：{DATA_DIR}/*.yaml", file=sys.stderr)
        return 1

    errors: list[str] = []
    profiles: set[str] = set()

    for path in files:
        profile_id = path.stem
        profiles.add(profile_id)
        rel = path.relative_to(ROOT)

        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: YAML 解析失败：{exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"{rel}: 顶层必须是对象（mapping）")
            continue

        for error in sorted(
            validator.iter_errors(data),
            key=lambda item: [str(part) for part in item.path],
        ):
            location = "/".join(str(part) for part in error.path) or "<root>"
            errors.append(f"{rel}: {location}: {error.message}")

        if data.get("id") != profile_id:
            errors.append(
                f"{rel}: id 必须与文件名一致（当前 id={data.get('id')!r}，文件名={profile_id!r}）"
            )

        section_ids: set[str] = set()
        for index, section in enumerate(data.get("sections") or [], start=1):
            if not isinstance(section, dict):
                continue
            section_id = section.get("id")
            if not section_id:
                continue
            if section_id in section_ids:
                errors.append(f"{rel}: sections 中存在重复 id：{section_id!r}")
            section_ids.add(section_id)

            section_type = section.get("type")
            expected_field = {
                "entries": "entries",
                "groups": "groups",
                "bullets": "bullets",
                "prose": "paragraphs",
            }.get(section_type)
            if expected_field and not section.get(expected_field):
                errors.append(
                    f"{rel}: 第 {index} 个 section（{section_id}）缺少 {expected_field}"
                )

    default_profile = load_default_profile()
    if default_profile and default_profile not in profiles:
        errors.append(
            f"{CONFIG_PATH.relative_to(ROOT)}: defaultProfile={default_profile!r} "
            f"没有对应的数据文件 Orz/data/resumes/{default_profile}.yaml"
        )

    if errors:
        print("简历数据校验失败：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(f"简历数据校验通过：{len(files)} 个档案（{', '.join(sorted(profiles))}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
