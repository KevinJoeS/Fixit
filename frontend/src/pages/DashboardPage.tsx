import { OctagonAlert, Plus } from "lucide-react";
import { Link } from "react-router";
import { DeviceRows } from "@/components/DeviceRows";
import { ImpactOverview } from "@/components/ImpactOverview";
import { ReportRows, SessionRows } from "@/components/Rows";
import { criticalAlerts } from "@/components/SafetyAlert";
import { ButtonLink } from "@/components/ui/Button";
import { Load, Page, Section } from "@/components/ui/Page";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";

function FirstDevice() {
  return (
    <div className="max-w-2xl space-y-5 border-t border-line pt-8">
      <h2 className="text-2xl font-bold">Which device has a problem?</h2>
      <p className="text-lg">
        Add it first. Its age, condition and warranty all count when FixIt compares a repair with a replacement.
      </p>
      <ButtonLink to="/app/devices/new">
        <Plus aria-hidden className="size-4" />
        Add a device
      </ButtonLink>
    </div>
  );
}

export default function DashboardPage() {
  const overview = useResource(async () => {
    const [summary, impact, devices] = await Promise.all([api.summary(), api.impact(), api.devices()]);
    return { summary, impact, devices };
  }, "overview");
  const hasDevices = Boolean(overview.data?.devices.length);

  return (
    <Page
      title="Overview"
      actions={
        hasDevices && (
          <ButtonLink to="/app/devices/new" variant="secondary">
            <Plus aria-hidden className="size-4" />
            Add a device
          </ButtonLink>
        )
      }
    >
      <Load resource={overview} what="your overview">
        {({ summary, impact, devices }) => {
          if (!devices.length) return <FirstDevice />;
          const states = Object.fromEntries(impact.devices.map((device) => [device.device_id, device.state]));
          const blocked = devices.filter((device) => criticalAlerts(device.open_alerts).length);
          return (
            <>
              {blocked.length > 0 && (
                <div role="alert" className="mb-8 rounded-control border-2 border-danger bg-danger-wash p-5">
                  <h2 className="flex items-center gap-2 text-xl font-bold text-danger">
                    <OctagonAlert aria-hidden className="size-6" />
                    Do not use {blocked.length === 1 ? "this device" : "these devices"}
                  </h2>
                  <ul className="mt-2 space-y-1">
                    {blocked.map((device) => (
                      <li key={device.id}>
                        <Link to={`/app/devices/${device.id}`} className="link font-semibold">
                          {device.name}
                        </Link>
                        : {device.open_alerts.map((alert) => alert.title).join(", ")}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <Section id="devices" title="Devices">
                <DeviceRows devices={devices} states={states} />
              </Section>
              <Section id="checks" title="Recent checks">
                {summary.recent_sessions.length ? (
                  <SessionRows sessions={summary.recent_sessions} />
                ) : (
                  <p className="text-muted">No checks yet. Start one from a device above.</p>
                )}
              </Section>
              <Section
                id="reports"
                title="Reports"
                intro={
                  summary.recent_reports.length > 0 && (
                    <Link to="/app/reports" className="link">
                      All reports
                    </Link>
                  )
                }
              >
                {summary.recent_reports.length ? (
                  <ReportRows reports={summary.recent_reports} />
                ) : (
                  <p className="text-muted">No reports yet. You can create one from the results of a check.</p>
                )}
              </Section>
              {summary.devices_assessed > 0 && (
                <Section id="impact" title="Repair and e-waste">
                  <ImpactOverview impact={impact} />
                </Section>
              )}
            </>
          );
        }}
      </Load>
    </Page>
  );
}
