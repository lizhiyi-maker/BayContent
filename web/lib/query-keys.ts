export const qk = {
  products: ["products"] as const,
  product: (id: string) => ["product", id] as const,
  job: (jobId: string) => ["job", jobId] as const,
  artifacts: (jobId: string) => ["artifacts", jobId] as const,
  images: (productId: string) => ["images", productId] as const,
};
