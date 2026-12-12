# -*- coding: utf-8 -*-
"""GitHub 周榜采集：Trending weekly → 过滤 → 去重 → 评分 → 取前 3。

产出 projects/github-weekly-<date>/data/repos.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
           "Accept": "text/html,application/xhtml+xml"}

AI_TERMS = [
    "ai", "agent", "llm", "gpt", "claude", "mcp", "rag", "prompt", "diffusion",
    "model", "neural", "transformer", "copilot", "assistant", "chatbot", "embedding",
    "inference", "fine-tune", "finetune", "multimodal", "vlm", "whisper", "vision",
    "openai", "anthropic", "langchain", "vector", "workflow", "automation",
]

STATE = Path(__file__).resolve().parent.parent / "state" / "seen.json"


def get(url: str, tries: int = 3, timeout: int = 40) -> str:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 + i * 2)
    raise RuntimeError(f"fetch failed: {url} ({last})")


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def parse_trending(html: str) -> list[dict]:
    out = []
    for art in re.findall(r'<article class="Box-row">(.*?)</article>', html, re.S):
        m = re.search(r'<h2 class="h3 lh-condensed">.*?href="/([^"/]+/[^"/]+)"', art, re.S)
        if not m:
            continue
        full = m.group(1)
        owner, name = full.split("/", 1)
        desc_m = re.search(r'<p class="col-9[^"]*">(.*?)</p>', art, re.S)
        lang_m = re.search(r'itemprop="programmingLanguage">([^<]+)<', art)
        week_m = re.search(r'([\d,]+)\s*stars this week', art)
        star_m = re.search(r'href="/[^"]+/stargazers".*?>\s*([\d,]+)\s*</a>', art, re.S)
        if not star_m:
            star_m = re.search(r'stargazers".*?([\d,]+)\s*</a>', art, re.S)
        out.append({
            "full_name": full,
            "owner": owner,
            "name": name,
            "url": f"https://github.com/{full}",
            "description": clean(desc_m.group(1)) if desc_m else "",
            "language": lang_m.group(1).strip() if lang_m else "",
            "weekly_stars": int(week_m.group(1).replace(",", "")) if week_m else 0,
            "total_stars": int(star_m.group(1).replace(",", "")) if star_m else 0,
        })
    return out


def api_repo(full: str) -> dict:
    """可选增强：拿 topics / license。网络不可达时静默跳过。"""
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{full}",
            headers={**HEADERS, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
        return {
            "total_stars": d.get("stargazers_count", 0),
            "description": d.get("description") or "",
            "language": d.get("language") or "",
            "topics": d.get("topics", []),
            "license": (d.get("license") or {}).get("spdx_id") or "",
            "pushed_at": d.get("pushed_at"),
            "avatar": (d.get("owner") or {}).get("avatar_url", ""),
            "homepage": d.get("homepage") or "",
        }
    except Exception:
        return {}


def ai_score(repo: dict) -> float:
    blob = " ".join([repo["name"], repo["description"], " ".join(repo.get("topics", []))]).lower()
    hits = sum(1 for t in AI_TERMS if re.search(rf"\b{re.escape(t)}", blob))
    return 1.0 + min(hits, 4) * 0.15


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-stars", type=int, default=5000)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--since", default="weekly", choices=["daily", "weekly", "monthly"])
    ap.add_argument("--out", default="")
    ap.add_argument("--commit", action="store_true", help="把这批项目写入 seen 名单")
    ap.add_argument("--allow-used", action="store_true")
    args = ap.parse_args()

    proj = Path(args.out) if args.out else (
        Path.cwd() / "projects" / f"github-weekly-{date.today():%Y%m%d}")
    (proj / "data").mkdir(parents=True, exist_ok=True)

    html = get(f"https://github.com/trending?since={args.since}")
    repos = parse_trending(html)
    print(f"trending: {len(repos)} repos", file=sys.stderr)

    seen = {}
    if STATE.exists():
        seen = json.loads(STATE.read_text(encoding="utf-8")).get("used", {})

    kept = []
    for r in repos:
        if r["total_stars"] < args.min_stars:
            continue
        if not args.allow_used and r["full_name"] in seen:
            continue
        kept.append(r)
    print(f"after filter: {len(kept)}", file=sys.stderr)

    # 只对前 8 个候选补一次元信息（可选，失败不影响主流程）
    kept.sort(key=lambda x: x["weekly_stars"], reverse=True)
    for r in kept[:8]:
        meta = api_repo(r["full_name"])
        if meta:
            if meta.get("total_stars"):
                r["total_stars"] = meta["total_stars"]
            r["description"] = r.get("description") or meta.get("description", "")
            r["language"] = r.get("language") or meta.get("language", "")
            r["topics"] = meta.get("topics", [])
            r["license"] = meta.get("license", "")
            r["pushed_at"] = meta.get("pushed_at")
            r["homepage"] = meta.get("homepage", "")
        r.setdefault("topics", [])

    for r in kept:
        if not r.get("topics"):
            r["topics"] = []
            r["license"] = r.get("license", "")
            r["pushed_at"] = r.get("pushed_at")
            r["homepage"] = r.get("homepage", "")
        r["avatar"] = r.get("avatar") or f"https://github.com/{r['owner']}.png?size=200"
        r["score"] = round(r["weekly_stars"] * ai_score(r), 1)
        r["ai_related"] = ai_score(r) > 1.0

    kept = [r for r in kept if r["total_stars"] >= args.min_stars]

    kept.sort(key=lambda x: x["score"], reverse=True)
    picked = kept[: args.top]

    (proj / "data" / "repos_all.json").write_text(
        json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    (proj / "data" / "repos.json").write_text(
        json.dumps(picked, ensure_ascii=False, indent=1), encoding="utf-8")

    if args.commit:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        for r in picked:
            seen[r["full_name"]] = {"used_at": date.today().isoformat(),
                                    "weekly_stars": r["weekly_stars"]}
        STATE.write_text(json.dumps({"used": seen}, ensure_ascii=False, indent=1), encoding="utf-8")

    for i, r in enumerate(picked, 1):
        print(f"{i}. {r['full_name']}  +{r['weekly_stars']}/wk  ★{r['total_stars']}  "
              f"ai={'Y' if r['ai_related'] else 'n'}  {r['description'][:70]}")
    print(f"\n-> {proj / 'data' / 'repos.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
