"use client";
import { ImageStatusBadge } from "@/components/common/badges";
import { PlatformIcon } from "@/components/common/PlatformIcon";
import { Button } from "@/components/ui/button";
import { IMAGE_KIND_LABELS } from "@/lib/labels";
import type { ImageCandidateView } from "@/lib/types";

/** 已选定的图片，逐张审批 */
export function ImageApprovalList({
  images,
  onApprove,
  approvingId,
}: {
  images: ImageCandidateView[];
  onApprove: (id: string) => void;
  approvingId: string | null;
}) {
  if (images.length === 0) {
    return (
      <p className="text-muted-foreground">
        还没有选定的图片。到工作台的「图片」页签里选定后，会出现在这里。
      </p>
    );
  }
  return (
    <ul className="divide-y divide-border">
      {images.map((im) => (
        <li key={im.image_id} className="flex items-center gap-3 px-3 py-2">
          {/* eslint-disable-next-line @next/next/no-img-element -- 签名 URL / data URI；Part 6 改为 next/image */}
          <img src={im.url} alt={`${IMAGE_KIND_LABELS[im.kind]} ${im.image_id}`} className="size-12 rounded-lg border border-border object-cover" />
          <div className="min-w-0 flex-1">
            <p className="font-medium">
              {IMAGE_KIND_LABELS[im.kind]} · <PlatformIcon platform={im.platform} className="mr-1 align-text-bottom" />
              {im.platform === "amazon" ? "Amazon" : "TikTok Shop"} {im.market}
            </p>
            <p className="num text-xs text-muted-foreground">
              {im.image_id} · {im.provider}
            </p>
          </div>
          <ImageStatusBadge status={im.status} />
          <Button
            size="sm"
            onClick={() => onApprove(im.image_id)}
            disabled={im.status === "approved" || approvingId === im.image_id}
          >
            {im.status === "approved" ? "已批准" : "审批"}
          </Button>
        </li>
      ))}
    </ul>
  );
}
