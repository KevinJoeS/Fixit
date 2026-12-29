/**
 * A fixed parallel projection for drawing devices as stacked layers.
 * x runs along the width, y towards the person using the device, and z up.
 */
const COS = Math.cos(Math.PI / 6);
const SIN = Math.sin(Math.PI / 6);
const FLOOR = 0.53;
const HEIGHT = 0.848;

export type Point = readonly [number, number, number];

export function project([x, y, z]: Point): [number, number] {
  return [x * COS - y * SIN, (x * SIN + y * COS) * FLOOR - z * HEIGHT];
}

const round = (value: number) => Math.round(value * 10) / 10;

export function points(...corners: Point[]): string {
  return corners.map((corner) => project(corner).map(round).join(",")).join(" ");
}

/** Lets flat details on a horizontal layer be drawn with ordinary x and y values. */
export function flatOn(z: number): string {
  const [ox, oy] = project([0, 0, z]);
  return `matrix(${[COS, SIN * FLOOR, -SIN, COS * FLOOR, ox, oy].map((value) => value.toFixed(4)).join(" ")})`;
}

/** The same for any flat face, given its corner and the ends of its two edges, each `width` and `height` long. */
export function flatOnFace(corner: Point, along: Point, up: Point, width: number, height: number): string {
  const [ox, oy] = project(corner);
  const [ax, ay] = project(along);
  const [ux, uy] = project(up);
  const values = [(ax - ox) / width, (ay - oy) / width, (ux - ox) / height, (uy - oy) / height, ox, oy];
  return `matrix(${values.map((value) => value.toFixed(4)).join(" ")})`;
}
