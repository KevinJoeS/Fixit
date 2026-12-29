import { Download } from "lucide-react";
import { Link, useParams } from "react-router";
import { ageText } from "@/components/DeviceRows";
import { ComparisonTable, OutcomePanel } from "@/components/AssessmentView";
import { Bullets, NextSteps } from "@/components/CheckResult";
import { FaultList } from "@/components/FaultList";
import { Photo } from "@/components/Photo";
import { criticalAlerts, SafetyAlert } from "@/components/SafetyAlert";
import { Button } from "@/components/ui/Button";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Report } from "@/types/api";
import { formatDateTime } from "@/utils/format";
import { saveFile } from "@/utils/download";
import { answerSource, CONDITION, FINDING_REVIEW, WARRANTY } from "@/utils/labels";

function Contents({ report }: { report: Report }) {
  const { snapshot } = report;
  const { device, assessment, recommendation } = snapshot;
  const facts: [string, string][] = [
    ["Device", device.name],
    ["Age", ageText(device.age_years)],
    ["Condition", CONDITION[device.condition]],
    ["Warranty", WARRANTY[device.warranty_status]],
    ...device.specifications.map((item): [string, string] => [
      item.label,
      item.unit ? `${item.value} ${item.unit}` : item.value,
    ]),
  ];
  return (
    <>
      <p className="mb-8 max-w-3xl border-l-4 border-accent pl-4 text-lg">{snapshot.disclaimer}</p>
      {snapshot.alerts.map((alert) => (
        <div key={alert.id} className="mb-6 max-w-3xl">
          <SafetyAlert alert={alert} />
        </div>
      ))}
      <Section title="Summary">
        <p className="max-w-3xl text-lg">{snapshot.summary}</p>
      </Section>
      {recommendation?.outcome && (
        <Section title="Repair or replace?">
          <div className="max-w-3xl space-y-6">
            <OutcomePanel heading="h3" outcome={recommendation.outcome} reasons={recommendation.reasons} />
            {assessment && <ComparisonTable rows={assessment.comparison} />}
          </div>
        </Section>
      )}
      <Section title="Reported problem">
        <blockquote className="max-w-3xl border-l-4 border-line pl-4 break-words">
          {snapshot.problem.description}
        </blockquote>
        {snapshot.problem.title && (
          <p className="mt-3">
            Checked as: <strong>{snapshot.problem.title}</strong>
          </p>
        )}
      </Section>
      {snapshot.faults.length > 0 && (
        <Section title="Causes and evidence">
          <div className="max-w-3xl">
            <FaultList faults={snapshot.faults} compact />
          </div>
        </Section>
      )}
      {criticalAlerts(snapshot.alerts).length === 0 && (
        <Section title="What to do next">
          <NextSteps steps={snapshot.steps} />
        </Section>
      )}
      <Section title="Questions for a technician">
        <Bullets items={snapshot.technician_questions} />
      </Section>
      {snapshot.uncertainties.length > 0 && (
        <Section title="What is still uncertain">
          <Bullets items={snapshot.uncertainties} />
        </Section>
      )}
      {snapshot.images.length > 0 && (
        <Section title="Photos">
          <ul className="grid gap-6 sm:grid-cols-2">
            {snapshot.images.map((image) => (
              <li key={image.id} className="space-y-1">
                <Photo image={image} className="border border-line" />
                <p className="font-semibold">{image.view_label}</p>
                {image.analysis?.findings.map((finding) => (
                  <p key={finding.id}>
                    {finding.label}: <span className="text-muted">{FINDING_REVIEW[finding.review ?? "open"]}</span>
                  </p>
                ))}
                {!image.analysis?.findings.length && (
                  <p className="text-[0.95rem] text-muted">{image.analysis?.summary ?? "Not analysed."}</p>
                )}
              </li>
            ))}
          </ul>
        </Section>
      )}
      <Section title="Answers">
        {snapshot.answers.length === 0 ? (
          <p>The check stopped before any question was answered.</p>
        ) : (
          <dl className="max-w-3xl rows">
            {snapshot.answers.map((item) => (
              <div key={item.question} className="py-2.5">
                <dt className="text-sm text-muted">{item.question}</dt>
                <dd className="font-semibold">{item.answer}</dd>
                {answerSource(item.source) && <dd className="text-sm text-muted">{answerSource(item.source)}</dd>}
              </div>
            ))}
          </dl>
        )}
      </Section>
      <Section title="Device">
        <dl className="grid max-w-2xl gap-x-6 gap-y-1 sm:grid-cols-[12rem_1fr]">
          {facts.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted">{label}</dt>
              <dd className="mb-2 font-semibold sm:mb-0">{value}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </>
  );
}

export default function ReportPage() {
  const { reportId = "" } = useParams();
  const resource = useResource(() => api.report(reportId), reportId);
  const download = useAction(async () => saveFile(await api.reportFile(reportId), "FixIt-report.pdf"));
  const report = resource.data;
  return (
    <Page
      title={report?.title ?? "Report"}
      intro={
        report && (
          <>
            {formatDateTime(report.created_at)}.{" "}
            <Link to={`/app/sessions/${report.session_id}`} className="link">
              Go to the check
            </Link>
          </>
        )
      }
      back={{ to: "/app/reports", label: "Reports" }}
      actions={
        report && (
          <Button pending={download.pending} onClick={() => download.run()}>
            <Download aria-hidden className="size-4" />
            Download PDF
          </Button>
        )
      }
    >
      <ErrorNotice error={download.error} />
      <Load resource={resource} what="the report">
        {(loaded) => <Contents report={loaded} />}
      </Load>
    </Page>
  );
}
