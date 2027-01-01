import { Laptop, MessageSquareText, OctagonAlert, Plus, Scale, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { LaptopDiagram } from "@/components/diagram/LaptopDiagram";
import { DeviceRows } from "@/components/DeviceRows";
import { ImpactOverview } from "@/components/ImpactOverview";
import { ReportRows, SessionRows } from "@/components/Rows";
import { criticalAlerts } from "@/components/SafetyAlert";
import { ButtonLink } from "@/components/ui/Button";
import { Load, Page } from "@/components/ui/Page";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { DashboardSummary, Impact } from "@/types/api";
import { formatNumber } from "@/utils/format";

const STEPS = [
  { icon: Laptop, title: "Add your laptop", text: "Its age, condition and warranty count later." },
  { icon: MessageSquareText, title: "Say what is wrong", text: "Use your own words. Photos are optional." },
  { icon: ShieldCheck, title: "Rule out danger", text: "FixIt stops if something is not safe." },
  { icon: Scale, title: "Repair or replace", text: "Compare the costs and see the reasons." },
];

function FirstDevice() {
  return (
    <section aria-labelledby="first">
      <h2 id="first" className="pb-4 text-2xl font-bold">
        How it works
      </h2>
      <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map(({ icon: Icon, title, text }) => (
          <li key={title} className="panel p-5">
            <Icon aria-hidden className="size-8 text-accent" strokeWidth={1.75} />
            <h3 className="mt-4 text-lg font-bold">{title}</h3>
            <p className="mt-1 text-muted">{text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Figures({ summary, impact }: { summary: DashboardSummary; impact: Impact }) {
  const figures = [
    { label: summary.devices === 1 ? "Laptop" : "Laptops", value: String(summary.devices) },
    { label: summary.sessions_total === 1 ? "Check" : "Checks", value: String(summary.sessions_total) },
    { label: "Repaired and in use", value: String(impact.devices_kept_in_use) },
    { label: "E-waste avoided", value: `${formatNumber(impact.waste_avoided_kg)} kg` },
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-5 border-t border-white/20 pt-6 sm:grid-cols-4">
      {figures.map((figure) => (
        <div key={figure.label} className="flex flex-col-reverse">
          <dt className="text-accent-soft">{figure.label}</dt>
          <dd className="text-4xl font-extrabold tracking-tight">{figure.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Panel({ id, title, more, children }: { id: string; title: string; more?: ReactNode; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="panel min-w-0 p-5 sm:p-7">
      <div className="flex items-baseline justify-between gap-4 pb-3">
        <h2 id={id} className="text-xl font-bold">
          {title}
        </h2>
        {more}
      </div>
      {children}
    </section>
  );
}

export default function DashboardPage() {
  const overview = useResource(async () => {
    const [summary, impact, devices] = await Promise.all([api.summary(), api.impact(), api.devices()]);
    return { summary, impact, devices };
  }, "overview");
  const data = overview.data;

  return (
    <Page
      title="Repair it before you replace it."
      tabTitle="Overview"
      intro="Find the likely fault, stay safe, and see whether a repair is worth the money."
      actions={
        <ButtonLink to="/app/devices/new" className="px-6 text-lg">
          <Plus aria-hidden className="size-5" />
          Add a laptop
        </ButtonLink>
      }
      picture={<LaptopDiagram dark title="A laptop drawn as separate layers" className="h-80 w-auto" />}
      figures={data && data.devices.length > 0 && <Figures summary={data.summary} impact={data.impact} />}
    >
      <Load resource={overview} what="your overview">
        {({ summary, impact, devices }) => {
          if (!devices.length) return <FirstDevice />;
          const states = Object.fromEntries(impact.devices.map((device) => [device.device_id, device.state]));
          const blocked = devices.filter((device) => criticalAlerts(device.open_alerts).length);
          return (
            <div className="space-y-8">
              {blocked.length > 0 && (
                <div role="alert" className="rounded-panel border-2 border-danger bg-danger-wash p-5 sm:px-7">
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
              <section aria-labelledby="devices">
                <h2 id="devices" className="pb-4 text-2xl font-bold">
                  Your laptops
                </h2>
                <DeviceRows devices={devices} states={states} />
              </section>
              <div className="grid items-start gap-5 lg:grid-cols-2">
                <Panel id="checks" title="Recent checks">
                  {summary.recent_sessions.length ? (
                    <SessionRows sessions={summary.recent_sessions} />
                  ) : (
                    <p className="text-muted">No checks yet. Start one from a laptop above.</p>
                  )}
                </Panel>
                <Panel
                  id="reports"
                  title="Reports"
                  more={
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
                </Panel>
              </div>
              {summary.devices_assessed > 0 && (
                <Panel id="impact" title="Repair and e-waste">
                  <ImpactOverview impact={impact} />
                </Panel>
              )}
            </div>
          );
        }}
      </Load>
    </Page>
  );
}
