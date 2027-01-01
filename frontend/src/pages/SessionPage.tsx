import { ImagePlus } from "lucide-react";
import { useEffect, useRef } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { AlertActions } from "@/components/AlertActions";
import { AnswerList } from "@/components/AnswerList";
import { ExplainBox } from "@/components/ExplainBox";
import { FaultList } from "@/components/FaultList";
import { QuestionForm } from "@/components/QuestionForm";
import { criticalAlerts, openAlerts, SafetyAlert } from "@/components/SafetyAlert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Session } from "@/types/api";
import { plural } from "@/utils/format";

/** Everything else disappears: a stopped check has nothing to say except how to stay safe. */
function Stopped({ session, onResolved }: { session: Session; onResolved: () => void }) {
  const navigate = useNavigate();
  const report = useAction(async () => {
    const created = await api.createReport(session.id);
    await navigate(`/app/reports/${created.id}`);
  });
  const alerts = criticalAlerts(session.alerts);
  return (
    <div className="max-w-3xl space-y-6">
      {alerts.map((alert, index) => (
        <SafetyAlert key={alert.id} alert={alert} focus={index === 0} />
      ))}
      <p className="text-lg">
        {alerts.length
          ? "FixIt gives no repair steps for a device in this state."
          : "This check was ended for safety. The alert has since been closed, so you can start a new check."}
      </p>
      <ErrorNotice error={report.error} />
      <div className="flex flex-wrap gap-3 empty:hidden">
        {session.status === "safety_stopped" && (
          <Button variant="secondary" pending={report.pending} onClick={() => report.run()}>
            Create a report for a technician
          </Button>
        )}
        {alerts.length === 0 && (
          <ButtonLink to={`/app/devices/${session.device.id}/diagnose`}>Start a new check</ButtonLink>
        )}
      </div>
      {alerts.map((alert) => (
        <AlertActions key={alert.id} alert={alert} onResolved={onResolved} />
      ))}
    </div>
  );
}

function Progress({ session }: { session: Session }) {
  const done = session.answered.filter((item) => item.source === "user").length;
  const left = session.questions_left_at_most;
  if (left === null) {
    return <p className="mb-8 text-sm text-muted">How many questions follow depends on the problem.</p>;
  }
  const share = done + left ? (done / (done + left)) * 100 : 0;
  return (
    <div className="mb-8">
      <p className="text-sm text-muted">
        {done > 0 && `${plural(done, "answer")} so far. `}
        {left <= 1 ? "This is the last question." : `At most ${left} questions left.`}
      </p>
      <div aria-hidden className="mt-2 h-2.5 overflow-hidden rounded-full bg-accent-soft">
        <div className="h-full rounded-full bg-accent transition-[width] duration-300" style={{ width: `${share}%` }} />
      </div>
    </div>
  );
}

function Running({ session, onChange, reload }: RunningProps) {
  const navigate = useNavigate();
  const question = session.current_question;
  const first = useRef(question?.key);
  const answer = useAction(async (values: string[]) => {
    if (question) onChange(await api.answer(session.id, question.key, values));
  });
  const finish = useAction(async () => onChange(await api.finishSession(session.id)));
  const { clear } = answer;
  const key = question?.key;
  useEffect(() => clear(), [key, clear]);
  if (!question) return null;

  const cautions = openAlerts(session.alerts).filter((alert) => alert.severity === "caution");
  const canFinish = session.problem.key !== null && session.answered.some((item) => item.key === "safety_screen");
  const { problem } = session;

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div className="panel min-w-0 p-5 sm:p-8">
        <Progress session={session} />
        {cautions.map((alert) => (
          <div key={alert.id} className="mb-6">
            <SafetyAlert alert={alert} />
          </div>
        ))}
        <QuestionForm
          key={question.key}
          question={question}
          pending={answer.pending}
          error={answer.error}
          onAnswer={answer.run}
          focus={question.key !== first.current}
        />
        <div className="mt-8 space-y-4">
          {session.assistant_available && <ExplainBox key={question.key} sessionId={session.id} onStopped={reload} />}
          <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
            {canFinish && (
              <Button variant="secondary" pending={finish.pending} onClick={() => finish.run()}>
                Show results now
              </Button>
            )}
            <Button variant="quiet" onClick={() => navigate(`/app/sessions/${session.id}/images`)}>
              <ImagePlus aria-hidden className="size-4" />
              {session.images.length ? "See or add photos" : "Add photos"}
            </Button>
          </div>
          <ErrorNotice error={finish.error} />
        </div>
      </div>

      <aside className="min-w-0 space-y-6">
        {session.faults.length > 0 && (
          <section aria-labelledby="evidence" className="panel p-5 sm:p-6">
            <h2 id="evidence" className="pb-3 text-xl font-bold">
              Evidence so far
            </h2>
            <FaultList faults={session.faults} compact />
          </section>
        )}
        <section aria-labelledby="understood" className="panel p-5 sm:p-6">
          <h2 id="understood" className="pb-3 text-xl font-bold">
            What you described
          </h2>
          <blockquote className="rounded-control bg-wash px-4 py-3 break-words">{problem.description}</blockquote>
          {problem.extraction_method === "llm" && !problem.extraction_note && (
            <p className="mt-2 text-sm text-muted">A language model read this description.</p>
          )}
          {problem.extraction_note && <p className="mt-2 text-sm text-muted">{problem.extraction_note}</p>}
        </section>
        {session.answered.length > 0 && (
          <section aria-labelledby="answers" className="panel p-5 sm:p-6">
            <h2 id="answers" className="pb-3 text-xl font-bold">
              Your answers
            </h2>
            <AnswerList sessionId={session.id} answered={session.answered} onChange={onChange} />
          </section>
        )}
      </aside>
    </div>
  );
}

interface RunningProps {
  session: Session;
  onChange: (session: Session) => void;
  reload: () => void;
}

export default function SessionPage() {
  const { sessionId = "" } = useParams();
  const resource = useResource(() => api.session(sessionId), sessionId);
  const session = resource.data;
  if (session?.status === "completed") return <Navigate to={`/app/sessions/${sessionId}/results`} replace />;
  return (
    <Page
      title={session?.problem.title ?? "Check"}
      intro={session?.device.name}
      back={session && { to: `/app/devices/${session.device.id}`, label: "Back to the device" }}
    >
      <Load resource={resource} what="the check">
        {(loaded) =>
          loaded.status === "safety_stopped" || criticalAlerts(loaded.alerts).length ? (
            <Stopped session={loaded} onResolved={resource.reload} />
          ) : (
            <Running session={loaded} onChange={resource.set} reload={resource.reload} />
          )
        }
      </Load>
    </Page>
  );
}
