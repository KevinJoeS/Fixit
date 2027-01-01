import { ReportRows } from "@/components/Rows";
import { ButtonLink } from "@/components/ui/Button";
import { Load, Page } from "@/components/ui/Page";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";

export default function ReportsPage() {
  const reports = useResource(api.reports, "reports");
  return (
    <Page title="Reports" intro="Each report keeps what was known on the day it was made.">
      <Load resource={reports} what="your reports">
        {(list) =>
          list.length ? (
            <div className="panel px-5 py-2 sm:px-7 [&>.rows]:border-0">
              <ReportRows reports={list} />
            </div>
          ) : (
            <div className="space-y-5">
              <p className="text-lg text-muted">No reports yet. You can create one from the results of a check.</p>
              <ButtonLink to="/app/devices" variant="secondary">
                Go to your devices
              </ButtonLink>
            </div>
          )
        }
      </Load>
    </Page>
  );
}
