import {
  AbsoluteFill,
  CalculateMetadataFunction,
  Easing,
  Img,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { resolveAsset } from "./lib/resolveAsset";

export type ScienceCard = {
  file: string;
  start: number;
  end: number;
};

export type ScienceCaption = {
  text: string;
  start: number;
  end: number;
  kind: "voice" | "quote";
};

export type ScienceExplainerProps = {
  durationSeconds: number;
  titleLines: [string, string] | string[];
  cards: ScienceCard[];
  captions: ScienceCaption[];
};

const FONT =
  "'Microsoft YaHei', 'PingFang SC', 'Noto Sans SC', 'Space Grotesk', system-ui, sans-serif";

const clamp = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

/**
 * 科普口播短视频专用 composition（9:16 蓝底卡片蒙太奇）。
 * 背景 #1748A7 → #0B2D6C；顶部两行常驻标题；卡片区 y16%–50%（0.2s 淡入 + 轻微上移）；
 * 旁白字幕 y54%–58% 单行居中白字；金句字幕同位置金黄色 #FFC83D。
 */
export const ScienceExplainer: React.FC<ScienceExplainerProps> = ({
  titleLines,
  cards,
  captions,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;

  const activeCard = cards.find((c) => t >= c.start && t < c.end);
  const activeCaption = captions.find((c) => t >= c.start && t <= c.end);

  const cardOpacity = activeCard
    ? interpolate(t, [activeCard.start, activeCard.start + 0.2], [0, 1], clamp)
    : 0;
  const cardRise = activeCard
    ? interpolate(t, [activeCard.start, activeCard.start + 0.24], [16, 0], {
        ...clamp,
        easing: Easing.out(Easing.cubic),
      })
    : 16;

  let capOpacity = 0;
  if (activeCaption) {
    const fade = 0.12;
    capOpacity = Math.min(
      1,
      interpolate(t, [activeCaption.start, activeCaption.start + fade], [0, 1], clamp) *
        interpolate(t, [activeCaption.end - fade, activeCaption.end], [1, 0], clamp)
    );
  }
  const isQuote = activeCaption?.kind === "quote";
  const capLen = activeCaption ? Array.from(activeCaption.text).length : 0;
  const capSize = isQuote ? 48 : capLen > 16 ? 48 : capLen > 14 ? 51 : 54;

  const progress = Math.min(1, Math.max(0, frame / Math.max(1, durationInFrames - 1)));

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B2D6C", fontFamily: FONT }}>
      {/* 背景渐变 + 顶部微光 + 底部压暗 */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, #1748A7 0%, #123E90 42%, #0B2D6C 100%)",
        }}
      />
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 80% 42% at 50% -6%, rgba(120,180,255,0.30) 0%, rgba(120,180,255,0) 70%)",
        }}
      />
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0) 78%, rgba(4,14,38,0.35) 100%)",
        }}
      />

      {/* 顶部两行常驻标题 */}
      <div
        style={{
          position: "absolute",
          top: 76,
          left: 0,
          width: "100%",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          padding: "0 40px",
          boxSizing: "border-box",
        }}
      >
        <div
          style={{
            fontSize: 78,
            fontWeight: 900,
            color: "#FFFFFF",
            letterSpacing: "0.02em",
            lineHeight: 1.15,
            textAlign: "center",
            whiteSpace: "nowrap",
            textShadow: "0 4px 18px rgba(4,16,44,0.55), 0 1px 3px rgba(4,16,44,0.6)",
          }}
        >
          {titleLines[0]}
        </div>
        <div
          style={{
            marginTop: 12,
            fontSize: 46,
            fontWeight: 700,
            color: "rgba(222,236,255,0.95)",
            letterSpacing: "0.04em",
            lineHeight: 1.15,
            textAlign: "center",
            whiteSpace: "nowrap",
            textShadow: "0 3px 14px rgba(4,16,44,0.5)",
          }}
        >
          {titleLines[1]}
        </div>
      </div>

      {/* 卡片区：y 16%–50%，900×640 */}
      <div
        style={{
          position: "absolute",
          top: 312,
          left: 90,
          width: 900,
          height: 640,
          borderRadius: 24,
          overflow: "hidden",
          boxShadow: "0 26px 60px rgba(3,12,34,0.42), 0 2px 0 rgba(140,190,255,0.18) inset",
          opacity: cardOpacity,
          transform: `translateY(${cardRise}px)`,
          backgroundColor: "rgba(9,24,58,0.6)",
        }}
      >
        {activeCard ? (
          <Img
            src={resolveAsset(activeCard.file)}
            style={{ width: "100%", height: "100%", display: "block" }}
          />
        ) : null}
      </div>

      {/* 旁白 / 金句字幕：y 54%–58% 单行居中 */}
      <div
        style={{
          position: "absolute",
          top: 1046,
          left: 0,
          width: "100%",
          display: "flex",
          justifyContent: "center",
          padding: "0 40px",
          boxSizing: "border-box",
        }}
      >
        {activeCaption ? (
          <div
            style={{
              maxWidth: 1000,
              fontSize: capSize,
              fontWeight: isQuote ? 800 : 700,
              color: isQuote ? "#FFC83D" : "#FFFFFF",
              letterSpacing: isQuote ? "0.01em" : "0.03em",
              lineHeight: 1.25,
              textAlign: "center",
              whiteSpace: "nowrap",
              opacity: capOpacity,
              textShadow: isQuote
                ? "0 4px 18px rgba(6,16,40,0.75), 0 0 26px rgba(255,200,61,0.28)"
                : "0 3px 16px rgba(6,16,40,0.6), 0 1px 4px rgba(6,16,40,0.75)",
            }}
          >
            {activeCaption.text}
          </div>
        ) : null}
      </div>

      {/* 底部细进度条 */}
      <div
        style={{
          position: "absolute",
          left: 0,
          bottom: 0,
          height: 5,
          width: `${progress * 100}%`,
          backgroundColor: "#FFC83D",
          opacity: 0.9,
        }}
      />
    </AbsoluteFill>
  );
};

export const calculateScienceMetadata: CalculateMetadataFunction<
  ScienceExplainerProps
> = ({ props }) => {
  const seconds = Math.max(1, props.durationSeconds || 10);
  return { durationInFrames: Math.round(seconds * 30), fps: 30, width: 1080, height: 1920 };
};
