import { Bar, BarChart, LabelList, Rectangle, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { plural } from "@/utils/format";
import { type BarsProps, type Count, LABEL_WIDTH } from "./CountBars";

/** Every value is printed at its bar, so the tooltip only repeats it. */
export default function CountBarsChart({ rows, unit }: BarsProps) {
  const largest = Math.max(1, ...rows.map((row) => row.count));
  return (
    <ResponsiveContainer>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 34, bottom: 0, left: 0 }} barSize={18}>
        <XAxis type="number" domain={[0, largest]} hide />
        <YAxis
          type="category"
          dataKey="label"
          width={LABEL_WIDTH}
          axisLine={{ stroke: "var(--color-line)" }}
          tickLine={false}
          tick={{ fill: "var(--color-ink)", fontSize: 14 }}
        />
        <Tooltip
          cursor={{ fill: "var(--color-wash)" }}
          content={({ active, payload }) => {
            const row = payload?.[0]?.payload as Count | undefined;
            if (!active || !row) return null;
            return (
              <div className="rounded-control border border-line bg-surface px-3 py-2 text-sm shadow-sm">
                <p className="font-bold">{plural(row.count, unit)}</p>
                <p className="text-muted">{row.label}</p>
              </div>
            );
          }}
        />
        <Bar
          dataKey="count"
          fill="var(--color-accent)"
          radius={[0, 4, 4, 0]}
          isAnimationActive={false}
          minPointSize={1} // Without it, Recharts also drops the number of a zero.
          activeBar={<Rectangle fill="var(--color-accent-deep)" radius={[0, 4, 4, 0]} />}
        >
          <LabelList dataKey="count" position="right" fill="var(--color-ink)" fontSize={14} fontWeight={700} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
