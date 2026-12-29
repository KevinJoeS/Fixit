import { OctagonAlert, TriangleAlert } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import type { Alert } from "@/types/api";
import { formatDate } from "@/utils/format";

interface SafetyAlertProps {
  alert: Alert;
  /** Moves the keyboard and screen reader here, for a warning that has just appeared. */
  focus?: boolean;
  children?: ReactNode;
}

export function SafetyAlert({ alert, focus = false, children }: SafetyAlertProps) {
  const box = useRef<HTMLElement>(null);
  const critical = alert.severity === "critical";
  useEffect(() => {
    if (focus) box.current?.focus();
  }, [focus]);
  return (
    <section
      ref={box}
      tabIndex={-1}
      role={critical && !alert.resolved_at ? "alert" : undefined}
      className={
        critical
          ? "rounded-control border-2 border-danger bg-danger-wash p-5 sm:p-6"
          : "rounded-control border border-caution bg-caution-wash p-5"
      }
    >
      <h2 className={`flex items-start gap-3 font-bold ${critical ? "text-2xl text-danger" : "text-lg"}`}>
        {critical ? (
          <OctagonAlert aria-hidden className="mt-0.5 size-7 shrink-0" />
        ) : (
          <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-caution" />
        )}
        {alert.title}
      </h2>
      <p className={`mt-2 ${critical ? "text-lg" : ""}`}>{alert.message}</p>
      {alert.actions.length > 0 && (
        <ul className={`mt-3 list-disc space-y-1.5 pl-6 ${critical ? "text-lg font-semibold" : ""}`}>
          {alert.actions.map((action) => (
            <li key={action}>{action}</li>
          ))}
        </ul>
      )}
      {alert.trigger && <p className="mt-3 text-sm text-muted">Raised because of: {alert.trigger}</p>}
      {alert.resolved_at && (
        <p className="mt-3 font-semibold">
          Closed on {formatDate(alert.resolved_at)}. {alert.resolution}
        </p>
      )}
      {children && <div className="mt-4">{children}</div>}
    </section>
  );
}

/** The alerts that still need attention, the critical ones first. */
export function openAlerts(alerts: Alert[]): Alert[] {
  return alerts
    .filter((alert) => !alert.resolved_at)
    .sort((a, b) => Number(b.severity === "critical") - Number(a.severity === "critical"));
}

/** While one of these is open, the safety steps replace every other recommendation. */
export function criticalAlerts(alerts: Alert[]): Alert[] {
  return openAlerts(alerts).filter((alert) => alert.severity === "critical");
}
