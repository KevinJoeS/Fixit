import type { ReactNode } from "react";
import { flatOn, flatOnFace, type Point, points, project } from "./geometry";

export type Level = "strong" | "light";

export interface Callout {
  part: string;
  text: string;
}

interface LaptopDiagramProps {
  title: string;
  /** Parts to pick out, by the `part` keys of the laptop fault rules. */
  levels?: Record<string, Level>;
  /** Numbers or names tied to parts. Names go to the sides, numbers sit beside the part. */
  callouts?: Callout[];
  naming?: "names" | "numbers";
  dark?: boolean;
  className?: string;
}

const W = 300;
const D = 200;
const BASE = 0;
const POWER = 78;
const BOARD = 164;
const DECK = 322;
const LID = DECK + 16;
const LID_TOP = LID + 176;

interface BoxProps {
  at: Point;
  size: [number, number, number];
}

function Box({ at: [x, y, z], size: [w, d, h] }: BoxProps) {
  const top = z + h;
  return (
    <>
      <polygon
        fill="var(--front)"
        points={points([x, y + d, z], [x + w, y + d, z], [x + w, y + d, top], [x, y + d, top])}
      />
      <polygon
        fill="var(--side)"
        points={points([x + w, y, z], [x + w, y + d, z], [x + w, y + d, top], [x + w, y, top])}
      />
      <polygon fill="var(--top)" points={points([x, y, top], [x + w, y, top], [x + w, y + d, top], [x, y + d, top])} />
    </>
  );
}

function Flat({ z, children }: { z: number; children: ReactNode }) {
  return <g transform={flatOn(z)}>{children}</g>;
}

const KEY_ROWS = [0, 1, 2, 3, 4];
const KEYS: { x: number; y: number; w: number }[] = KEY_ROWS.flatMap((row) => {
  const y = 26 + row * 17;
  if (row < 4) return Array.from({ length: 14 }, (_, column) => ({ x: 24 + column * 18.1, y, w: 15.4 }));
  // The bottom row has the space bar.
  const left = Array.from({ length: 4 }, (_, column) => ({ x: 24 + column * 18.1, y, w: 15.4 }));
  const right = Array.from({ length: 4 }, (_, column) => ({ x: 205 + column * 18.1, y, w: 15.4 }));
  return [...left, { x: 96.4, y, w: 105.9 }, ...right];
});

/** From the plug to the back of the charger, which hides its end. */
const CABLE = (() => {
  const [x1, y1] = project([320, 117, BOARD + 8]);
  const [x2, y2] = project([380, 82, BOARD - 14]);
  return `M${x1},${y1} C${x1 + 22},${y1 + 30} ${x2 - 34},${y2 + 22} ${x2},${y2}`;
})();

const LID_FACE = flatOnFace([0, -12, LID], [W, -12, LID], [0, -58, LID_TOP], 300, 190);

/** Where callouts attach, and on which side a name goes. */
const ANCHORS: Record<string, { at: Point; side: "left" | "right"; dot: [number, number] }> = {
  display: { at: [286, -40, LID + 108], side: "right", dot: [40, -8] },
  hinges: { at: [40, -6, DECK + 13], side: "left", dot: [-44, -10] },
  keyboard: { at: [276, 62, DECK + 9], side: "right", dot: [58, 6] },
  cooling: { at: [18, 44, BOARD + 10], side: "left", dot: [-46, -14] },
  storage: { at: [104, 73, BOARD + 8], side: "left", dot: [-88, 12] },
  mainboard: { at: [250, 70, BOARD + 4], side: "right", dot: [70, 30] },
  memory: { at: [240, 26, BOARD + 8], side: "right", dot: [66, -30] },
  wireless: { at: [196, 76, BOARD + 9], side: "right", dot: [10, 44] },
  ports: { at: [300, 58, BOARD + 7], side: "right", dot: [44, 2] },
  battery: { at: [262, 146, POWER + 6], side: "right", dot: [60, 10] },
  speakers: { at: [5, 146, POWER + 6], side: "left", dot: [-38, -6] },
  casing: { at: [300, 128, BASE + 8], side: "right", dot: [48, 6] },
  charger: { at: [436, 84, BOARD - 20], side: "right", dot: [-14, 48] },
};

/** Spreads the names out so that none overlap, keeping their order from top to bottom. */
function spread(rows: { y: number }[], gap: number): number[] {
  const order = rows.map((row, index) => ({ index, y: row.y })).sort((a, b) => a.y - b.y);
  const placed: number[] = [];
  let last = Number.NEGATIVE_INFINITY;
  for (const row of order) {
    last = Math.max(row.y, last + gap);
    placed[row.index] = last;
  }
  return placed;
}

function Names({ callouts }: { callouts: Callout[] }) {
  const known = callouts.flatMap((callout) => {
    const anchor = ANCHORS[callout.part];
    return anchor ? [{ ...callout, ...anchor, point: project(anchor.at) }] : [];
  });
  return (["left", "right"] as const).map((side) => {
    const rows = known.filter((callout) => callout.side === side);
    const heights = spread(
      rows.map((row) => ({ y: row.point[1] })),
      24,
    );
    const edge = side === "left" ? -140 : 346;
    return rows.map((row, index) => {
      const y = heights[index] ?? row.point[1];
      const elbow = side === "left" ? edge + 26 : edge - 14;
      return (
        <g key={row.part}>
          <path
            d={`M${row.point[0]},${row.point[1]} L${elbow},${y} H${edge}`}
            fill="none"
            stroke="currentColor"
            strokeOpacity={0.55}
            strokeWidth={1}
          />
          <circle cx={row.point[0]} cy={row.point[1]} r={2.4} fill="currentColor" />
          <text
            x={side === "left" ? edge - 6 : edge + 6}
            y={y + 5}
            textAnchor={side === "left" ? "end" : "start"}
            fontSize={16}
            fill="currentColor"
            stroke="none"
          >
            {row.text}
          </text>
        </g>
      );
    });
  });
}

function Numbers({ callouts }: { callouts: Callout[] }) {
  return callouts.map((callout) => {
    const anchor = ANCHORS[callout.part];
    if (!anchor) return null;
    const [x, y] = project(anchor.at);
    const [dx, dy] = anchor.dot;
    return (
      <g key={callout.part}>
        <line x1={x} y1={y} x2={x + dx} y2={y + dy} stroke="var(--color-ink)" strokeWidth={1.25} />
        <circle cx={x} cy={y} r={2.6} fill="var(--color-ink)" />
        <circle cx={x + dx} cy={y + dy} r={14} fill="var(--color-ink)" stroke="var(--color-paper)" strokeWidth={2} />
        <text
          x={x + dx}
          y={y + dy + 5.5}
          textAnchor="middle"
          fontSize={16}
          fontWeight={700}
          fill="var(--color-surface)"
          stroke="none"
        >
          {callout.text}
        </text>
      </g>
    );
  });
}

export function LaptopDiagram({
  title,
  levels = {},
  callouts = [],
  naming = "numbers",
  dark = false,
  className = "",
}: LaptopDiagramProps) {
  const part = (key: string) => ({ "data-part": key, "data-level": levels[key] });
  const names = naming === "names" && callouts.length > 0;
  const viewBox = names ? "-268 -478 722 660" : "-150 -478 520 660";
  return (
    <svg
      role="img"
      aria-label={title}
      viewBox={viewBox}
      className={`diagram ${dark ? "diagram-dark" : ""} ${className}`}
      stroke="var(--edge)"
      strokeWidth={1.1}
      strokeLinejoin="round"
    >
      {/* Lines that show how the layers fit together */}
      <g strokeDasharray="2 5" strokeOpacity={0.7} fill="none">
        {(
          [
            [0, D],
            [W, D],
            [W, 0],
          ] as const
        ).map(([x, y]) => {
          const [x1, y1] = project([x, y, BASE + 16]);
          const [x2, y2] = project([x, y, DECK]);
          return <line key={`${x}-${y}`} x1={x1} y1={y1} x2={x2} y2={y2} />;
        })}
      </g>

      <g {...part("casing")}>
        <Box at={[0, 0, BASE]} size={[W, D, 16]} />
        <polygon fill="var(--side)" points={points([9, 9, 16], [W - 9, 9, 16], [W - 9, D - 9, 16], [9, D - 9, 16])} />
        <polygon fill="var(--front)" points={points([9, 20, 6], [W - 9, 20, 6], [W - 9, D - 9, 16], [9, D - 9, 16])} />
        <Flat z={6}>
          {[0, 1, 2, 3].map((row) => (
            <line key={row} x1={96} x2={204} y1={40 + row * 9} y2={40 + row * 9} stroke="var(--detail)" />
          ))}
        </Flat>
        <Flat z={16}>
          {(
            [
              [5, 5],
              [W - 5, 5],
              [5, D - 5],
              [W - 5, D - 5],
            ] as const
          ).map(([x, y]) => (
            <circle key={`${x}-${y}`} cx={x} cy={y} r={2.4} fill="var(--detail)" stroke="none" />
          ))}
        </Flat>
      </g>

      <g {...part("speakers")}>
        <Box at={[6, 108, POWER]} size={[24, 76, 9]} />
        <Box at={[270, 108, POWER]} size={[24, 76, 9]} />
        <Flat z={POWER + 9}>
          <circle cx={18} cy={132} r={7.5} fill="none" />
          <circle cx={282} cy={132} r={7.5} fill="none" />
        </Flat>
      </g>
      <g {...part("battery")}>
        <Box at={[40, 100, POWER]} size={[220, 90, 11]} />
        <Flat z={POWER + 11}>
          {[95, 150, 205].map((x) => (
            <line key={x} x1={x} x2={x} y1={100} y2={190} stroke="var(--detail)" />
          ))}
          <rect x={136} y={91} width={28} height={9} fill="var(--front)" />
        </Flat>
      </g>

      <g {...part("mainboard")}>
        <Box at={[88, 8, BOARD]} size={[200, 80, 4]} />
        <Box at={[244, 88, BOARD]} size={[44, 58, 4]} />
        <Flat z={BOARD + 4}>
          <g stroke="var(--detail)" fill="none">
            <path d="M96 20h22M96 27h16M96 34h22M170 80h52M252 96v40M260 96v28M268 96v36" />
          </g>
        </Flat>
        <Box at={[126, 24, BOARD + 4]} size={[36, 32, 4]} />
      </g>
      <g {...part("cooling")}>
        <Flat z={BOARD + 9}>
          <path d="M58 24C90 14 110 36 144 38" fill="none" strokeWidth={9} />
          <path d="M58 24C90 14 110 36 144 38" fill="none" stroke="var(--top)" strokeWidth={6.6} />
        </Flat>
        <Box at={[14, 10, BOARD]} size={[66, 70, 10]} />
        <Flat z={BOARD + 10}>
          <circle cx={47} cy={45} r={27} fill="var(--front)" />
          {Array.from({ length: 9 }, (_, blade) => (
            <path
              key={blade}
              d="M0 -8C5 -13 5 -20 1 -25"
              transform={`translate(47 45) rotate(${blade * 40})`}
              fill="none"
              stroke="var(--detail)"
            />
          ))}
          <circle cx={47} cy={45} r={8} fill="var(--top)" />
        </Flat>
      </g>
      <g {...part("storage")}>
        <Box at={[100, 66, BOARD + 4]} size={[64, 15, 3]} />
        <Flat z={BOARD + 7}>
          <rect x={106} y={69} width={16} height={9} fill="var(--detail)" stroke="none" />
          <rect x={127} y={69} width={16} height={9} fill="var(--detail)" stroke="none" />
        </Flat>
      </g>
      <g {...part("memory")}>
        {[18, 40].map((y) => (
          <g key={y}>
            <Box at={[176, y, BOARD + 4]} size={[70, 16, 4]} />
            <Flat z={BOARD + 8}>
              {[182, 198, 214, 230].map((x) => (
                <rect key={x} x={x} y={y + 4} width={10} height={8} fill="var(--detail)" stroke="none" />
              ))}
            </Flat>
          </g>
        ))}
      </g>
      <g {...part("wireless")}>
        <Box at={[180, 64, BOARD + 4]} size={[32, 15, 4]} />
      </g>
      <g {...part("ports")}>
        <Box at={[276, 16, BOARD + 4]} size={[22, 20, 8]} />
        <Box at={[276, 48, BOARD + 4]} size={[22, 20, 8]} />
        <Box at={[276, 104, BOARD + 4]} size={[22, 26, 8]} />
      </g>

      <g {...part("casing")}>
        <Box at={[0, 0, DECK]} size={[W, D, 9]} />
        <Flat z={DECK + 9}>
          <rect x={104} y={124} width={92} height={62} rx={3} fill="var(--top)" />
        </Flat>
      </g>
      <g {...part("keyboard")}>
        <Flat z={DECK + 9}>
          <rect x={19} y={21} width={262} height={91} rx={3} fill="var(--front)" />
          {KEYS.map((key) => (
            <rect
              key={`${key.x}-${key.y}`}
              x={key.x}
              y={key.y}
              width={key.w}
              height={13}
              rx={2}
              fill="var(--top)"
              strokeWidth={0.8}
            />
          ))}
        </Flat>
      </g>
      <g {...part("hinges")}>
        <Box at={[34, -12, DECK + 5]} size={[46, 12, 9]} />
        <Box at={[220, -12, DECK + 5]} size={[46, 12, 9]} />
      </g>
      <g {...part("display")}>
        <polygon
          fill="var(--side)"
          points={points([W, -12, LID], [W, -20, LID], [W, -66, LID_TOP], [W, -58, LID_TOP])}
        />
        <polygon
          fill="var(--front)"
          points={points([0, -58, LID_TOP], [W, -58, LID_TOP], [W, -66, LID_TOP], [0, -66, LID_TOP])}
        />
        <g transform={LID_FACE}>
          <rect width={300} height={190} fill="var(--top)" />
          <rect x={10} y={14} width={280} height={164} rx={2} fill="var(--front)" />
          <g stroke="var(--detail)" fill="none" strokeWidth={3}>
            <path d="M74 140h150M74 108h120M74 76h136M74 44h92" />
          </g>
          <g fill="var(--detail)" stroke="var(--detail)" strokeWidth={2.4}>
            <circle cx={48} cy={140} r={8} />
            <circle cx={48} cy={108} r={8} fill="none" />
            <circle cx={48} cy={76} r={8} fill="none" />
            <path d="M43 76h10M42.5 49.5l11 -11" />
            <circle cx={48} cy={44} r={8} fill="none" />
          </g>
        </g>
      </g>

      <g {...part("charger")}>
        <Box at={[302, 108, BOARD + 5]} size={[18, 18, 6]} />
        <path d={CABLE} fill="none" strokeWidth={6} />
        <path d={CABLE} fill="none" stroke="var(--top)" strokeWidth={3.8} />
        <Box at={[372, 62, BOARD - 30]} size={[64, 40, 20]} />
      </g>

      {names ? <Names callouts={callouts} /> : <Numbers callouts={callouts} />}
    </svg>
  );
}
