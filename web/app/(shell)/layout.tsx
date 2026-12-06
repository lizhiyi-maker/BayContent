import { ShellHeader } from "@/components/shell/ShellHeader";
import { StepNav } from "@/components/shell/StepNav";

/** 外壳是服务端组件；顶部和导航里需要读数据的部分是各自的客户端组件 */
export default function ShellLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex min-h-screen bg-canvas">
      <StepNav />
      <div className="flex min-w-0 flex-1 flex-col">
        <ShellHeader />
        <main className="mx-auto w-full min-w-0 max-w-[1480px] flex-1 px-4 pt-5 pb-12 md:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
