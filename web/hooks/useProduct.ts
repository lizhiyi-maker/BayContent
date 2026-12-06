"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/query-keys";

/** id 为空时（例如录入页顶栏还没有商品）不发请求 */
export function useProduct(id: string, enabled = true) {
  return useQuery({
    queryKey: qk.product(id),
    queryFn: () => api.getProduct(id),
    enabled: enabled && id !== "",
  });
}
