import React from "react";
import {
  AbsoluteFill,
  Audio,
  Composition,
  Img,
  Sequence,
  interpolate,
  registerRoot,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// ---------------------------------------------------------------------------
// GitHub 周榜 · 竖屏短视频
// 参考版式：大字项目名 + 白色截图卡 + 圆框头像 + 绿色高亮字幕条
// ---------------------------------------------------------------------------

const INK = "#0D0F0C";
const PAPER = "#F4F3EE";
const GREEN = "#B8F26A";
const AMBER = "#F6C768";

export interface Card {
  rank: number;
  full_name: string;
  owner: string;
  name: string;
  label: string;
  name_cn: string;
  headline: string;
  subtitle: string;
  voiceover: string;
  stars: number;
  weekly: number;
  lang: string;
  desc: string;
  image: string;
  avatar: string;
  voice: string;
  voice_dur: number;
  duration: number;
}

export interface Props {
  brand: string;
  date: string;
  week: string;
  weekLabel: string;
  intro: { title: string; sub: string; duration: number };
  cards: Card[];
  outro: { text: string; sub: string; duration: number; account?: { name: string; avatar: string } };
  hashtags: string;
  total: number;
  fps: number;
  account?: { name: string; avatar?: string };
  preRoll?: { duration: number };
  introVoice?: string;
}

const SANS = '"HarmonyOS Sans SC","Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif';
const MONO = '"JetBrains Mono","Cascadia Code","Consolas","SF Mono",monospace';

const Blobs: React.FC<{ seed: number }> = ({ seed }) => {
  const f = useCurrentFrame();
  const t = f / 30;
  return (
    <AbsoluteFill style={{ backgroundColor: PAPER, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          width: 980,
          height: 980,
          borderRadius: "50%",
          left: -320 + Math.sin(t * 0.35 + seed) * 40,
          top: -260 + Math.cos(t * 0.28 + seed) * 30,
          background: GREEN,
          opacity: 0.55,
          filter: "blur(60px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 760,
          height: 760,
          borderRadius: "50%",
          right: -260 + Math.cos(t * 0.30 + seed) * 35,
          top: 520 + Math.sin(t * 0.24 + seed) * 40,
          background: AMBER,
          opacity: 0.38,
          filter: "blur(70px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 640,
          height: 640,
          borderRadius: "50%",
          left: 120,
          bottom: -300 + Math.sin(t * 0.22 + seed) * 30,
          background: "#8FD3FF",
          opacity: 0.28,
          filter: "blur(80px)",
        }}
      />
    </AbsoluteFill>
  );
};

const TopBar: React.FC<{ brand: string; rank?: number; total?: number; week?: string }> = ({
  brand, rank, total, week,
}) => (
  <div
    style={{
      position: "absolute",
      top: 92,
      left: 64,
      right: 64,
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      fontFamily: SANS,
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 12,
          background: INK,
          color: PAPER,
          padding: "12px 26px",
          borderRadius: 999,
          fontSize: 30,
          fontWeight: 700,
          letterSpacing: 1,
        }}
      >
        <span style={{ width: 14, height: 14, borderRadius: 7, background: GREEN, display: "inline-block" }} />
        {brand}
      </div>
      {week ? (
        <div
          style={{
            fontFamily: MONO,
            fontSize: 26,
            fontWeight: 600,
            color: "rgba(13,15,12,0.55)",
            background: "rgba(13,15,12,0.06)",
            padding: "10px 18px",
            borderRadius: 999,
            letterSpacing: 0.5,
          }}
        >
          {week}
        </div>
      ) : null}
    </div>
    {rank && total ? (
      <div style={{ display: "flex", gap: 10 }}>
        {Array.from({ length: total }).map((_, i) => (
          <span
            key={i}
            style={{
              width: i + 1 === rank ? 46 : 14,
              height: 14,
              borderRadius: 7,
              background: i + 1 === rank ? INK : "rgba(13,15,12,0.22)",
              display: "inline-block",
            }}
          />
        ))}
      </div>
    ) : null}
  </div>
);

const AccountRow: React.FC<{ p: Props; opacity?: number }> = ({ p, opacity = 1 }) => {
  const acc = p.account;
  if (!acc) return null;
  return (
    <div
      style={{
        position: "absolute",
        top: 250,
        left: 64,
        display: "flex",
        alignItems: "center",
        gap: 20,
        opacity,
        fontFamily: SANS,
      }}
    >
      {acc.avatar ? (
        <Img
          src={staticFile(acc.avatar)}
          style={{
            width: 84,
            height: 84,
            borderRadius: 42,
            objectFit: "cover",
            border: `5px solid ${INK}`,
            background: INK,
            boxSizing: "border-box",
          }}
        />
      ) : (
        <div
          style={{
            width: 84,
            height: 84,
            borderRadius: 42,
            background: INK,
            color: GREEN,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: MONO,
            fontSize: 32,
            fontWeight: 700,
          }}
        >
          AI
        </div>
      )}
      <div style={{ fontSize: 43, fontWeight: 800, color: INK, letterSpacing: 0.5 }}>{acc.name}</div>
      <div style={{ fontSize: 26, color: "rgba(13,15,12,0.42)" }}>视频号</div>
    </div>
  );
};

// 前置片头：首帧即封面（视频号发布时识别的是首帧，需完整可读）
const CoverCard: React.FC<{ p: Props }> = ({ p }) => {
  const pad = 71;
  const rowH = 188;
  return (
    <AbsoluteFill>
      <Blobs seed={0} />
      {p.introVoice ? <Audio src={staticFile(p.introVoice)} /> : null}
      <TopBar brand={p.brand} week={p.week} />
      <AccountRow p={p} />
      <div style={{ position: "absolute", left: pad, right: pad, top: 432 }}>
        <div
          style={{
            fontFamily: MONO,
            fontSize: 39,
            fontWeight: 700,
            color: "rgba(13,15,12,0.42)",
            letterSpacing: 2,
          }}
        >
          WEEKLY
        </div>
        <div
          style={{
            fontFamily: SANS,
            fontSize: p.intro.title.length > 9 ? 96 : 142,
            fontWeight: 900,
            color: INK,
            letterSpacing: -2,
            lineHeight: 1.05,
            marginTop: 30,
          }}
        >
          {p.intro.title}
        </div>
        <div
          style={{
            display: "inline-block",
            marginTop: 42,
            background: GREEN,
            color: INK,
            fontFamily: SANS,
            fontSize: 67,
            fontWeight: 800,
            padding: "20px 34px",
            borderRadius: 16,
          }}
        >
          {p.intro.sub}
        </div>
        <div style={{ marginTop: 56, display: "flex", flexDirection: "column", gap: 27 }}>
          {p.cards.map((c) => (
            <div
              key={c.full_name}
              style={{
                height: rowH,
                background: "#FFFFFF",
                borderRadius: 19,
                display: "flex",
                alignItems: "center",
                padding: "0 30px",
              }}
            >
              <div style={{ width: 76, fontFamily: MONO, fontSize: 34, fontWeight: 700, color: "#B0B2AA" }}>
                {String(c.rank).padStart(2, "0")}
              </div>
              <div
                style={{
                  flex: 1,
                  fontFamily: MONO,
                  fontSize: c.name.length <= 12 ? 54 : 41,
                  fontWeight: 700,
                  color: INK,
                }}
              >
                {c.name}
              </div>
              <div style={{ fontFamily: MONO, fontSize: 32, fontWeight: 700, color: "#467814" }}>
                +{c.weekly.toLocaleString("en-US")}
              </div>
            </div>
          ))}
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          left: pad,
          right: pad,
          top: 1525,
          height: 207,
          background: INK,
          borderRadius: 22,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: SANS,
          fontSize: 60,
          fontWeight: 800,
          color: PAPER,
        }}
      >
        关注 · 每周一更
      </div>
      <div
        style={{
          position: "absolute",
          left: pad,
          right: pad,
          bottom: 119,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          fontFamily: SANS,
          fontSize: 32,
          color: "rgba(13,15,12,0.45)",
        }}
      >
        <span>AI · 开源 · Agent</span>
        <span style={{ fontFamily: MONO, fontSize: 30 }}>github.com/trending</span>
      </div>
    </AbsoluteFill>
  );
};

const fitFont = (name: string) => {
  const n = name.length;
  if (n <= 6) return 144;
  if (n <= 9) return 130;
  if (n <= 12) return 110;
  if (n <= 16) return 92;
  if (n <= 21) return 74;
  return 62;
};

const fitSub = (s: string) => {
  const n = s.length;
  if (n <= 10) return 62;
  if (n <= 14) return 56;
  if (n <= 18) return 48;
  return 42;
};

const Intro: React.FC<{ p: Props; dur: number }> = ({ p, dur }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s1 = spring({ frame: f, fps, config: { damping: 200 }, durationInFrames: 26 });
  const s2 = spring({ frame: f - 8, fps, config: { damping: 200 }, durationInFrames: 26 });
  return (
    <AbsoluteFill>
      <Blobs seed={0} />
      <TopBar brand={p.brand} week={p.week} />
      <AccountRow p={p} opacity={s1} />
      <AbsoluteFill style={{ justifyContent: "center", paddingLeft: 72, paddingRight: 72 }}>
        <div
          style={{
            fontFamily: SANS,
            fontSize: 40,
            fontWeight: 600,
            color: "rgba(13,15,12,0.55)",
            letterSpacing: 6,
            opacity: s1,
            transform: `translateY(${(1 - s1) * 30}px)`,
          }}
        >
          WEEKLY
        </div>
        <div
          style={{
            fontFamily: SANS,
            fontSize: 132,
            fontWeight: 900,
            color: INK,
            lineHeight: 1.05,
            letterSpacing: -3,
            marginTop: 18,
            opacity: s1,
            transform: `translateY(${(1 - s1) * 40}px)`,
          }}
        >
          {p.intro.title}
        </div>
        <div
          style={{
            display: "inline-block",
            marginTop: 26,
            alignSelf: "flex-start",
            background: GREEN,
            color: INK,
            fontFamily: SANS,
            fontSize: 52,
            fontWeight: 800,
            padding: "18px 34px",
            borderRadius: 16,
            opacity: s2,
            transform: `translateY(${(1 - s2) * 30}px)`,
          }}
        >
          {p.intro.sub}
        </div>
        <div
          style={{
            marginTop: 34,
            fontFamily: SANS,
            fontSize: 34,
            color: "rgba(13,15,12,0.45)",
            opacity: s2,
          }}
        >
          本期 {p.cards.length} 个 · 全部过 5K star
        </div>
        <div
          style={{
            marginTop: 12,
            fontFamily: MONO,
            fontSize: 28,
            color: "rgba(13,15,12,0.4)",
            letterSpacing: 1,
            opacity: s2,
          }}
        >
          {p.weekLabel}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const ProjectCard: React.FC<{ c: Card; total: number; index: number; week: string }> = ({
  c, total, index, week,
}) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const enter = spring({ frame: f, fps, config: { damping: 200 }, durationInFrames: 22 });
  const imgIn = spring({ frame: f - 6, fps, config: { damping: 200 }, durationInFrames: 24 });
  const subIn = spring({ frame: f - Math.round(durationInFrames * 0.30), fps,
                        config: { damping: 200 }, durationInFrames: 20 });
  const imgScale = interpolate(f, [0, durationInFrames], [1.0, 1.04]);
  const avatarLeft = index % 2 === 0;
  const fs = fitFont(c.name);

  return (
    <AbsoluteFill>
      <Blobs seed={index + 1} />
      <TopBar brand="GitHub 周榜" rank={c.rank} total={total} week={week} />

      {/* 头部：品类标签 + owner */}
      <div style={{ position: "absolute", top: 250, left: 64, display: "flex", alignItems: "center", gap: 16,
                    opacity: enter, transform: `translateY(${(1 - enter) * 26}px)` }}>
        <div style={{ background: AMBER, color: INK, fontFamily: SANS, fontWeight: 800, fontSize: 30,
                      padding: "10px 22px", borderRadius: 10 }}>
          {c.label}
        </div>
        <div style={{ fontFamily: MONO, fontSize: 30, color: "rgba(13,15,12,0.45)" }}>{c.owner}</div>
      </div>

      {/* 超大项目名 */}
      <div style={{ position: "absolute", top: 320, left: 60, right: 60,
                    opacity: enter, transform: `translateY(${(1 - enter) * 34}px)` }}>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: fs, letterSpacing: -2,
                      color: INK, lineHeight: 1.06, wordBreak: "break-word" }}>
          {c.name}
        </div>
      </div>

      {/* 讲解卡：图示 + 大字说明 */}
      <div
        style={{
          position: "absolute",
          top: 496,
          left: 64,
          right: 64,
          height: 542,
          background: "#FFFFFF",
          borderRadius: 26,
          overflow: "hidden",
          boxShadow: "0 22px 54px rgba(13,15,12,0.11)",
          opacity: imgIn,
          transform: `translateY(${(1 - imgIn) * 40}px)`,
          display: "flex",
          flexDirection: "column",
        }}
      >
        {c.image ? (
          <div style={{ height: 236, background: "#F7F7F4", overflow: "hidden",
                        display: "flex", alignItems: "center", justifyContent: "center",
                        padding: "18px 26px 0", boxSizing: "border-box" }}>
            <Img src={staticFile(c.image)} style={{ width: "100%", height: "100%", objectFit: "contain",
                                                    borderRadius: 12 }} />
          </div>
        ) : null}
        <div style={{ flex: 1, padding: "24px 38px 30px", display: "flex", flexDirection: "column",
                      justifyContent: "center", gap: 12 }}>
          <div style={{ fontFamily: SANS, fontSize: 50, fontWeight: 800, color: INK, lineHeight: 1.28,
                        letterSpacing: -0.5 }}>
            {c.headline}
          </div>
          <div style={{ fontFamily: SANS, fontSize: 27, color: "rgba(13,15,12,0.55)", lineHeight: 1.45 }}>
            {c.desc}
          </div>
        </div>
      </div>

      {/* 头像圆框 */}
      {c.avatar ? (
        <div
          style={{
            position: "absolute",
            top: 1058,
            [avatarLeft ? "left" : "right"]: 64,
            width: 232,
            height: 232,
            borderRadius: "50%",
            border: `8px solid ${GREEN}`,
            overflow: "hidden",
            background: "#fff",
            boxShadow: "0 16px 36px rgba(13,15,12,0.16)",
            opacity: imgIn,
            transform: `scale(${interpolate(imgIn, [0, 1], [0.86, 1])})`,
          }}
        >
          <Img src={staticFile(c.avatar)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
      ) : null}

      {/* 数据胶囊 */}
      <div
        style={{
          position: "absolute",
          top: 1082,
          [avatarLeft ? "right" : "left"]: 64,
          display: "flex",
          flexDirection: "column",
          gap: 14,
          alignItems: avatarLeft ? "flex-end" : "flex-start",
          opacity: imgIn,
        }}
      >
        <div style={{ background: INK, color: PAPER, fontFamily: MONO, fontSize: 34, fontWeight: 700,
                      padding: "12px 24px", borderRadius: 12 }}>
          +{c.weekly.toLocaleString()} ★ / 周
        </div>
        <div style={{ background: "rgba(13,15,12,0.08)", color: INK, fontFamily: MONO, fontSize: 28,
                      padding: "10px 22px", borderRadius: 12 }}>
          {c.stars.toLocaleString()} 总星
        </div>
      </div>

      {/* 绿色字幕条 */}
      <div
        style={{
          position: "absolute",
          left: 64,
          right: 64,
          bottom: 372,
          display: "flex",
          justifyContent: "center",
          opacity: subIn,
          transform: `translateY(${(1 - subIn) * 24}px)`,
        }}
      >
        <div
          style={{
            background: GREEN,
            color: INK,
            fontFamily: SANS,
            fontSize: fitSub(c.subtitle),
            fontWeight: 900,
            letterSpacing: 0.5,
            padding: "22px 34px",
            borderRadius: 14,
            lineHeight: 1.3,
            textAlign: "center",
            maxWidth: 900,
          }}
        >
          {c.subtitle}
        </div>
      </div>

      {/* 底部标签 */}
      <div style={{ position: "absolute", left: 64, right: 64, bottom: 250,
                    fontFamily: SANS, fontSize: 30, color: "rgba(13,15,12,0.42)",
                    textAlign: "center" }}>
        {c.full_name} · {c.lang || "开源"}
      </div>

      <Audio src={staticFile(c.voice)} />
    </AbsoluteFill>
  );
};

const Outro: React.FC<{ p: Props }> = ({ p }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f, fps, config: { damping: 200 }, durationInFrames: 24 });
  return (
    <AbsoluteFill>
      <Blobs seed={9} />
      <TopBar brand={p.brand} week={p.week} />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: 80 }}>
        <div style={{ fontFamily: SANS, fontSize: 124, fontWeight: 900, color: INK, letterSpacing: -3,
                      textAlign: "center", opacity: s, transform: `scale(${interpolate(s, [0, 1], [0.94, 1])})` }}>
          {p.outro.text}
        </div>
        <div style={{ marginTop: 26, background: GREEN, color: INK, fontFamily: SANS, fontSize: 50,
                      fontWeight: 800, padding: "18px 36px", borderRadius: 16, opacity: s }}>
          {p.outro.sub}
        </div>
        <div style={{ marginTop: 44, display: "flex", alignItems: "center", gap: 18, opacity: s }}>
          {p.outro.account?.avatar ? (
            <Img
              src={staticFile(p.outro.account.avatar)}
              style={{ width: 76, height: 76, borderRadius: 38, border: `3px solid ${GREEN}`,
                       objectFit: "cover" }}
            />
          ) : null}
          <div style={{ fontFamily: SANS, fontSize: 40, fontWeight: 800, color: INK }}>
            {p.outro.account?.name || ""}
          </div>
          <div style={{ fontFamily: SANS, fontSize: 28, color: "rgba(13,15,12,0.42)" }}>视频号</div>
        </div>
        <div style={{ marginTop: 30, fontFamily: MONO, fontSize: 30, color: "rgba(13,15,12,0.4)" }}>
          {p.hashtags}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Weekly: React.FC<Props> = (p) => {
  const { fps } = useVideoConfig();
  const pre = p.preRoll?.duration ?? 0;
  let cursor = pre + p.intro.duration;
  return (
    <AbsoluteFill style={{ backgroundColor: PAPER }}>
      {pre > 0 ? (
        <Sequence durationInFrames={Math.round(pre * fps)}>
          <CoverCard p={p} />
        </Sequence>
      ) : null}
      {p.intro.duration > 0 ? (
        <Sequence from={Math.round(pre * fps)} durationInFrames={Math.round(p.intro.duration * fps)}>
          <Intro p={p} dur={p.intro.duration} />
        </Sequence>
      ) : null}
      {p.cards.map((c, i) => {
        const from = Math.round(cursor * fps);
        cursor += c.duration;
        return (
          <Sequence key={c.full_name} from={from} durationInFrames={Math.round(c.duration * fps)}>
            <ProjectCard c={c} total={p.cards.length} index={i} week={p.week} />
          </Sequence>
        );
      })}
      <Sequence from={Math.round(cursor * fps)} durationInFrames={Math.round(p.outro.duration * fps)}>
        <Outro p={p} />
      </Sequence>
    </AbsoluteFill>
  );
};

export const WeeklyRoot: React.FC = () => (
  <Composition
    id="GhWeekly"
    component={Weekly}
    durationInFrames={1200}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={{
      brand: "GitHub 周榜", date: "", intro: { title: "这周 GitHub", sub: "涨得最猛的开源项目", duration: 3.2 },
      cards: [], outro: { text: "每周三个", sub: "关注 · 每周一更", duration: 3.0 },
      hashtags: "#GitHub #开源 #AI", total: 0, fps: 30,
      preRoll: { duration: 1.5 },
    } as unknown as Props}
    calculateMetadata={({ props }) => {
      const p = props as Props;
      const c = p.cards || [];
      const total = (p.preRoll?.duration || 0)
        + (p.intro?.duration ?? 3.2)
        + c.reduce((s, x) => s + (x.duration || 8), 0)
        + (p.outro?.duration || 3.0);
      return { durationInFrames: Math.max(1, Math.round(total * 30)), fps: 30, width: 1080, height: 1920 };
    }}
  />
);

registerRoot(WeeklyRoot);
