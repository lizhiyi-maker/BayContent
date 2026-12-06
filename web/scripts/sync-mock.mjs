// 把 ../contracts/examples/*.json 复制到 lib/mock/data/examples/。
// Next 默认不能 import 项目根目录之外的文件，所以在 predev / prebuild 阶段复制。
//
// H6 之前 C 的 examples 还没到：目录不存在时只打印提示，不报错，
// 继续使用 lib/mock/data/seed.ts 里手写的最小示例。
import { cpSync, existsSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "..", "contracts", "examples");
const dest = join(root, "lib", "mock", "data", "examples");

if (!existsSync(src)) {
  console.log("[sync-mock] 未找到 ../contracts/examples，使用 lib/mock/data/seed.ts 的手写示例");
  process.exit(0);
}
mkdirSync(dest, { recursive: true });
const files = readdirSync(src).filter((f) => f.endsWith(".json"));
for (const f of files) cpSync(join(src, f), join(dest, f));
console.log(`[sync-mock] 已复制 ${files.length} 个示例到 lib/mock/data/examples/`);
console.log("[sync-mock] 注意：seed.ts 尚未切换到这些文件，切换时以 C 的示例为准");
