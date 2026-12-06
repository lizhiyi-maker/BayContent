import { cn } from "@/lib/utils";

/** 骨架块：底色 + 一道自左向右扫过的流光（减少动态效果时由全局规则压掉） */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("sk rounded-md bg-muted", className)} />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-3" role="status" aria-label="加载中">
      <Skeleton className="h-6 w-48" />
      <Skeleton className="h-24 w-full" />
      <Skeleton className="h-24 w-full" />
    </div>
  );
}
