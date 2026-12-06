import { Suspense } from "react";
import { WorkbenchView } from "@/components/workbench/WorkbenchView";
import { PageSkeleton } from "@/components/common/Skeletons";

export default async function WorkbenchPage({ params }: PageProps<"/products/[id]/workbench">) {
  const { id } = await params;
  // WorkbenchView 用 useSearchParams 读 ?target=&tab=，需要 Suspense 边界
  return (
    <Suspense fallback={<PageSkeleton />}>
      <WorkbenchView productId={id} />
    </Suspense>
  );
}
