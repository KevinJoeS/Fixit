import { ChevronRight } from "lucide-react";
import { Link } from "react-router";
import type { ReportSummary, SessionSummary } from "@/types/api";
import { formatDate } from "@/utils/format";
import { OUTCOME, SESSION_STATUS } from "@/utils/labels";

const ROW = "group flex items-center gap-4 py-3 hover:bg-wash";

export function sessionPath(session: Pick<SessionSummary, "id" | "status">): string {
  return session.status === "completed" ? `/app/sessions/${session.id}/results` : `/app/sessions/${session.id}`;
}

export function SessionRows({ sessions, showDevice = true }: { sessions: SessionSummary[]; showDevice?: boolean }) {
  return (
    <ul className="rows">
      {sessions.map((session) => (
        <li key={session.id}>
          <Link to={sessionPath(session)} className={ROW}>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold group-hover:underline">
                {session.problem_title ?? session.description}
              </span>
              <span className="block text-sm text-muted">
                {showDevice && <>{session.device.name}, </>}
                {formatDate(session.created_at)}
              </span>
            </span>
            <span
              className={`shrink-0 text-sm ${session.status === "safety_stopped" ? "font-bold text-danger" : session.status === "in_progress" ? "font-semibold text-accent" : "text-muted"}`}
            >
              {SESSION_STATUS[session.status]}
            </span>
            <ChevronRight aria-hidden className="size-5 shrink-0 text-muted" />
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ReportRows({ reports }: { reports: ReportSummary[] }) {
  return (
    <ul className="rows">
      {reports.map((report) => (
        <li key={report.id}>
          <Link to={`/app/reports/${report.id}`} className={ROW}>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold group-hover:underline">{report.title}</span>
              <span className="block text-sm text-muted">
                {formatDate(report.created_at)}
                {report.outcome && <>, {OUTCOME[report.outcome].toLowerCase()}</>}
              </span>
            </span>
            <ChevronRight aria-hidden className="size-5 shrink-0 text-muted" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
