---
name: github-weekly-video
description: 每周抓 GitHub 官方 Trending 周榜，筛本周 Star 增长前列且总 Star 过 5K 的项目（AI / Agent 优先），跳过做过的项目，取前 3 个；用「任务钩子 → 涨幅+方案 → 前后对比 → 代价边界」四段式写中文口播（每条必须口播本周涨幅），用 DASHSCOPE CosyVoice v2 个人克隆音配音，配科技电子 BGM，渲染 9:16 竖屏（大字项目名 + 截图卡 + 绿色高亮字幕条），同时产出「视频号版」与「通用版」。当用户说"做一期 GitHub 周榜视频""本周开源热榜剪一条""github trending 短视频"时使用。
---

# GitHub 周榜短视频

从 Trending 到成片。全程只读 GitHub 公开页面，不需要 GitHub Token。

**默认出两版**：「视频号版」+「通用版」，各含成片与封面。不要征求用户是否要两版，也不要把单版当默认；用户明确说「只要一版」时才例外。

## 前置

- 仓库：`d:\Work\AI-Workspace\Project\OpenMontage`（依赖 `remotion-composer`、`tools/audio/moss_tts`、`dashscope`）
- `.env` 需要：`DASHSCOPE_API_KEY`（文案 + 克隆音配音）、`FREESOUND_API_KEY`（BGM 自动取曲）
- 克隆音 id：`projects/voice_clone/voice_id.txt`（CosyVoice v2 个人克隆音），或 `.env` 的 `DASHSCOPE_CLONE_VOICE_ID`
- `remotion-composer` 已 `npm i`

## 标准流程

```bash
PROJ="d:/Work/AI-Workspace/Project/OpenMontage/projects/github-weekly-$(date +%Y%m%d)"
cd "d:/Work/AI-Workspace/Project/OpenMontage"
S=~/.agents/skills/github-weekly-video/scripts

python $S/collect.py --out "$PROJ"     # 抓榜 + 去重，出 repos.json
python $S/assets.py  "$PROJ"           # 头像 / OG / README 图
python $S/copygen.py "$PROJ"           # 四段式口播 + 卡片文案 + 发布文案
python $S/voice.py   "$PROJ"           # 克隆音配音（语速 1.22）
python $S/voice.py   "$PROJ" --intro    # 系列口号口播（首帧封面页那句）
python $S/build.py   "$PROJ"           # 两份 props（时间轴按实测配音排）
python $S/cover.py   "$PROJ"           # 四张封面
python $S/render.py  "$PROJ"           # 两版无声成片（不加 --music）
python $S/mix.py     "$PROJ" --auto    # 取曲 + 混音 + 响度归一
python $S/script.py  "$PROJ"           # 口播提词稿
```

顺序不能换的点：

- `copygen.py` 之后必须**人工过一遍 `data/copy.json`**：AI 常把两个项目写成同一个痛点，或把涨幅写成数字。改完再跑 `voice.py`（改了 raw 缓存要加 `--force`）。
- `assets.py` 要在 `collect.py --commit` **之后**再跑一次；`--commit` 会重写 `repos.json`，把 `og_file` / `readme_images` 字段冲掉，导致截图卡空白。
- `cover.py` 必须在 `render.py` 之前（render 会用首帧覆盖 9:16 封面）。
- `mix.py` 必须在 `render.py` 之后（它读 `renders/video*.mp4`，只重跑混音不重编码视频）。
- 渲染要在**沙箱外**执行（Remotion 需要无头 Chromium 写输入法缓存）。

## 内容规则（硬性）

周榜视频最容易犯的错是**把榜单当内容**：星标数、增速、技术栈是"第二句话"的信息，撑不起前 3 秒。规则如下：

1. **开场固定，且只有一页**：首帧封面卡（`preRoll`）既是封面也是开场，主标题「一周 GitHub · 掘金」，绿条「最火开源项目盘点」。这一页**必须把整句口号口播出来**：`voice.py --intro` 生成 `assets/voice/intro.wav`（"一周 GitHub，掘金，最火开源项目盘点"），`build.py` 自动按配音长度把 `preRoll` 留到 3.8-4.5s。`intro.duration` 恒为 `0`，原来的 3.2s 开场大字页已删除，不要再加回来。开场文案在 `build.py`（渲染）和 `cover.py`（封面）各有一份，改必须同时改。
2. **每条口播必须报出本周涨幅**，中文口语，例如"这周涨了 7500 星"，数字写阿拉伯、读成中文，不要念成 `+7,587`。
3. **四段式，缺一不可**：① 任务钩子（"你"的困境，不出现项目名和 GitHub）→ ② 项目名 + 涨幅 + 一句话方案 → ③ 之前/之后的可感对比，不念参数 → ④ 代价边界（什么时候不划算）。
4. **排序不许打乱**：卡片右上角有 `01/02/03` 编号，顶部进度点也按 rank 高亮，封面同序。按痛点强度重排会出现「01 是 +7,587、03 是 +9,831」的自相矛盾。改为用一句话把相邻项目串成递进（能跑起来 → 跑大就爆显存 → 界面很丑）。
5. **字数**：`headline` 12-18 字、`subtitle` 10-16 字、`voiceover` 90-110 字（约 16-18s/条）。三条加起来控制在 60s 上下。
6. **`subtitle` 要与 `voiceover` 语义呼应**，它是绿色字幕条，观众读到的必须和听到的是同一件事。
7. 不要营销腔、不要感叹号堆砌、不要"以前……现在……"套话。
8. **数字一律用阿拉伯数字**：参数量、显存/内存/容量、star 涨幅、份数都写 `350 亿`、`6G`、`9800 星`、`134 份`，不要再写"三百五十亿""六 G"。`headline` / `subtitle` / `voiceover` 三处都要统一（TTS 会把阿拉伯数字读成中文）。
9. **片尾不许干巴**：`outro` 必须凑齐四件——主文案（每周三个）、口号绿条（关注 · 每周一更）、账号行（头像 + 账号名 + 视频号）、hashtags；账号行两版都保留，别只在视频号版出现。

## 配音

- 固定用 **DASHSCOPE CosyVoice v2 个人克隆音**（不是 `build.py` 里的 `Ethan` 通用音色）。
- `voice.py` 默认 `--tempo 1.22`（用户嫌默认语速慢），输出 24kHz 单声道 + 80ms 前导静音。
- 换音色：`voice.py --voice <id>`；重录：`--force`（raw 缓存在 `assets/voice/c*_raw.wav`）。
- `build.py` 只在 wav 不存在时才回落到 DashScope 通用音色，正常流程不会触发。

## 背景音乐

- 标准用 `mix.py --auto`：按 `upbeat technology background electronic` 从 Freesound 取一首（结果缓存到 `assets/bgm_src.mp3`），裁到片长 + 1s，1.2s 淡入、3.5s 淡出。
- 混音参数：人声以 `-15 LUFS` 为目标反向算增益，BGM 再低 **14dB**，`alimiter=0.85` 收峰值。成片约 `-15 LUFS / 峰值 -1.1 dBFS`。
- **不要用 `render.py --music`**：那条路径用的是 `volume=0.2` + 动态 `loudnorm`，会把安静段的 BGM 推得和人声一样响。
- Freesound 结果多为 **CC BY-NC 4.0**（非商用），商单要换曲：`mix.py <项目> --music <新路径>`，不重渲染。

## 双版本输出（默认）

| | 视频号版 | 通用版 |
|---|---|---|
| 成片 | `renders/final.mp4` | `renders/final_generic.mp4` |
| 3:4 封面 | `covers/cover_3x4.jpg` | `covers/cover_3x4_generic.jpg` |
| 9:16 封面 | `covers/cover_9x16.jpg` | `covers/cover_9x16_generic.jpg` |
| 开场账号行 | 头像 + 账号名 + 「视频号」 | 无 |
| 其他版式 | 相同 | 相同 |

- 账号名与头像：`cover.py --account` 改账号名；头像优先 `covers/avatar_src.png`，否则 skill `assets/avatar.png`
- 通用版只去掉账号行，「关注 · 每周一更」CTA 保留
- 两版共用同一时间线与音轨，只有 props 不同
- 开头封面片头（`preRoll`）就是开场页，首帧即封面，并播系列口号配音；时长由 `build.py` 按 `intro.wav` 实测长度定（约 3.8–4.5s，无配音时退回 2.0s），成片比 props 总时长多这一整段

## 发布文案

`copygen.py` 产出 `data/publish.json`，两版共用：

| 字段 | 用途 | 约束 |
|---|---|---|
| `title` | 短标题 | 12-20 字，含「GitHub 周榜」+ 核心关键词，直白可搜索，无 emoji |
| `description` | 视频描述 | 80-150 字，按口播同顺序提三个项目名 + 各自的代价，便于搜索命中，不含标签 |
| `pinned_comment` | 置顶评论 | 三个仓库名 + 一个提问，引导评论 |

描述**结尾固定用系列口号**收束：`一周 GitHub 掘金，持续挖掘有价值的开源项目！` 不要写成"值不值得自己判断"这类没有信息量的总结句。
| `hashtags` | 话题标签 | 6-8 个，必含 `#GitHub周榜` `#开源项目` + 三个项目名标签（`#Strata` 这种短名），其余选领域词 |

只改发布文案：`copygen.py <项目目录> --publish-only`（不影响成片）。

单项目展示片（非周榜）：

```bash
python $S/publish.py <项目目录> --repo 78/xiaozhi-esp32 --topic "小智 AI"
```

## 参数

| 脚本 | 参数 | 说明 |
|---|---|---|
| collect.py | `--min-stars 5000` | 总 Star 门槛 |
| | `--top 3` | 取几个项目 |
| | `--since weekly` | daily / weekly / monthly |
| | `--commit` | 写入 seen 名单（**出片后加**，且之后要补跑 `assets.py`） |
| | `--allow-used` | 忽略去重 |
| copygen.py | 无 | 改 `PROMPT` 可调语气；`--publish-only` 只重生成发布文案 |
| voice.py | `--tempo 1.22` | 语速倍率 |
| | `--intro` | 只合成系列口号（首帧封面页那句） |
| | `--voice <id>` | 换克隆音 |
| | `--force` | 忽略 raw 缓存重录 |
| build.py | 无 | 生成两份 props；`VOICE` 仅作兜底 |
| cover.py | `--account AI爱研究666` | 封面账号名（仅视频号版） |
| | `--avatar <path>` | 指定头像 |
| render.py | `--crf 18` | 画质；不要用 `--music` |
| mix.py | `--auto` | 自动取曲（缓存复用） |
| | `--music <path>` | 指定曲子 |
| script.py | `<项目目录>` | 导出口播稿 `data/script.md` |

## 已知坑

1. **README 图可能是 SVG 伪装的 `.png`**：`assets.py` 只看扩展名，下载下来常是 `<svg ...>` 内容，Remotion 渲染时该卡会空白。检查文件头，用 Edge headless 光栅化：
   `msedge --headless --screenshot=out.png --window-size=W,H --force-device-scale-factor=2 wrap.html`
2. **`build.py` 会按"OG 图优先"重拷 `bespoke/public/shot*.png`**：手工替换过的截图卡，每次重跑 build 后都要拷回去。
3. **`build.py` 里 `rank = i`**：props 顺序即排名，重排 `repos.json` 会连带改动编号和封面顺序。
4. **`collect.py --commit` 会重写 `repos.json`**，丢 `og_file` / `readme_images` / `avatar_file`，之后必须补跑 `assets.py`，否则截图卡全空。
5. **字号随字数缩档**：`headline` 超过 18 字会明显变小，`subtitle` 超过 16 字绿条会挤。
6. **`bespoke/index.tsx` 是从 `remotion/index.tsx` 复制的**：改了模板必须重跑 `build.py` 同步（现在每次都会覆盖），否则项目里跑的还是旧合成，典型报错 `durationInFrames must be positive, but got 0`。
7. **开场文案有两份**：`build.py` 的 `intro`（渲染层 `CoverCard` 读 `p.intro.title/sub`）与 `cover.py` 里硬编码的标题，改开场必须两处一起改。
8. **`intro.duration = 0` 是合法值**：`calculateMetadata` 里必须用 `??` 取值，写成 `||` 会回退到 3.2s，成片尾部多出 3.2s 空白。
9. **`assets/voice/intro.wav` 缺失会静默降级**：`build.py` 只是把 `preRoll` 退回 2.0s、`props.introVoice` 置空，成片能正常出但口号没声音。周五交付前用 `ffmpeg -ss 0.2 -t 3.6 -i final.mp4 -af astats -f null -` 看片头 RMS，应该在 −20dB 左右（只有 BGM 时约 −39dB）。

## 去重

`state/seen.json` 记录做过的 `owner/repo`，`collect.py` 默认跳过。确认成片可用后再跑带 `--commit` 的 collect，然后补跑一次 `assets.py`。

## 输出物

```
projects/github-weekly-YYYYMMDD/
├── data/repos.json          # 入选 3 个项目
├── data/repos_all.json      # 全部候选
├── data/copy.json           # label / name_cn / headline / subtitle / voiceover
├── data/publish.json        # 短标题 / 描述 / 话题标签
├── data/script.md           # 口播稿（时间轴 + 纯文本提词）
├── assets/<repo>/           # og.png、avatar.png、readme_*.png
├── assets/voice/c*.wav      # 克隆音配音
├── assets/voice/intro.wav   # 系列口号口播（首帧封面页）
├── assets/bgm_src.mp3       # 取自 Freesound 的原曲（缓存）
├── assets/bgm.mp3           # 裁到片长、加好淡入淡出
├── bespoke/props.json       # 视频号版时间线（含账号行）
├── bespoke/props_generic.json  # 通用版时间线（无账号行）
├── renders/video*.mp4       # Remotion 原始输出（无声场，仅配音）
├── renders/final*.mp4       # 混入 BGM 的成片
└── covers/                  # 3:4 与 9:16 各两版 + cover_sheet.jpg
```

## 版式规范（对齐参考片）

- **首帧即封面，也是唯一开场页**：开头静态封面页（账号行 + 主标题「一周 GitHub · 掘金」+ 绿条「最火开源项目盘点」+ 三条项目 + 关注块）停留约 4s，同步口播整句口号，之后直接进第一个项目，没有单独的开场大字页；主标题超长时 `CoverCard` 自动降到 96px
- 1080×1920，30fps，米白底 `#F4F3EE`，飘移色块（绿 `#B8F26A` / 琥珀 `#F6C768` / 蓝）
- 顶部黑色胶囊 `GitHub 周榜` + 右上角进度点
- 品类标签胶囊 + owner 小字 → 超大等宽项目名（6/9/12/16/21 字分档 144/130/110/92/74px）
- 白色圆角截图卡（`object-fit: contain`，不裁切）
- 圆框头像（GitHub owner 头像，绿描边），左右交替
- 数据胶囊：`+本周 star ★ / 周`、`总星`
- 底部绿色高亮字幕条（40% 处入场，字号按字数 62/56/48/42 分档）
- 每个项目时长 = 配音 + 1.6s，最短 6.2s

## 需要人确认的三件事

1. **配音**：默认个人克隆音 + `tempo 1.22`。要换音色改 `voice.py --voice`，要调快慢改 `--tempo`。
2. **账号信息**：视频号版开场账号行默认 `AI爱研究666`，头像取 skill `assets/avatar.png`。
3. **片尾**：主文案「每周三个」+ 口号「关注 · 每周一更」+ 账号行（头像 / `AI爱研究666` / 视频号）+ hashtags，账号行两版都有。改文案在 `build.py` 的 `outro`。
