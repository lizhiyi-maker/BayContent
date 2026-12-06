"use client";
import { useParams, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, RotateCcw } from "lucide-react";
import { USE_MOCK } from "@/lib/api";
import { DemoModeToggle } from "./DemoModeToggle";
import { FactSearch } from "./FactSearch";
import { ProductSwitcher } from "./ProductSwitcher";

/** 顶栏：白色工具栏。左：事实搜索；右：商品切换、演示开关、商家身份（03 第 5.0 节） */
export function ShellHeader() {
  const params = useParams<{ id?: string }>();
  const id = params.id;
  const qc = useQueryClient();
  const router = useRouter();

  async function resetMock() {
    const { resetMockState } = await import("@/lib/mock");
    resetMockState();
    qc.clear();
    router.push("/products/new");
  }

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-card">
      <div className="mx-auto flex w-full max-w-[1480px] flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 md:px-6 lg:px-8">
        {id ? (
          <FactSearch productId={id} />
        ) : (
          <p className="mr-auto text-sm font-medium text-muted-foreground">新建商品</p>
        )}

        <div className="ml-auto flex items-center gap-1.5">
          <ProductSwitcher productId={id ?? ""} />
          <DemoModeToggle />
          {USE_MOCK && (
            <button
              type="button"
              onClick={resetMock}
              className="inline-flex size-9 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-surface hover:text-foreground"
              title="mock 数据保存在本标签页，点此回到初始状态"
              aria-label="重置 mock 数据"
            >
              <RotateCcw className="size-4" aria-hidden />
            </button>
          )}

          <span className="mx-1 hidden h-6 w-px bg-border sm:block" aria-hidden />

          <div className="flex items-center gap-2.5">
            <span
              aria-hidden
              className="flex size-9 items-center justify-center rounded-full text-[13px] font-semibold text-white ring-2 ring-brand-soft"
              style={{ backgroundImage: "linear-gradient(140deg, var(--p-grad-from), var(--p-grad-to))" }}
            >
              湾
            </span>
            <span className="hidden leading-tight sm:block">
              <span className="block text-xs font-semibold">演示商家</span>
              <span className="block text-[11px] text-muted-foreground">跨境卖家</span>
            </span>
            <ChevronDown className="hidden size-3.5 text-muted-foreground sm:block" aria-hidden />
          </div>
        </div>
      </div>
    </header>
  );
}
