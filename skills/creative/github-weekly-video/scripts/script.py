# -*- coding: utf-8 -*-
"""导出可直接使用的口播文字稿（含时间轴）。

读取：
  bespoke/props.json   —— 时间线（开场 / 场景 / 片尾）
  data/copy.json       —— 周榜项目的 voiceover（可选，按 repo 匹配）
场景若自带 voiceover 字段则优先使用。

输出：data/script.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def fmt(t: float) -> str:
    m = int(t // 60)
    s = t - m * 60
    return f"{m:02d}:{s:04.1f}"


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    proj = Path(sys.argv[1]).resolve()
    props = json.loads((proj / "bespoke" / "props.json").read_text(encoding="utf-8"))
    copy_file = proj / "data" / "copy.json"
    copy_map = {}
    if copy_file.exists():
        for c in json.loads(copy_file.read_text(encoding="utf-8")):
            if c.get("repo"):
                copy_map[c["repo"]] = c.get("voiceover", "")

    pre_raw = props.get("preRoll", 0)
    pre = pre_raw.get("duration", 0) if isinstance(pre_raw, dict) else float(pre_raw or 0)
    cursor = pre
    rows: list[tuple[float, str, str]] = []
    intro_cfg = props.get("intro") or {}
    if props.get("introVoice"):
        slogan = "，".join(x for x in [intro_cfg.get("title", ""), intro_cfg.get("sub", "")] if x)
        rows.append((0.0, "封面 · 系列口号", slogan))
    else:
        rows.append((0.0, "封面", "（静音，首帧即封面）"))

    intro = props.get("intro")
    if intro and intro.get("duration", 0) > 0:  # duration=0 表示开场页已与封面合并，不再单列
        cursor += intro.get("duration", 0)
        rows.append((cursor - intro.get("duration", 0),
                     f"开场 · {intro.get('title', '')}", intro.get("sub", "")))

    for sc in (props.get("scenes") or props.get("cards") or []):
        text = sc.get("voiceover") or copy_map.get(sc.get("full_name", ""), "")
        name = sc.get("label") or sc.get("name") or sc.get("title", "") or sc.get("kind", "")
        if sc.get("title") and sc.get("title") != name:
            name = f"{name}｜{sc['title']}"
        rows.append((cursor, name, text or "（无口播）"))
        cursor += sc.get("duration", 0)

    outro = props.get("outro")
    if outro:
        text = outro.get("voiceover") or outro.get("text", "")
        if outro.get("sub"):
            text = f"{text} {outro['sub']}" if text else outro["sub"]
        rows.append((cursor, "片尾", text))
        cursor += outro.get("duration", 0)

    total = cursor
    lines = [
        f"# 口播稿 · {props.get('brand', '')} {props.get('week', '')}".strip(),
        "",
        f"总时长 {total:.1f}s · 共 {len(rows)} 段",
        "",
        "| 时间 | 画面 | 口播 |",
        "|---|---|---|",
    ]
    for t, name, text in rows:
        lines.append(f"| {fmt(t)} | {name} | {text.replace('|', '/')} |")
    lines += ["", "## 纯文本（可直接粘贴提词）", ""]
    for t, name, text in rows:
        lines.append(f"**{fmt(t)} · {name}**  ")
        lines.append(text if text else "（无口播）")
        lines.append("")

    out = proj / "data" / "script.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, f"{total:.1f}s / {len(rows)} 段")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
