import { useId } from "react";
import type { AssessmentResult } from "@/types/api";
import { formatMoney } from "@/utils/format";

interface CostSliderProps {
  repair: number;
  replacement: number;
  currency: string;
  switchPoint: AssessmentResult["switch_point"];
  onChange: (amount: number) => void;
}

/** A step that gives round numbers and about a hundred stops. */
export function niceStep(range: number): number {
  const rough = range / 100;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((factor) => factor * power).find((candidate) => candidate >= rough) ?? rough;
  return Math.max(step, 0.01);
}

/** The repair cost as a share of the replacement cost, which the user can drag to try other prices. */
export function CostSlider({ repair, replacement, currency, switchPoint, onChange }: CostSliderProps) {
  const id = useId();
  const share = Math.min(100, (repair / replacement) * 100);
  const turn = switchPoint ? Math.min(100, switchPoint.ratio) : null;
  return (
    <div>
      <label htmlFor={id} className="font-semibold">
        Try another repair cost
      </label>
      <p className="mt-1">
        <span className="text-2xl font-bold">{Math.round((repair / replacement) * 1000) / 10}%</span> of the
        replacement cost
      </p>
      <div className="relative mt-2 pb-12">
        <input
          id={id}
          type="range"
          min={0}
          max={replacement}
          step={niceStep(replacement)}
          value={Math.min(repair, replacement)}
          onChange={(event) => onChange(Number(event.target.value))}
          aria-valuetext={`${formatMoney(repair, currency)}, ${Math.round(share)}% of the replacement cost`}
          className="cost-slider block w-full"
          style={{ "--share": `${share}%` } as React.CSSProperties}
        />
        {turn !== null && switchPoint && (
          <div
            aria-hidden
            className="pointer-events-none absolute top-0 h-11 border-l-[1.5px] border-dashed border-muted"
            // The thumb is 24px wide and stops at the edges, so the scale runs from 12px to 12px before the end.
            style={{ left: `calc(12px + (100% - 24px) * ${turn / 100})` }}
          >
            <span
              className={`absolute top-full whitespace-nowrap text-sm text-muted ${turn > 55 ? "right-0 pr-1.5" : "left-0 pl-1.5"}`}
            >
              changes here
            </span>
          </div>
        )}
        <div className="flex justify-between text-sm text-muted">
          <span>{formatMoney(0, currency)}</span>
          <span>{formatMoney(replacement, currency)}</span>
        </div>
      </div>
      {switchPoint && (
        <p>
          With everything else the same, a repair makes sense up to about{" "}
          <strong>{formatMoney(switchPoint.amount, currency)}</strong>. Above that, a replacement may be more economical.
        </p>
      )}
    </div>
  );
}
