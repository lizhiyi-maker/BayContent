import { ConfirmView } from "@/components/facts/ConfirmView";

export default async function ConfirmPage({ params }: PageProps<"/products/[id]/confirm">) {
  const { id } = await params;
  return <ConfirmView productId={id} />;
}
