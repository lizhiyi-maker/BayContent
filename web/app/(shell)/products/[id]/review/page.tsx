import { ReviewView } from "@/components/review/ReviewView";

export default async function ReviewPage({ params }: PageProps<"/products/[id]/review">) {
  const { id } = await params;
  return <ReviewView productId={id} />;
}
