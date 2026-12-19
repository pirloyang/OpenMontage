# 微信视频号新闻视频脚手架

本目录是 `wechat-channels-news-video` 技能的可复用生产骨架，用于复刻 1080×1920 公告板式逐帧视频 + 3:4 海报封面 + 发布文案 lint 的完整流程（来源项目：`news-gpt-live-1-2`，8 格 / 30.0s）。

## 目录

```
scaffold/
  README.md                 本说明
  project.example.json      项目配置模板（路径/格数/时长/来源/封面变体/抽帧规格）
  new_project.py            一键实例化新项目
  render.py                 逐帧截图 + ffmpeg 合成 BGM 输出 out.mp4
  tools/
    make_frames.py         按配置从原始视频抽动态帧序列与静帧
    shoot_cards.py         逐格 QA 截图 + 溢出/越界测量（格数来自配置/DOM）
    shoot_cover.py         截 3:4 主封面
    make_variants.py       同步封面派生变体
    lint_publish.py        发布文案禁词/来源白名单/封面一致性检查
  templates/
    preview.html           参考版式（公告板 8 格 + 动态演示格；已改为读取 window.__WX_CONFIG）
    cover.html             参考封面版式（3:4 海报）
```

## 快速开始

```powershell
# 1) 在目标目录生成项目
python skills\creative\wechat-channels-news-video\scaffold\new_project.py z:\project\wechat-shipinhao\my-video --name my-video

# 2) 放入官方素材到 assets/raw/vid/，编辑 project.json：
#    video.durations_ms / video.video_cards / videos / bgm
#    media.sequences / media.stills
#    cover.variants / lint.source_patterns
#    并按本期选题改写 preview.html、tools/cover.html 的文案与版式（参考 templates/）

# 3) 全流程
python tools\make_frames.py
python tools\shoot_cards.py          # 看 PANEL/TITLES/OVERFLOW 与 assets/qa_*.png
python render.py                     # -> out.mp4
python tools\shoot_cover.py          # -> cover_3x4.png
python tools\make_variants.py        # -> cover_3x4_latest.png / cover_3x4_mobile.jpg ...
python tools\lint_publish.py         # 退出码 0 才算通过
```

所有脚本默认读取 `<当前项目>/project.json`，也可用 `--project DIR --config FILE` 指定；`render.py --out target.mp4` 可改写输出路径。

## project.json 字段

- `video`：`fps`(30)、`entry_ms`(入场动画 300ms)、`durations_ms`（每格时长，格数=数组长度）、`video_cards`（动态演示格索引，不做入场淡入）、`preview`、`output`、`width/height`(1080/1920)、`bgm`（绝对路径或相对项目路径，需存在）、`bgm_start_s`、`fade_out_s`、`crf`、`preset`、`audio_bitrate`
- `videos`：动态格引用的帧序列，如 `{"v0": {"frames": 40, "fps": 10}}`；`preview.html` 用 `data-video="v0"` 引用
- `frame_fps`：序列默认帧率（10）
- `cover`：`html`、`output`、`viewport`(1080×1440)、`scale`(2 → 2160×2880)、`selector`、`variants`（`mode: copy` 直接复制主封面；`mode: resize` 缩放并写 `width/height/quality`）
- `media`：`raw_dir`/`vid_dir`/`assets_dir`；`sequences`（逐条 `src/start/frames/fps/w/h/out`）；`stills`（`src/t/w/h/out/focus`）；`hooks`（可选多段快剪拼接）
- `lint`：`html_files`、`publish`、`error_words_extra`（内置禁词见 `tools/lint_publish.py`）、`warn_words`、`source_label`（默认「素材来源」）、`source_patterns`（正则白名单，拼成 `素材来源：(...)` 校验）、`short_title_max`(16)、`description_max`(500)
- `qa`：`out_dir`（默认 `assets`）、`cards`（可省略，默认 `len(durations_ms)`）

## 与 news-gpt-live-1-2 的对应

`news-gpt-live-1-2/project.json` 即本项目配置的实例化；其中 `media` 对应原 `tools/make_frames.py` 的抽帧参数（不再生成未使用的 `h1` 快剪，除非在 `hooks` 中显式配置），`lint.source_patterns` 对应原 `lint_publish.py` 的 `ALLOWED_SRC`。

版式（`preview.html` / `tools/cover.html`）仍是每期内容的一部分：每期选题需改文案、素材路径和格布局，脚本只负责把路径、格数、时长、动态格、来源白名单、封面变体等从配置读取，避免再改脚本常量。
