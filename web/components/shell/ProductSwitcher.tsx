"use client";

import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { useProduct } from "@/hooks/useProduct";
import { api, USE_MOCK } from "@/lib/api";
import { qk } from "@/lib/query-keys";

export function ProductSwitcher({ productId }: { productId: string }) {
  const router = useRouter();
  const { data } = useProduct(productId);
  const recent = useQuery({
    queryKey: qk.products,
    queryFn: () => api.listProducts!(),
    enabled: !USE_MOCK,
  });
  const products = recent.data?.products ?? [];
  const current = data?.product;
  const showCurrent = current && !products.some((product) => product.product_id === current.product_id);

  return (
    <label className="relative flex items-center">
      <span className="sr-only">切换商品</span>
      <select
        aria-label="切换商品"
        value={productId}
        onChange={(event) => {
          const id = event.target.value;
          router.push(id ? `/products/${encodeURIComponent(id)}/confirm` : "/products/new");
        }}
        className="h-9 max-w-[220px] appearance-none truncate rounded-xl border border-transparent bg-surface py-0 pr-8 pl-3.5 text-xs font-medium transition-colors hover:border-border hover:bg-brand-soft focus-visible:border-ring focus-visible:outline-none"
      >
        <option value="">{recent.isError ? "商品列表加载失败" : "新建商品"}</option>
        {showCurrent && <option value={current.product_id}>{current.name}</option>}
        {products.map((product) => (
          <option key={product.product_id} value={product.product_id}>{product.name}</option>
        ))}
      </select>
      <ChevronDown className="pointer-events-none absolute right-2.5 size-3.5 text-muted-foreground" aria-hidden />
    </label>
  );
}
