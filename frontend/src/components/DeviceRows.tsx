import { OctagonAlert } from "lucide-react";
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

export function DeviceRows({ devices, states }: DeviceRowsProps) {
  return (
    <ul className="rows">
      {devices.map((device) => {
        const blocked = criticalAlerts(device.open_alerts).length > 0;
        const state = states[device.id];
        return (
          <li key={device.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
            <div className="min-w-0">
              <Link to={`/app/devices/${device.id}`} className="text-lg font-bold hover:underline">
                {device.name}
              </Link>
              <p className="text-muted">
                {device.category_name}, {ageText(device.age_years)}
                {state && <>. {DEVICE_STATE[state]}.</>}
              </p>
            </div>
            {blocked ? (
              <Link
                to={`/app/devices/${device.id}`}
                className="inline-flex min-h-11 items-center gap-2 font-bold text-danger underline underline-offset-4"
              >
                <OctagonAlert aria-hidden className="size-5" />
                Open safety alert
              </Link>
            ) : (
              !isGone(state) && (
                <ButtonLink to={`/app/devices/${device.id}/diagnose`} variant="secondary">
                  Start a check
                  <span className="sr-only"> of {device.name}</span>
                </ButtonLink>
              )
            )}
          </li>
        );
      })}
    </ul>
  );
}
