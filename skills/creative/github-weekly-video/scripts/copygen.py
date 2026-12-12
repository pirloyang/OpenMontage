# -*- coding: utf-8 -*-
"""为每个项目生成短视频文案（口播句 + 大字标题 + 字幕）。

优先用 DashScope qwen-plus；失败则用模板兜底。
产出 <proj>/data/copy.json
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path


def load_env(root: Path) -> dict:
    env = {}
    for line in (root / ".env").read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


PROMPT = """你是短视频编导。根据下面这个 GitHub 项目，写一条中文竖屏短视频的卡片文案。

项目：{full_name}
一句话描述：{desc}
语言：{lang}    本周新增 star：{weekly}    总 star：{total}

观众是国内开发者，不看代码。周榜视频最容易犯的错是把榜单当内容：星标数、增速、技术栈撑不起前 3 秒。
要把"这周 GitHub 涨了什么"翻转成"你这周可以少受什么罪"。

要求：
1. 第一句必须是任务钩子：一个具体的人、具体场景下的困境，用"你"开口，不出现项目名、不出现 GitHub、不用感叹号。
2. 第二句才出现项目名，并且必须口播本周新增 star（把 {weekly} 写成中文口语，例如"涨了七千五百星"），再用一句话说清它怎么解决。
3. 第三句给"之前/之后"的可感对比，不念参数。
4. 第四句说边界与代价（什么场景不划算、有什么副作用），用来说服懂行的人。
5. 语气口语、克制、有信息量，不要营销腔。
6. 输出严格 JSON，字段：
   - "label"：4-6 个字的痛点视角标签，如 "显存救星"、"审美救兵"
   - "name_cn"：一句话中文名，不超过 12 字
   - "headline"：卡片大字，12-18 字，写痛点或反差，不要"以前……现在……"套话
   - "subtitle"：绿色字幕条，10-16 字，写方案或代价，必须与 voiceover 语义呼应
   - "voiceover"：口播稿，4 句 90-110 字，按上面 1-4 的顺序，必须含具体 star 涨幅
7. 只输出 JSON，不要代码块，不要解释。

示例输出（本周涨了 7587 星）：
{{"label":"显存救星","name_cn":"爆显存也不换卡","headline":"模型能跑了，显存又爆了","subtitle":"拆到内存和硬盘，不换卡也能跑","voiceover":"跑起来只是开始，显存一爆还是白干。这周涨了七千五百星的 Magnitude 就干这个：显存不够，它把模型拆到内存和硬盘。同一台机器，原来跑不动的模型现在能跑，只是慢一点。拆到硬盘越多越慢，实时对话别硬上。"}}
"""


def call_qwen(key: str, prompt: str) -> dict | None:
    body = json.dumps({
        "model": "qwen-plus",
        "input": {"messages": [{"role": "user", "content": prompt}]},
        "parameters": {"result_format": "message", "temperature": 0.7},
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
        data=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
        txt = d["output"]["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception as e:  # noqa: BLE001
        print("  qwen fail:", str(e)[:80])
        return None


def fallback(r: dict, idx: int) -> dict:
    name = r["name"]
    weekly = r["weekly_stars"]
    desc = (r.get("description") or "").strip().replace("\n", " ")
    return {
        "label": "开源工具",
        "name_cn": name,
        "headline": f"{name} 这周在解决什么",
        "subtitle": f"一周涨了 {weekly:,} 星",
        "voiceover": (f"你手头是不是也有一个一直没解决的问题？这周涨了 {weekly} 星的 {name}，"
                      f"做的就是这件事：{desc[:40]}。先收藏，用之前对一下自己的场景。"),
    }


PUBLISH_PROMPT = """你在为一个中文竖屏短视频写发布信息，目标是让视频更容易被平台搜索到。

本周 GitHub Trending 周榜（{week}），入选项目：
{repos}

要求：
1. "title"：短标题，12-20 字，必须包含「GitHub 周榜」和排名第一的项目名，直白、可搜索，不要夸张营销词，不要 emoji。
2. "description"：80-150 字，2-3 句自然语句，依次提到三个项目名和它们解决的问题，便于搜索关键词命中；结尾必须用系列口号「一周 GitHub 掘金，持续挖掘有价值的开源项目！」收束，不要话题标签，不要 emoji。
3. "hashtags"：6-8 个，每个以 # 开头；必须包含 #GitHub周榜、#开源项目，以及三个项目的名称标签（用仓库名的短名，如 #Orca），其余从项目领域里选，便于搜索命中。
4. "pinned_comment"：置顶评论，写三个仓库名 + 一个引导评论的提问。
5. 只输出 JSON，不要代码块，不要解释。

示例输出：
{{"title":"GitHub 周榜：Orca 一周涨 1.4 万星","description":"本周 GitHub 周榜前三：Orca 用自己订阅的 AI 模型批量跑任务；Claude-BugHunter 内置 85 个漏洞挖掘技能；AutoClip 把长视频自动剪成带字幕的短视频。一周 GitHub 掘金，持续挖掘有价值的开源项目！","hashtags":["#GitHub周榜","#Orca","#Claude-BugHunter","#AutoClip","#开源项目","#AI编程"],"pinned_comment":"三个仓库：Orca、Claude-BugHunter、AutoClip。你更想先试哪个？"}}
"""


def publish_fallback(repos: list[dict], week: str) -> dict:
    top = repos[0]
    lines = []
    for r in repos:
        desc = (r.get("description") or "").strip().replace("\n", " ")[:38]
        lines.append(f"{r['name']} 本周新增 {r['weekly_stars']:,} star，{desc}")
    return {
        "title": f"GitHub 周榜：{top['name']} 一周涨 {top['weekly_stars']:,} 星",
        "description": "本周 GitHub 开源热榜前三：" + "；".join(lines) + "。",
        "hashtags": ["#GitHub周榜", "#开源项目", "#AI", "#程序员", f"#{top['name']}"],
    }


def build_publish(key: str, repos: list[dict], week: str) -> dict:
    rows = "\n".join(
        f"{i}. {r['full_name']} — {(r.get('description') or '')[:120]}"
        f"（本周 +{r['weekly_stars']:,} star，总 {r['total_stars']:,}）"
        for i, r in enumerate(repos, 1))
    if key:
        for _ in range(2):
            d = call_qwen(key, PUBLISH_PROMPT.format(week=week, repos=rows))
            if d and all(k in d for k in ("title", "description", "hashtags")):
                return d
    return publish_fallback(repos, week)


def week_label(proj: Path) -> str:
    props = proj / "bespoke" / "props.json"
    if props.exists():
        p = json.loads(props.read_text(encoding="utf-8"))
        return f"{p.get('week', '')} / {p.get('weekLabel', '')}"
    from datetime import date, timedelta
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return f"{monday:%m.%d}–{sunday:%m.%d} / {monday:%Y.%m.%d} – {sunday:%m.%d}"


def main(proj: Path) -> int:
    repos = json.loads((proj / "data" / "repos.json").read_text(encoding="utf-8"))
    root = proj.parent.parent
    env = load_env(root)
    key = env.get("DASHSCOPE_API_KEY", "")
    publish_only = "--publish-only" in sys.argv

    if not publish_only:
        out = []
        for i, r in enumerate(repos, 1):
            prompt = PROMPT.format(full_name=r["full_name"], desc=r.get("description", "")[:200],
                                   lang=r.get("language", ""), weekly=r["weekly_stars"],
                                   total=r["total_stars"])
            c = None
            if key:
                for _ in range(2):
                    c = call_qwen(key, prompt)
                    if c and all(k in c for k in ("label", "headline", "subtitle", "voiceover")):
                        break
            if not c:
                c = fallback(r, i)
            c["repo"] = r["full_name"]
            out.append(c)
            print(f"{i}. {r['full_name']} -> {c['label']} | {c['headline']}")
        (proj / "data" / "copy.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    pub = build_publish(key, repos, week_label(proj))
    (proj / "data" / "publish.json").write_text(json.dumps(pub, ensure_ascii=False, indent=1), encoding="utf-8")
    print("title:", pub["title"])
    print("hashtags:", " ".join(pub["hashtags"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
