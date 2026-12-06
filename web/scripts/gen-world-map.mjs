// 从 dotted-globe 效果里的真实海岸线数据生成主视觉用的点阵世界地图路径。
// 运行：node scripts/gen-world-map.mjs
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const src = fs.readFileSync(
  path.join(root, "public/cover/assets/effects/dotted-globe/effect.js"),
  "utf8",
);
const m = src.match(/const LAND = (\[[\s\S]*?\n\]);/);
if (!m) throw new Error("未找到 LAND 海岸线数据");
const LAND = new Function(`return ${m[1]}`)();

// 等距圆柱投影：x = lon + 180, y = 90 - lat → viewBox 0 0 360 180
let d = "";
for (const poly of LAND) {
  for (let i = 0; i < poly.length; i += 2) {
    const x = (poly[i] + 180).toFixed(1);
    const y = (90 - poly[i + 1]).toFixed(1);
    d += `${i === 0 ? "M" : "L"}${x} ${y}`;
  }
  d += "Z";
}

const out = `/**
 * 点阵世界地图的大陆轮廓（等距圆柱投影，viewBox 0 0 360 180）。
 * 由 scripts/gen-world-map.mjs 从 public/cover/assets/effects/dotted-globe/effect.js
 * 的海岸线数据自动生成；配合 <pattern> 圆点填充即为「地图虚影」。
 */
export const WORLD_MAP_PATH =
  "${d}";
`;
fs.writeFileSync(path.join(root, "components/workbench/world-map.ts"), out);
console.log(`OK: ${LAND.length} 个多边形，路径长度 ${d.length}`);