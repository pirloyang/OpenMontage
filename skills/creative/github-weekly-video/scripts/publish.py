# -*- coding: utf-8 -*-
"""通用发布文案生成：短标题 / 描述 / 话题标签，便于平台搜索。

适用两种项目结构：
  1) 周榜项目：data/repos.json（3 个项目）
  2) 单项目展示片：bespoke/props.json（cover + scenes）

用法：
  python publish.py <项目目录> [--repo owner/name] [--topic "一句话介绍"]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

ENDPOINT = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"

PROMPT = """你在为一个中文竖屏短视频写发布信息，目标是让视频更容易被平台搜索到。

主题：{topic}
关键信息：
{info}

要求：
1. "title"：短标题，12-20 字，必须包含主题里的项目名或核心关键词，直白、可搜索，不要夸张营销词，不要 emoji。
2. "description"：80-150 字，2-3 句自然语句，带出项目名、它能做什么、适合谁，便于搜索关键词命中；不要话题标签，不要 emoji。
3. "hashtags"：6-8 个，每个以 # 开头，包含项目名/领域词，不要空泛。
4. 只输出 JSON，不要代码块，不要解释。

示例输出：
{{"title":"GitHub 周榜：Orca 一周涨 1.4 万星","description":"本周 GitHub 周榜前三：Orca 用自己订阅的 AI 模型批量跑任务；Claude-BugHunter 内置 85 个漏洞挖掘技能；AutoClip 把长视频自动剪成带字幕的短视频。三个都是开源项目，可直接搜索仓库名。","hashtags":["#GitHub周榜","#开源项目","#AI","#AI编程","#视频剪辑","#程序员"]}}
"""


def load_env(proj: Path) -> dict:
    env = {}
    root = proj.parent.parent
    for f in (root / ".env", root / ".env.local"):
        if f.exists():
            for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def qwen(key: str, prompt: str) -> dict | None:
    try:
        r = requests.post(ENDPOINT, headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json={
            "model": "qwen-plus",
            "input": {"messages": [{"role": "user", "content": prompt}]},
            "parameters": {"result_format": "message", "temperature": 0.6},
        }, timeout=60)
        r.raise_for_status()
        content = r.json()["output"]["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.strip("`").split("\n", 1)[-1]
        return json.loads(content)
    except Exception as e:
        print("qwen fail:", str(e)[:160])
        return None


def collect(proj: Path, repo: str, topic: str) -> tuple[str, str, dict]:
    repos_file = proj / "data" / "repos.json"
    props_file = proj / "bespoke" / "props.json"
    if repos_file.exists():
        repos = json.loads(repos_file.read_text(encoding="utf-8"))
        info = "\n".join(
            f"{i}. {r['full_name']} — {(r.get('description') or '')[:110]}"
            f"（本周 +{r['weekly_stars']:,} star，总 {r['total_stars']:,}）"
            for i, r in enumerate(repos, 1))
        name = repos[0]["name"]
        return name, info, {"repos": repos}
    if props_file.exists():
        p = json.loads(props_file.read_text(encoding="utf-8"))
        cover = p.get("cover", {})
        lines = ["".join(cover.get("title", [])), cover.get("sub", "")]
        lines += [f"{s.get('title') or s.get('label') or s.get('name') or s.get('kind') or ''}：{s.get('desc') or s.get('meta') or s.get('voiceover') or ''}" for s in p.get("scenes", [])]
        info = "\n".join(x for x in lines if x)
        return topic or repo, info, {"props": p}
    raise SystemExit("找不到 data/repos.json 或 bespoke/props.json")


def fallback(topic: str, info: str, meta: dict) -> dict:
    title = f"{topic}｜开源项目实测"[:24]
    desc = info.replace("\n", "；")[:140]
    tags = ["#开源", "#GitHub", "#AI"]
    if "props" in meta:
        tags += ["#ESP32", "#机器人", "#DIY"]
    return {"title": title, "description": desc, "hashtags": tags}


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    proj = Path(sys.argv[1]).resolve()
    repo = ""
    topic = ""
    argv = sys.argv[2:]
    for i, a in enumerate(argv):
        if a == "--repo":
            repo = argv[i + 1]
        if a == "--topic":
            topic = argv[i + 1]

    name, info, meta = collect(proj, repo, topic)
    key = load_env(proj).get("DASHSCOPE_API_KEY", "")
    pub = qwen(key, PROMPT.format(topic=topic or name, info=info)) if key else None
    if not (pub and all(k in pub for k in ("title", "description", "hashtags"))):
        pub = fallback(topic or name, info, meta)

    out = proj / "data" / "publish.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pub, ensure_ascii=False, indent=1), encoding="utf-8")
    print("title:", pub["title"])
    print("desc :", pub["description"])
    print("tags :", " ".join(pub["hashtags"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
