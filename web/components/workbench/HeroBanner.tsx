"use client";
import Link from "next/link";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { CountUp } from "@/components/common/CountUp";
import { cn } from "@/lib/utils";
import { WORLD_MAP_PATH } from "./world-map";

/** 等距快递包裹（纯 SVG）；className 控制位置与大小，style 错开浮动相位 */
function Parcel({ className, style }: { className?: string; style?: React.CSSProperties }) {
  return (
    <svg
      viewBox="0 0 72 56"
      aria-hidden
      className={cn("float-slow pointer-events-none absolute hidden xl:block", className)}
      style={style}
      fill="none"
    >
      <g stroke="white" strokeOpacity="0.5" strokeLinejoin="round">
        <path d="M1 12h56v42H1z" fill="#FFD79C" />
        <path d="M1 12l14-11h56l-14 11" fill="#FFE9C9" />
        <path d="M57 12l14-11v42L57 54" fill="#F0B267" />
        <path d="M29 12v42M29 12l14-11" stroke="white" strokeOpacity="0.85" />
      </g>
    </svg>
  );
}

/**
 * 工作台顶部主视觉：蓝色渐变卡 + 出海插画。
 * 参照 Globozon 横幅：点阵世界地图虚影（真实海岸线，scripts/gen-world-map.mjs 生成）、
 * 3D 客机素材（public/hero/plane.png）拉出虚线航线、悬浮的快递包裹、US/JP 定位针与紫色光点。
 * 渐变缓慢流动、航线虚线走位、飞机与包裹浮动，保持「活着」的观感。
 */
export function HeroBanner({
  productName,
  productVersion,
  markets,
  blocks,
  reviewHref,
}: {
  productName: string;
  productVersion: number;
  markets: number;
  blocks: number;
  reviewHref: string;
}) {
  return (
    <section
      aria-label="内容包概览"
      className="hero-panel grad-live relative overflow-hidden rounded-2xl px-5 py-5 text-white sm:px-7 sm:py-6"
      style={{
        backgroundImage:
          "linear-gradient(112deg, #2f6bff 0%, #3f5df5 42%, #5b46e0 76%, #6d5bd0 100%)",
      }}
    >
      {/* 细网格：和封面同一套底纹，向右渐隐，不抢文案 */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.55]"
        style={{
          backgroundImage:
            "linear-gradient(to right, rgba(255,255,255,0.07) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.07) 1px, transparent 1px)",
          backgroundSize: "22px 22px",
          maskImage: "radial-gradient(120% 130% at 100% 0%, #000 26%, transparent 76%)",
          WebkitMaskImage: "radial-gradient(120% 130% at 100% 0%, #000 26%, transparent 76%)",
        }}
      />

      {/* 柔光：两颗缓慢浮动的高光球 */}
      <div
        aria-hidden
        className="float-slower pointer-events-none absolute -top-28 -right-10 size-80 rounded-full opacity-60 blur-2xl"
        style={{
          background:
            "radial-gradient(circle at 50% 50%, rgba(255,255,255,0.55), rgba(255,255,255,0) 68%)",
        }}
      />
      <div
        aria-hidden
        className="float-slow pointer-events-none absolute -bottom-24 left-1/3 size-64 rounded-full opacity-40 blur-2xl"
        style={{
          animationDelay: "1.4s",
          background:
            "radial-gradient(circle at 50% 50%, rgba(173,208,255,0.7), rgba(173,208,255,0) 70%)",
        }}
      />

      {/* 点阵世界地图虚影 + 虚线航线 + 定位针（坐标与地图同一投影：x=lon+180, y=90-lat） */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-y-0 right-0 hidden w-[62%] min-w-[430px] md:block"
        style={{
          maskImage: "linear-gradient(90deg, transparent 0%, #000 24%)",
          WebkitMaskImage: "linear-gradient(90deg, transparent 0%, #000 24%)",
        }}
      >
        <svg viewBox="10 12 340 136" preserveAspectRatio="xMidYMid meet" className="h-full w-full" fill="none">
          <defs>
            <pattern id="hb-map-dots" width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.85" fill="white" fillOpacity="0.48" />
            </pattern>
          </defs>

          <g className="hero-globe">
            {/* 大陆虚影：圆点填充真实海岸线 */}
            <path d={WORLD_MAP_PATH} fill="url(#hb-map-dots)" />

            {/* 航线：中国 → 美国（跨洋大弧）、中国 → 日本（短弧），虚线流动 */}
            <path
              className="hero-route"
              d="M285 58C226 18 142 20 82 51"
              stroke="white"
              strokeOpacity="0.55"
              strokeWidth="1"
              strokeLinecap="round"
            />
            <path
              className="hero-route hero-route-slow"
              d="M285 58C298 46 310 46 318 54"
              stroke="white"
              strokeOpacity="0.45"
              strokeWidth="1"
              strokeLinecap="round"
            />
            <path
              className="hero-route hero-route-slow"
              d="M82 51C130 84 216 88 285 58"
              stroke="white"
              strokeOpacity="0.2"
              strokeWidth="1"
              strokeLinecap="round"
            />

            {/* 出发地光点 */}
            <circle cx="285" cy="58" r="2.4" fill="white" fillOpacity="0.9" />

            {/* 紫色光点：呼吸 + 光晕 */}
            <g className="hero-dot">
              <circle cx="250" cy="70" r="6" fill="#A78BFA" fillOpacity="0.3" />
              <circle cx="250" cy="70" r="3" fill="#A78BFA" />
              <circle cx="250" cy="70" r="1.2" fill="white" />
            </g>

            {/* US 定位针 */}
            <g transform="translate(82 51)">
              <path
                d="M0 0c-3-4.4-4.8-7.2-4.8-9.6a4.8 4.8 0 1 1 9.6 0C4.8-7.2 3-4.4 0 0Z"
                fill="white"
                fillOpacity="0.95"
              />
              <circle cx="0" cy="-9.6" r="1.9" fill="#2f6bff" />
              <text x="0" y="9" fill="white" fillOpacity="0.78" fontSize="7.5" fontWeight="600" textAnchor="middle" letterSpacing="0.08em">
                US
              </text>
            </g>
            {/* JP 定位针 */}
            <g transform="translate(318 54)">
              <path
                d="M0 0c-3-4.4-4.8-7.2-4.8-9.6a4.8 4.8 0 1 1 9.6 0C4.8-7.2 3-4.4 0 0Z"
                fill="white"
                fillOpacity="0.95"
              />
              <circle cx="0" cy="-9.6" r="1.9" fill="#6d5bd0" />
              <text x="0" y="9" fill="white" fillOpacity="0.74" fontSize="7.5" fontWeight="600" textAnchor="middle" letterSpacing="0.08em">
                JP
              </text>
            </g>

            <circle cx="180" cy="34" r="1.3" fill="white" fillOpacity="0.5" />
            <circle cx="120" cy="96" r="1.1" fill="white" fillOpacity="0.38" />
          </g>
        </svg>
      </div>

      {/* 客机：3D 渲染素材（public/hero/plane.png，透明底），向右上爬升，尾后拖着虚线航迹 */}
      <div
        aria-hidden
        className="float-slow pointer-events-none absolute -top-4 right-[13%] hidden w-[180px] lg:block"
        style={{ animationDuration: "10s" }}
      >
        <svg viewBox="0 0 130 80" className="absolute inset-0 h-full w-full" fill="none">
          <path
            className="hero-route"
            d="M-10 82C6 76 16 70 26 62"
            stroke="white"
            strokeOpacity="0.5"
            strokeWidth="1.2"
            strokeLinecap="round"
          />
        </svg>
        {/* eslint-disable-next-line @next/next/no-img-element -- 本地静态小素材，无需 next/image 优化 */}
        <img
          src="/hero/plane.png"
          alt=""
          className="relative w-full drop-shadow-[0_16px_20px_rgba(13,32,84,0.35)]"
        />
      </div>

      {/* 快递包裹：三个大小不一、相位错开 */}
      <Parcel className="right-[45%] bottom-1 w-14" />
      <Parcel className="right-[38%] top-5 w-10" style={{ animationDelay: "1.2s" }} />
      <Parcel className="right-[53%] top-9 w-8" style={{ animationDelay: "2.1s" }} />

      <div className="relative flex flex-wrap items-center justify-between gap-4 sm:flex-nowrap sm:gap-5">
        <div className="min-w-0 max-w-xl">
          <p className="flex flex-wrap items-center gap-2 text-[11px] text-white/80">
            <span className="rounded-full bg-white/15 px-2 py-0.5 backdrop-blur-sm">{productName}</span>
            <span className="num">商品版本 v{productVersion}</span>
          </p>
          <h2 className="mt-2 text-[26px] leading-9 font-semibold tracking-tight sm:text-[28px]">
            一份资料，卖向多个市场
          </h2>
          <p className="mt-1.5 text-xs leading-5 text-white/85">
            每个目标市场一份文案与一套图，全部能回溯到事实；改完再看风险，就可以进审核。
          </p>
          <Link
            href={reviewHref}
            className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-full bg-white px-4 text-xs font-semibold text-brand-deep shadow-[0_8px_20px_-12px_rgba(0,0,0,0.5)] transition-transform hover:-translate-y-px"
          >
            去审核导出
            <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <div className="float-slow rounded-2xl bg-white/15 px-4 py-3 backdrop-blur-sm ring-1 ring-white/25">
            <p className="text-[11px] text-white/80">目标市场</p>
            <p className="num mt-0.5 text-[24px] leading-7 font-semibold">
              <CountUp value={markets} />
              <span className="ml-1 text-[11px] font-normal text-white/75">个</span>
            </p>
          </div>
          <div
            className="float-slow rounded-2xl bg-white/15 px-4 py-3 backdrop-blur-sm ring-1 ring-white/25"
            style={{ animationDelay: "1.1s" }}
          >
            <p className="flex items-center gap-1 text-[11px] text-white/80">
              <ShieldCheck className="size-3" aria-hidden />
              阻断问题
              {blocks > 0 && (
                <span className="relative ml-0.5 flex size-1.5">
                  <span className="absolute inline-flex size-full animate-ping rounded-full bg-white/80" />
                  <span className="relative inline-flex size-1.5 rounded-full bg-white" />
                </span>
              )}
            </p>
            <p className="num mt-0.5 text-[24px] leading-7 font-semibold">
              <CountUp value={blocks} />
              <span className="ml-1 text-[11px] font-normal text-white/75">项</span>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}