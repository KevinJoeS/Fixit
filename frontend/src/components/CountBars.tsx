import { type ComponentType, lazy, Suspense } from "react";
import { plural } from "@/utils/format";

export interface Count {
  label: string;
  count: number;
}

export interface BarsProps {
  rows: Count[];
  unit: string;
}

const ROW = 40;
export const LABEL_WIDTH = 190;

/** The numbers alone, until the chart code has arrived, or if it never does. */
function Numbers({ rows }: Pick<BarsProps, "rows">) {
  return rows.map((row) => (
    <div key={row.label} className="flex items-center gap-2 text-sm" style={{ height: ROW }}>
      <span className="text-right" style={{ width: LABEL_WIDTH }}>
        {row.label}
      </span>
      <strong>{row.count}</strong>
    </div>
  ));
}

// The chart library is larger than the rest of the app, and nobody should wait for it to see their devices.
const Bars = lazy<ComponentType<BarsProps>>(() => import("./CountBarsChart").catch(() => ({ default: Numbers })));

/** Compares a few counts, as a chart and as a table for screen readers. */
export function CountBars({ title, rows, unit }: BarsProps & { title: string }) {
  return (
    <figure>
      <figcaption className="mb-2 font-semibold">{title}</figcaption>
      <div aria-hidden style={{ height: rows.length * ROW }}>
        <Suspense fallback={<Numbers rows={rows} />}>
          <Bars rows={rows} unit={unit} />
        </Suspense>
      </div>
      {/* The wrapper hides it: a table ignores the tiny size and would make narrow screens scroll sideways. */}
      <div className="sr-only">
        <table>
          <caption>{title}</caption>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <th scope="row">{row.label}</th>
                <td>{plural(row.count, unit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
