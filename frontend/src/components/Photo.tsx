import { ImageOff } from "lucide-react";
import { useImageUrl } from "@/hooks/useImageUrl";
import type { DeviceImage, Finding } from "@/types/api";

interface PhotoProps {
  image: Pick<DeviceImage, "id" | "view_label"> & { width?: number; height?: number };
  findings?: Finding[];
  className?: string;
}

/** A stored photo, with an outline around each finding that has a location. */
export function Photo({ image, findings = [], className = "" }: PhotoProps) {
  const { url, failed } = useImageUrl(image.id);
  const ratio = image.width && image.height ? `${image.width} / ${image.height}` : "4 / 3";
  return (
    <div className={`relative overflow-hidden rounded-control bg-wash ${className}`} style={{ aspectRatio: ratio }}>
      {url && <img src={url} alt={image.view_label} className="size-full object-contain" />}
      {failed && (
        <p className="absolute inset-0 grid place-content-center justify-items-center gap-1 text-sm text-muted">
          <ImageOff aria-hidden className="size-5" />
          Photo not available
        </p>
      )}
      {url &&
        findings.map((finding, index) =>
          finding.location ? (
            <span
              key={finding.id}
              className="absolute border-2 border-white shadow-[0_0_0_2px_var(--color-ink)]"
              style={{
                left: `${finding.location.x * 100}%`,
                top: `${finding.location.y * 100}%`,
                width: `${finding.location.width * 100}%`,
                height: `${finding.location.height * 100}%`,
              }}
            >
              <span className="absolute -top-0.5 -left-0.5 bg-ink px-1.5 text-sm font-bold text-white">
                {index + 1}
              </span>
            </span>
          ) : null,
        )}
    </div>
  );
}
