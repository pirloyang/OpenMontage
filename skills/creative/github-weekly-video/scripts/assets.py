# -*- coding: utf-8 -*-
"""为每个项目抓素材：README 首图、社交预览图、owner 头像、语言色。

产出 <proj>/assets/<name>/ 与 repos.json 的补充字段。
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
H = {"User-Agent": UA}


def fetch(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers=H)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def try_fetch(url: str) -> bytes | None:
    try:
        return fetch(url)
    except Exception:
        return None


def readme_images(owner: str, name: str) -> list[str]:
    urls = []
    for fn in ("README.md", "readme.md", "README.MD", "README.rst"):
        b = try_fetch(f"https://raw.githubusercontent.com/{owner}/{name}/HEAD/{fn}")
        if not b:
            continue
        txt = b.decode("utf-8", "ignore")
        for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)", txt):
            urls.append(m.group(1))
        for m in re.finditer(r"<img[^>]+src=[\"']([^\"']+)", txt):
            urls.append(m.group(1))
        break
    out = []
    for u in urls:
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("./"):
            u = f"https://raw.githubusercontent.com/{owner}/{name}/HEAD/" + u[2:]
        elif not u.startswith("http"):
            u = f"https://raw.githubusercontent.com/{owner}/{name}/HEAD/" + u.lstrip("/")
        u = u.split("?")[0]
        if u.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
            out.append(u)
    # 去重保序
    seen, uniq = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq[:8]


def main(proj: Path) -> int:
    repos_path = proj / "data" / "repos.json"
    repos = json.loads(repos_path.read_text(encoding="utf-8"))
    root = proj / "assets"
    root.mkdir(parents=True, exist_ok=True)

    for r in repos:
        d = root / r["name"].replace("/", "-")
        d.mkdir(parents=True, exist_ok=True)
        owner, name = r["owner"], r["name"]

        # owner 头像
        av = d / "avatar.png"
        if not av.exists():
            b = try_fetch(f"https://github.com/{owner}.png?size=240")
            if b:
                av.write_bytes(b)
        r["avatar_file"] = str(av) if av.exists() else ""

        # 社交预览图（GitHub 自动生成）
        og = d / "og.png"
        if not og.exists():
            b = try_fetch(f"https://opengraph.githubassets.com/1/{owner}/{name}")
            if b:
                og.write_bytes(b)
        r["og_file"] = str(og) if og.exists() else ""

        # README 图片：下载前 3 张
        imgs = []
        for i, u in enumerate(readme_images(owner, name)[:3]):
            ext = ".gif" if u.lower().endswith(".gif") else ".png"
            p = d / f"readme_{i}{ext}"
            if not p.exists():
                b = try_fetch(u)
                if b and len(b) > 5000:
                    p.write_bytes(b)
                else:
                    continue
            imgs.append(str(p))
        r["readme_images"] = imgs
        print(f"{r['full_name']}: avatar={'Y' if r['avatar_file'] else 'n'} "
              f"og={'Y' if r['og_file'] else 'n'} readme_imgs={len(imgs)}")

    repos_path.write_text(json.dumps(repos, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd() / "projects" / "github-weekly"
    raise SystemExit(main(target))
