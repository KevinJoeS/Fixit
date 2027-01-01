import { Navigate, useNavigate, useParams } from "react-router";
import { AnswerList } from "@/components/AnswerList";
import { Bullets, NextSteps, StatusKey } from "@/components/CheckResult";
import { FaultList } from "@/components/FaultList";
import { FaultMap, numberParts } from "@/components/FaultMap";
import { Photo } from "@/components/Photo";
import { criticalAlerts, SafetyAlert } from "@/components/SafetyAlert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Results } from "@/types/api";
import { plural } from "@/utils/format";

function Findings({ results, reload }: { results: Results; reload: () => void }) {
  const navigate = useNavigate();
  const { session } = results;
  const numbers = numberParts(session.faults);
  const hasMap = Object.keys(numbers).length > 0;
  const alerts = criticalAlerts(session.alerts);
  return (
    <>
      {alerts.map((alert) => (
        <div key={alert.id} className="max-w-3xl pb-8">
          <SafetyAlert alert={alert} />
        </div>
      ))}
      <div className="mb-5 rounded-panel bg-accent-soft p-5 sm:p-7">
        <p className="max-w-3xl text-xl leading-relaxed font-semibold text-accent-deep sm:text-2xl">{results.summary}</p>
        {session.faults.length > 0 && (
          <p className="mt-3 text-sm">
            {results.summary_method === "llm"
              ? "Written by a language model from the evidence below, and checked by the safety rules."
              : "Put together by FixIt's rules from the evidence below."}
          </p>
        )}
      </div>
      {session.faults.length > 0 && (
        <section aria-labelledby="causes" className="panel mb-5 p-5 sm:p-7">
          <h2 id="causes" className="pb-4 text-xl font-bold">
            Possible causes
          </h2>
          <div className={hasMap ? "grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]" : "max-w-3xl"}>
            <div className="min-w-0">
              <FaultList faults={session.faults} numbers={numbers} compact />
              <StatusKey />
            </div>
            {hasMap && (
              <div className="order-first rounded-panel bg-wash p-4 sm:p-6 lg:order-none">
                <div className="mx-auto max-w-md lg:sticky lg:top-6">
                  <FaultMap category={session.device.category} faults={session.faults} numbers={numbers} />
                </div>
              </div>
            )}
          </div>
        </section>
      )}
      {alerts.length === 0 && (
        <Section title="What to do next">
          <NextSteps steps={results.steps} />
        </Section>
      )}
      <Section title="Questions for a technician">
        <Bullets items={results.technician_questions} />
      </Section>
      <Section title="What is still uncertain">
        <Bullets items={results.uncertainties} />
      </Section>
      <Section title="Photos">
        {session.images.length > 0 && (
          <ul className="mb-4 flex flex-wrap gap-4">
            {session.images.map((image) => (
              <li key={image.id} className="w-40">
                <Photo image={{ id: image.id, view_label: image.view_label }} className="border border-line" />
                <p className="mt-1 text-sm font-semibold">{image.view_label}</p>
                <p className="text-sm text-muted">
                  {image.analysis?.status === "completed"
                    ? plural(image.analysis.findings.length, "finding")
                    : "Not analysed"}
                </p>
              </li>
            ))}
          </ul>
        )}
        <ButtonLink to={`/app/sessions/${session.id}/images`} variant="secondary">
          {session.images.length ? "See what was found, or add photos" : "Add photos"}
        </ButtonLink>
      </Section>
      <Section title="Your answers" intro="A changed answer changes the result, and may bring up new questions.">
        <AnswerList
          sessionId={session.id}
          answered={session.answered}
          onChange={(changed) => {
            if (changed.status === "completed") reload();
            else void navigate(`/app/sessions/${session.id}`);
          }}
        />
      </Section>
      <p className="px-1 pt-2 text-muted">{results.disclaimer}</p>
    </>
  );
}

export default function ResultsPage() {
  const { sessionId = "" } = useParams();
  const navigate = useNavigate();
  const resource = useResource(() => api.results(sessionId), sessionId);
  const report = useAction(async () => {
    const created = await api.createReport(sessionId);
    await navigate(`/app/reports/${created.id}`);
  });
  const session = resource.data?.session;
  // Only a finished check has results. The other states have their own page.
  if (session && session.status !== "completed") return <Navigate to={`/app/sessions/${sessionId}`} replace />;
  return (
    <Page
      title={session?.problem.title ?? "Results"}
      intro={session?.device.name}
      back={session && { to: `/app/devices/${session.device.id}`, label: "Back to the device" }}
      actions={
        session && (
          <>
            <Button variant="secondary" pending={report.pending} onClick={() => report.run()}>
              Create a report
            </Button>
            <ButtonLink to={`/app/sessions/${sessionId}/assessment`}>Repair or replace?</ButtonLink>
          </>
        )
      }
    >
      <ErrorNotice error={report.error} />
      <Load resource={resource} what="the results">
        {(results) => <Findings results={results} reload={resource.reload} />}
      </Load>
    </Page>
  );
}
