import { CircleAlert, CircleCheck, Info, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { ApiError } from "@/services/http";
import { Button } from "./Button";

type Tone = "info" | "success" | "caution" | "error";

const TONES: Record<Tone, { box: string; icon: typeof Info; mark: string }> = {
  info: { box: "border-line bg-wash", icon: Info, mark: "text-accent" },
  success: { box: "border-accent bg-accent-soft", icon: CircleCheck, mark: "text-accent" },
  caution: { box: "border-caution bg-caution-wash", icon: TriangleAlert, mark: "text-caution" },
  error: { box: "border-danger bg-surface", icon: CircleAlert, mark: "text-danger" },
};

interface NoticeProps {
  tone?: Tone;
  title?: string;
  children?: ReactNode;
  className?: string;
}

export function Notice({ tone = "info", title, children, className = "" }: NoticeProps) {
  const { box, icon: Icon, mark } = TONES[tone];
  return (
    <div
      role={tone === "error" ? "alert" : tone === "info" ? undefined : "status"}
      className={`flex gap-3 rounded-control border px-4 py-3 ${box} ${className}`}
    >
      <Icon aria-hidden className={`mt-0.5 size-5 shrink-0 ${mark}`} />
      <div className="min-w-0 space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {children}
      </div>
    </div>
  );
}

export function ErrorNotice({ error, retry }: { error: ApiError | null; retry?: () => void }) {
  if (!error) return null;
  return (
    <Notice tone="error">
      <p>{error.message}</p>
      {retry && (
        <Button variant="secondary" onClick={retry}>
          Try again
        </Button>
      )}
    </Notice>
  );
}
