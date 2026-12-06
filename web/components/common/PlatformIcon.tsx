import { cn } from "@/lib/utils";
import type { Platform } from "@/lib/types";

/**
 * 平台品牌小图标（参照 Globozon 的平台集成行）：
 * - Amazon：黑色小写 a + 橙色微笑箭头
 * - TikTok Shop：黑底圆形 + 白色音符（路径取自项目内官方 TikTok SVG）
 * 纯装饰：旁边始终有平台名文字，aria-hidden。
 */
export function PlatformIcon({
  platform,
  className,
}: {
  platform: Platform;
  className?: string;
}) {
  if (platform === "amazon") {
    return (
      <span
        aria-hidden
        className={cn(
          "inline-flex size-4 shrink-0 items-center justify-center rounded-[5px] bg-white ring-1 ring-border",
          className,
        )}
      >
        <svg viewBox="0 0 24 24" className="size-3.5" fill="none">
          <text
            x="12"
            y="14.5"
            textAnchor="middle"
            fontSize="14"
            fontWeight="700"
            fontFamily="Arial, Helvetica, sans-serif"
            fill="#0f1729"
          >
            a
          </text>
          <path
            d="M4.8 16.4C8.8 19.2 15.2 19.2 19.2 16.6"
            stroke="#FF9900"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
          <path d="M17.9 15.2l2.7 0.5-1.1 2.5z" fill="#FF9900" />
        </svg>
      </span>
    );
  }
  return (
    <span
      aria-hidden
      className={cn("inline-flex size-4 shrink-0 items-center justify-center rounded-full bg-black", className)}
    >
      <svg viewBox="0 0 256 290" className="size-2.5" fill="none">
        <path
          d="M175.80259,92.8487613 C194.485518,106.192575 217.363889,114.044389 242.074913,114.044389 L242.074913,76.6308799 C228.281375,73.6942679 216.070311,66.4897401 206.889179,56.4687254 C191.173639,46.6671128 179.851103,30.4968842 176.531282,11.5707278 L141.8876,11.5707278 L141.8876,201.414056 C141.809172,223.545865 123.839052,241.466346 101.678453,241.466346 C88.6195635,241.466346 77.0180599,235.24466 69.6705734,225.606854 C56.5501325,218.98806 47.5526631,205.400025 47.5526631,189.708311 C47.5526631,167.51495 65.5525657,149.521004 87.760818,149.521004 C92.0158278,149.521004 96.1169583,150.183182 99.9639399,151.403295 L99.9639399,113.580765 C52.272289,114.565593 13.9166419,153.513923 13.9166419,201.415048 C13.9166419,225.326893 23.4680767,247.004014 38.9701714,262.842657 C52.9553144,272.228299 69.7906985,277.70243 87.9037768,277.70243 C136.449209,277.70243 175.803582,238.367912 175.803582,189.846306 L175.803582,92.8487613 L175.80259,92.8487613 Z"
          fill="#fff"
        />
      </svg>
    </span>
  );
}