import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 脚手架默认开启 cacheComponents / partialPrefetching。
  // 本应用的数据全部在客户端经 TanStack Query 获取，没有服务端数据读取，
  // 开启它们只会增加 Suspense 约束，所以关闭。Part 6 体检时再评估。
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
