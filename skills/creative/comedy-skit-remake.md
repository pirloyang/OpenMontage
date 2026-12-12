# 幽默短剧复刻 · 动态漫画

> 参考项目：`projects/hotel-cartoon-skit-20261208`（15s 试片，3 帧 + 5 句台词）
> 适用：把一条真人短剧的**台词结构与幽默机制**复刻成 2D 动态漫画，不重拍、不换梗。

## Quick Reference

```
形态：     2D 动态漫画（静帧 + zoompan 运镜 + 配音 + ASS 字幕）
时长：     15s 试片验证 → 通过后扩到 30-60s
分镜：     一句台词一镜，3-5 镜
角色：     STYLE + CHARACTERS 常量逐镜原样复用，只换 action
配音：     DashScope TTS，一角色一音色
字幕：     ASS 烧录，字体随项目携带
响度：     -16 LUFS / TP -1.5 dB
```

## 一、先明确复刻什么

复刻的三个对象，优先级从高到低：

| 对象 | 是否必须一致 | 说明 |
|---|---|---|
| 台词顺序与句式 | **必须一致** | 「我们经理说……」这类固定句式不许改写，改了就破梗 |
| 幽默机制 | **必须一致** | 主语偷换、礼貌甩锅、恶意服从——三处机制点一镜不能少 |
| 画面形态 | 可以换 | 真人 → 2D 漫画、漫威分镜 → 平涂漫画，都算合规复刻 |
| 原片画面素材 | **禁止使用** | 受版权保护，只做结构对位，不搬画面 |

判断标准：把复刻片静音看一遍，如果笑点还在，说明复刻成功；要靠字幕才能懂，说明镜头没接住台词。

## 二、制作流程

### 步骤 1 · 参考片三路拆解

三件事并行做，产物都落在 `data/`：

| 产物 | 做法 | 文件 |
|---|---|---|
| 逐帧对话 | whisper 转写参考片音轨，带时间戳 | `data/reference_transcript.json` |
| 字幕交叉验证 | 抽帧 + OCR 读取原片烧录字幕，与转写比对 | `data/reference_subtitles_ocr.json` |
| 关键帧 | 按台词切点抽帧，存 `assets/reference/subframes/` | `frame_001.jpg` … |

两个来源不一致时，以**字幕 OCR 为准**（TTS 转写会漏掉语气词和重复词，而重复正是喜剧节奏）。

### 步骤 2 · 笑点地图

在时间轴上标出三个机制点，每个点必须有一句台词 + 一个镜头承载：

```
0.3s  老板施压    → 「以后不要再来了」        （恶意服从的起点）
1.4s  服务员复述  → 「经理说，你不能再来」    （礼貌甩锅）
3.0s  老板补刀    → 「我说的是不要再来」      （主语偷换）
5.4s  服务员二次  → 「我们经理说……」          （恶意服从的落点）
9.4s  客人回头    → 无台词，表情反应           （留给观众笑）
```

**规则**：这张表定稿后不许再调顺序。后面所有镜头、配音时间点都以它为准。

### 步骤 3 · 分镜与静帧

静帧数 = 机制点数（本片 3 帧），一帧可以撑 2-3 个镜头（靠运镜拆）。

图像 prompt 三段式，**前两段每个镜头逐字相同**：

```python
STYLE = (
    "2D Chinese comic illustration, flat colors, bold clean outlines, cel-shaded, "
    "expressive caricature, graphic novel style, minimal shading, strong graphic shapes, "
    "warm color palette. Chinese hotel private room, warm chandelier, round dining table "
    "with lazy Susan, white tablecloth, tea set, dark wood wall panels. "
)
CHARACTERS = (
    "A young female hotel waiter (22-25, ponytail, beige vest, white shirt, black trousers, "
    "red name badge, slim, expressive big eyes). A 45-year-old Chinese hotel owner (short "
    "black hair, dark suit, light blue shirt, stern expression, slightly stout, thick "
    "eyebrows). A 45-year-old Chinese male guest (black baseball cap, glasses, dark jacket, "
    "medium build, tired and annoyed expression). "
)
# 每镜只换这一段
ACTION = "Medium-wide shot, eye level. The boss stands beside the waiter, leaning in, ..."
```

角色描述必须写到「发型 + 服装 + 体型 + 表情基调」四件齐全，否则三个镜头会出三个人。

生成后把每帧的成本与路径写进 `data/dynamic_comic_assets.json`，便于核算（MiniMax 图 ≈ $0.0035/张）。

### 步骤 4 · 一角色一音色配音

| 角色 | 音色 | 时长 |
|---|---|---|
| 老板 | 低沉男声 | 0.8s / 1.52s |
| 服务员 | Cherry | 1.28s / 2.88s |
| 客人 | 男声 | 1.36s |

台词短促是这类内容的特点，单句 0.8-3s。每段独立生成、独立测时长，不要整段合成后再切。

### 步骤 5 · 静帧动态化（关键手法）

同一张静帧，用**不同的 zoompan 参数**拆成多个镜头，这是"动态漫画"不显呆板的唯一办法：

```bash
BASE="scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"

# 镜头 A：缓慢推近（全景交代）
zoompan=z='min(1+0.0004*on,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'

# 镜头 B：局部起幅 1.25 倍，向左平移（推情绪）
zoompan=z='min(1.25+0.0003*on,1.30)':x='0':y='ih/2-(ih/zoom/2)'

# 镜头 C：1.15 倍，从右侧平移（换视角感）
zoompan=z='min(1.15+0.0004*on,1.22)':x='iw-iw/zoom':y='ih/2-(ih/zoom/2)'
```

统一参数：`d=<帧数> : s=1080x1920 : fps=30`，编码 `libx264 -crf 18 -pix_fmt yuv420p`。

**放大上限 1.3 倍**。超过这个数静帧会明显发糊，宁可缩短单镜时长。

### 步骤 6 · 拼接与混音

```bash
# 1) 三段拼接
ffmpeg -i seg1.mp4 -i seg2.mp4 -i seg3.mp4 \
  -filter_complex "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]" -map "[v]" ...

# 2) 台词按时间点落轨（每句 adelay 到笑点地图的时间码）
[1:a]adelay=300|300[a1];[2:a]adelay=1400|1400[a2];[3:a]adelay=3000|3000[a3];
[4:a]adelay=5400|5400[a4];[5:a]adelay=9400|9400[a5];
[a1][a2][a3][a4][a5]amix=inputs=5:duration=longest:normalize=0[aout];
[aout]loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur=15[an]
```

- `amix` 必须加 `normalize=0`，否则 5 轨会被均分成 1/5 音量
- 台词之间留 0.3-0.6s 空白，喜剧靠停顿
- `apad=whole_dur=<总时长>` 补齐尾音

### 步骤 7 · 字幕与 QA

ASS 烧录，字体文件拷进 `assets/comic/fonts/`（本片用 `msyh.ttc`），避免换机后字体回退。

QA 抽帧检查四件事：角色是否三镜一致、字幕是否压住脸、台词与画面是否同步、最后一镜是否有收尾表情。

## 三、注意事项

1. **先做 15s 试片**。3 帧 + 5 句台词成本不到 ¥0.1，验证笑点还在再扩时长，别一上来就做 60s。
2. **台词顺序锁死**。想改得更好笑，改画面不改词；改词就是另一个作品了。
3. **角色常量要逐字复制**，不要"顺手优化"措辞，任何改动都会让角色漂移。
4. **zoompan 的 on 是帧号**，`z` 系数要和总帧数匹配：150 帧 × 0.0004 ≈ 1.06 倍，系数写大了会突然放大。
5. **不要用 Remotion 做这类片**，纯静帧 + 运镜用 ffmpeg 更快更稳，也避免逐帧渲染的开销。
6. **字幕与台词必须逐句对**，这类内容靠语言节奏，字幕晚 0.2s 笑点就散了。
7. **多轨混音后一定要听一遍**，`amix` 的 `normalize` 参数写错时音量会整体塌陷，波形看不出来。
