import { Circle, CircleCheck, Laptop, OctagonAlert } from "lucide-react";
import { Link } from "react-router";
import type { Device, DeviceState } from "@/types/api";
import { plural } from "@/utils/format";
import { DEVICE_STATE } from "@/utils/labels";
import { criticalAlerts } from "./SafetyAlert";
import { ButtonLink } from "./ui/Button";

export function ageText(years: number): string {
  return years < 1 ? "less than a year old" : `about ${plural(years, "year")} old`;
}

/** A replaced or recycled device needs no more checks, unless the user takes that entry back. */
export const isGone = (state: string | null | undefined) => state === "replaced" || state === "recycled";

interface DeviceRowsProps {
  devices: Device[];
  states: Record<string, DeviceState>;
}

/** Each device as a card: what it is, how it stands, and the one thing to do next. */
export function DeviceRows({ devices, states }: DeviceRowsProps) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {devices.map((device) => {
        const blocked = criticalAlerts(device.open_alerts).length > 0;
        const state = states[device.id];
        const inUse = state === "repaired" || state === "kept_in_use";
        return (
          <li
            key={device.id}
            className={`flex flex-col rounded-panel border bg-surface p-5 ${blocked ? "border-danger" : "border-line"}`}
          >
            <div className="flex items-start gap-4">
              <span
                className={`grid size-12 shrink-0 place-items-center rounded-control ${blocked ? "bg-danger-wash text-danger" : "bg-accent-soft text-accent-deep"}`}
              >
                <Laptop aria-hidden className="size-6" />
              </span>
              <div className="min-w-0">
                <Link to={`/app/devices/${device.id}`} className="text-lg leading-snug font-bold hover:underline">
                  {device.name}
                </Link>
                <p className="text-sm text-muted">
                  {device.category_name}, {ageText(device.age_years)}
                </p>
              </div>
            </div>
            {state && (
              <p className={`mt-4 flex items-center gap-2 text-sm ${inUse ? "font-semibold text-accent" : "text-muted"}`}>
                {inUse ? <CircleCheck aria-hidden className="size-4" /> : <Circle aria-hidden className="size-4" />}
                {DEVICE_STATE[state]}
              </p>
            )}
            <div className="mt-auto pt-5">
              {blocked ? (
                <ButtonLink to={`/app/devices/${device.id}`} variant="danger" className="w-full">
                  <OctagonAlert aria-hidden className="size-5" />
                  Open safety alert
                </ButtonLink>
              ) : isGone(state) ? (
                <ButtonLink to={`/app/devices/${device.id}`} variant="secondary" className="w-full">
                  See its history
                  <span className="sr-only"> ({device.name})</span>
                </ButtonLink>
              ) : (
                <ButtonLink to={`/app/devices/${device.id}/diagnose`} className="w-full">
                  Start a check
                  <span className="sr-only"> of {device.name}</span>
                </ButtonLink>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
