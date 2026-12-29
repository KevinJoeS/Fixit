import { Check, X } from "lucide-react";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";
import type { DeviceImage, Finding } from "@/types/api";
import { Photo } from "./Photo";
import { Button } from "./ui/Button";
import { ErrorNotice, Notice } from "./ui/Notice";
import { Loading } from "./ui/Page";

const CERTAINTY: Record<Finding["certainty"], string> = {
  visible: "Clearly visible",
  possible: "Possible, please check",
};

function FindingRow({ finding, index, image, onChange }: FindingRowProps) {
  const review = useAction(async (value: "confirmed" | "rejected") => {
    onChange?.(await api.reviewFinding(image.id, finding.id, value));
  });
  return (
    <li className="space-y-2 py-4 first:pt-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className="text-lg font-bold">
          {finding.location && <span className="mr-2 bg-ink px-1.5 text-base text-white">{index + 1}</span>}
          {finding.label}
        </h3>
        <span className="text-sm font-semibold">{CERTAINTY[finding.certainty]}</span>
      </div>
      <p>{finding.evidence}</p>
      <dl className="grid gap-x-4 gap-y-1 text-[0.95rem] sm:grid-cols-[8.5rem_1fr]">
        <dt className="font-semibold">What it can cause</dt>
        <dd>{finding.consequences}</dd>
        <dt className="font-semibold">What to do</dt>
        <dd>{finding.next_action}</dd>
        <dt className="font-semibold">Uncertainty</dt>
        <dd className="text-muted">
          {finding.uncertainty}{" "}
          {finding.confidence === null
            ? finding.confidence_note
            : `Calibrated confidence: ${Math.round(finding.confidence * 100)}%.`}
        </dd>
      </dl>
      {onChange && (
        <fieldset disabled={review.pending} className="flex flex-wrap items-center gap-2 pt-1">
          <legend className="float-left mr-2 py-2 font-semibold">Do you see this on the device?</legend>
          {(["confirmed", "rejected"] as const).map((value) => {
            const chosen = finding.review === value;
            const Icon = value === "confirmed" ? Check : X;
            return (
              <button
                key={value}
                type="button"
                aria-pressed={chosen}
                onClick={() => review.run(value)}
                className={`inline-flex min-h-11 items-center gap-1.5 rounded-control border px-3 py-1.5 ${
                  chosen ? "border-accent bg-accent-soft font-semibold" : "border-edge bg-surface hover:bg-wash"
                }`}
              >
                <Icon aria-hidden className="size-4" />
                {value === "confirmed" ? "Yes" : "No"}
              </button>
            );
          })}
        </fieldset>
      )}
      <ErrorNotice error={review.error} />
    </li>
  );
}

interface FindingRowProps {
  finding: Finding;
  index: number;
  image: DeviceImage;
  onChange?: (image: DeviceImage) => void;
}

interface PhotoFindingsProps {
  image: DeviceImage;
  analysing?: boolean;
  onChange?: (image: DeviceImage) => void;
  onAnalyse?: () => void;
  onDelete?: () => void;
}

/** One photo beside everything the vision model reported about it. */
export function PhotoFindings({ image, analysing, onChange, onAnalyse, onDelete }: PhotoFindingsProps) {
  const { analysis } = image;
  return (
    <article className="grid gap-6 border-t border-line py-6 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <div className="space-y-2">
        <Photo image={image} findings={analysis?.findings} />
        <div className="flex items-center justify-between gap-3">
          <p className="font-semibold">{image.view_label}</p>
          {onDelete && (
            <Button variant="quiet" onClick={onDelete}>
              Delete photo
            </Button>
          )}
        </div>
      </div>
      <div className="min-w-0 space-y-4" aria-busy={analysing || undefined}>
        {analysing ? (
          <Loading>Looking for visible damage</Loading>
        ) : analysis ? (
          <>
            {analysis.status === "completed" ? (
              <p className="text-lg">{analysis.summary}</p>
            ) : (
              <Notice tone={analysis.status === "failed" ? "error" : "info"}>
                <p>{analysis.summary}</p>
                {analysis.status === "failed" && onAnalyse && (
                  <Button variant="secondary" onClick={onAnalyse}>
                    Try again
                  </Button>
                )}
              </Notice>
            )}
            {analysis.findings.length > 0 && (
              <ul className="divide-y divide-line">
                {analysis.findings.map((finding, index) => (
                  <FindingRow key={finding.id} finding={finding} index={index} image={image} onChange={onChange} />
                ))}
              </ul>
            )}
            {[...analysis.quality_notes, ...analysis.limitations].length > 0 && (
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
                {[...analysis.quality_notes, ...analysis.limitations].map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            )}
            {analysis.model && <p className="text-sm text-muted">Checked with {analysis.model}.</p>}
          </>
        ) : (
          <div className="space-y-3">
            <p className="text-muted">This photo has not been checked for damage yet.</p>
            {onAnalyse && (
              <Button variant="secondary" onClick={onAnalyse}>
                Check this photo
              </Button>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
