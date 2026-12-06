"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/query-keys";

export function useImages(productId: string) {
  return useQuery({ queryKey: qk.images(productId), queryFn: () => api.getImages(productId) });
}
