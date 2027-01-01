import { useEffect, useMemo, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { ComparisonTable, FactorList, OutcomePanel } from "@/components/AssessmentView";
import { Bullets } from "@/components/CheckResult";
import { CostSlider } from "@/components/CostSlider";
import { Button } from "@/components/ui/Button";
import { Choices, Field, TextInput } from "@/components/ui/Field";
import { ErrorNotice, Notice } from "@/components/ui/Notice";
import { Load, Loading, Page, Section } from "@/components/ui/Page";
import { useProfile } from "@/contexts/ProfileContext";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import { type ApiError, toApiError } from "@/services/http";
import type { Assessment, AssessmentInput, AssessmentResult, Session } from "@/types/api";

/** FixIt knows no exchange rates, so costs saved in another currency are left out. */
export function initialForm(saved: Assessment | null, currency: string) {
  const inputs = saved?.inputs;
  const costs = saved?.result.currency === currency ? inputs : undefined;
  const text = (value: number | null | undefined) => (value == null ? "" : String(value));
  return {
    repair: text(costs?.repair_cost?.amount),
    repairSource: costs?.repair_cost?.source === "technician_quote" ? ("technician_quote" as const) : ("user_estimate" as const),
    replacement: text(costs?.replacement_cost?.amount),
    replacementSource: costs?.replacement_cost?.source === "seen_price" ? ("seen_price" as const) : ("user_estimate" as const),
    parts: inputs?.parts_availability ?? "unknown",
    needs: inputs?.meets_needs ?? "unknown",
    reliability: inputs?.reliability ?? "unknown",
    yearsRepair: text(inputs?.years_after_repair),
    yearsNew: text(inputs?.years_new_device),
  };
}

type Form = ReturnType<typeof initialForm>;

/** Empty and impossible numbers become "not given", so the preview never works with half an entry. */
export function amount(value: string, above = -Number.EPSILON): number | null {
  const number = Number(value);
  return value.trim() !== "" && Number.isFinite(number) && number > above ? number : null;
}

function toInput(sessionId: string, form: Form): AssessmentInput {
  const repair = amount(form.repair);
  const replacement = amount(form.replacement, 0);
  return {
    session_id: sessionId,
    repair_cost: repair === null ? null : { amount: repair, source: form.repairSource },
    replacement_cost: replacement === null ? null : { amount: replacement, source: form.replacementSource },
    parts_availability: form.parts,
    meets_needs: form.needs,
    reliability: form.reliability,
    years_after_repair: amount(form.yearsRepair, 0),
    years_new_device: amount(form.yearsNew, 0),
  };
}

/** Asks the server again shortly after the last change. The rules live there, not in the browser. */
function usePreview(input: AssessmentInput) {
  const [state, setState] = useState<{ result: AssessmentResult | null; error: ApiError | null }>({
    result: null,
    error: null,
  });
  const body = JSON.stringify(input);
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      api.previewAssessment(JSON.parse(body) as AssessmentInput).then(
        (result) => live && setState({ result, error: null }),
        (error: unknown) => live && setState((current) => ({ ...current, error: toApiError(error) })),
      );
    }, 250);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [body]);
  return state;
}

function CostField({ label, hint, value, currency, onChange, error }: CostFieldProps) {
  return (
    <Field label={`${label} in ${currency}`} hint={hint} error={error}>
      {(control) => (
        <TextInput
          {...control}
          type="number"
          inputMode="decimal"
          min={0}
          max={100_000_000}
          step={0.01}
          className="max-w-52"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  );
}

interface CostFieldProps {
  label: string;
  hint: string;
  value: string;
  currency: string;
  error?: string;
  onChange: (value: string) => void;
}

function Assess({ session, saved }: { session: Session; saved: Assessment | null }) {
  const { currency } = useProfile().profile;
  const navigate = useNavigate();
  const [form, setForm] = useState(() => initialForm(saved, currency));
  const otherCurrency = saved && saved.result.currency !== currency ? saved.result.currency : null;
  const [savedForm, setSavedForm] = useState<Form | null>(saved && !otherCurrency ? form : null);
  const input = useMemo(() => toInput(session.id, form), [session.id, form]);
  const { result, error } = usePreview(input);
  const set = <Key extends keyof Form>(key: Key, value: Form[Key]) => setForm({ ...form, [key]: value });

  const save = useAction(async () => {
    await api.saveAssessment(input);
    setSavedForm(form);
  });
  const report = useAction(async () => {
    if (savedForm !== form) await api.saveAssessment(input);
    const created = await api.createReport(session.id);
    await navigate(`/app/reports/${created.id}`);
  });
  const repair = amount(form.repair);
  const replacement = amount(form.replacement, 0);
  const canCompare = repair !== null && replacement !== null;

  return (
    <>
      <div className="grid items-start gap-x-8 gap-y-8 lg:grid-cols-2">
        <form className="panel min-w-0 space-y-7 p-5 sm:p-7" onSubmit={(event) => event.preventDefault()}>
          {otherCurrency && !savedForm && (
            <Notice>
              You saved your costs in {otherCurrency}. FixIt knows no exchange rates, so please enter them in {currency}.
            </Notice>
          )}
          <div className="space-y-3">
            <CostField
              label="Repair cost"
              hint="With parts, labour and tax. Leave it empty if you don't know yet."
              currency={currency}
              value={form.repair}
              onChange={(value) => set("repair", value)}
            />
            <Choices
              legend="Where the repair cost comes from"
              hideLegend
              value={form.repairSource}
              options={[
                { value: "technician_quote", label: "A technician's quote" },
                { value: "user_estimate", label: "My estimate" },
              ]}
              onChange={(value) => set("repairSource", value)}
            />
          </div>
          <div className="space-y-3">
            <CostField
              label="Price of a comparable device"
              hint="One that does the same job, not the newest model. FixIt does not know current prices."
              currency={currency}
              value={form.replacement}
              onChange={(value) => set("replacement", value)}
            />
            <Choices
              legend="Where the replacement price comes from"
              hideLegend
              value={form.replacementSource}
              options={[
                { value: "seen_price", label: "A price I saw" },
                { value: "user_estimate", label: "My estimate" },
              ]}
              onChange={(value) => set("replacementSource", value)}
            />
          </div>
          <Choices
            legend="Are the parts available?"
            hint="Ask the technician or the maker."
            value={form.parts}
            options={[
              { value: "available", label: "Yes" },
              { value: "limited", label: "Hard to find" },
              { value: "unavailable", label: "No" },
              { value: "unknown", label: "Not checked" },
            ]}
            onChange={(value) => set("parts", value)}
          />
          <Choices
            legend="Once repaired, would it do everything you need?"
            value={form.needs}
            options={[
              { value: "yes", label: "Yes" },
              { value: "partly", label: "Partly" },
              { value: "no", label: "No" },
              { value: "unknown", label: "Not sure" },
            ]}
            onChange={(value) => set("needs", value)}
          />
          <Choices
            legend="Did it have other faults before this one?"
            value={form.reliability}
            options={[
              { value: "none", label: "No" },
              { value: "some", label: "Some" },
              { value: "serious", label: "It fails often" },
              { value: "unknown", label: "Not sure" },
            ]}
            onChange={(value) => set("reliability", value)}
          />
          <fieldset>
            <legend className="font-semibold">Years of use you expect</legend>
            <p className="text-sm text-muted">
              Optional. If you leave these empty, FixIt works with planning values and says so.
            </p>
            <div className="mt-3 grid gap-4 xs:grid-cols-2">
              {(
                [
                  ["yearsRepair", "After the repair"],
                  ["yearsNew", "From a new device"],
                ] as const
              ).map(([key, label]) => (
                <Field key={key} label={label}>
                  {(control) => (
                    <TextInput
                      {...control}
                      type="number"
                      inputMode="decimal"
                      min={0.5}
                      max={30}
                      step={0.5}
                      value={form[key]}
                      onChange={(event) => set(key, event.target.value)}
                    />
                  )}
                </Field>
              ))}
            </div>
          </fieldset>
        </form>

        <div className="min-w-0">
          <div className="space-y-5 lg:sticky lg:top-6">
            <ErrorNotice error={error} />
            {!result && !error && <Loading>Weighing the options</Loading>}
            {result && (
              <div aria-live="polite">
                <OutcomePanel heading="h2" outcome={result.outcome} reasons={result.reasons} />
              </div>
            )}
            {result && canCompare && result.outcome !== "professional_inspection_required" && (
              <div className="panel p-5 sm:p-7">
                <CostSlider
                  repair={repair}
                  replacement={replacement}
                  currency={currency}
                  switchPoint={result.switch_point}
                  onChange={(value) => set("repair", String(value))}
                />
              </div>
            )}
          </div>
        </div>
      </div>

      {result && (
        <div className="pt-8">
          <Section title="Side by side">
            <div className="max-w-3xl">
              <ComparisonTable rows={result.comparison} />
            </div>
          </Section>
          <Section title="How each factor counts" intro="The cost ratio is measured against a limit, and the other factors move that limit.">
            <div className="max-w-3xl">
              <FactorList factors={result.factors} />
            </div>
          </Section>
          <Section title="E-waste">
            {result.potential_waste_avoided_kg > 0 ? (
              <p className="max-w-3xl">
                If you repair it and keep using it, about {result.potential_waste_avoided_kg} kg of electronics stays in
                use. This is potential, not a result yet. <span className="text-muted">{result.waste_basis}</span>
              </p>
            ) : (
              <p className="max-w-3xl">
                If you replace it, take the old device to a collection point for electronics. Never put it in household
                waste.
              </p>
            )}
          </Section>
          {result.uncertainties.length > 0 && (
            <Section title="What is still uncertain">
              <Bullets items={result.uncertainties} />
            </Section>
          )}
          <div className="space-y-4 pt-2">
            <ErrorNotice error={save.error ?? report.error} />
            {savedForm === form && <Notice tone="success">Saved. Reports for this check will include it.</Notice>}
            <div className="flex flex-wrap gap-3">
              <Button pending={report.pending} disabled={save.pending} onClick={() => report.run()}>
                {savedForm === form ? "Create a report" : "Save and create a report"}
              </Button>
              {savedForm !== form && (
                <Button variant="secondary" pending={save.pending} disabled={report.pending} onClick={() => save.run()}>
                  Save only
                </Button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export default function AssessmentPage() {
  const { sessionId = "" } = useParams();
  const data = useResource(async () => {
    const [session, saved] = await Promise.all([api.session(sessionId), api.latestAssessment(sessionId)]);
    return { session, saved };
  }, sessionId);
  if (data.data?.session.status === "in_progress") return <Navigate to={`/app/sessions/${sessionId}`} replace />;
  return (
    <Page
      title="Repair or replace?"
      intro={data.data?.session.device.name}
      back={{ to: `/app/sessions/${sessionId}/results`, label: "Back to the results" }}
    >
      <Load resource={data} what="the assessment">
        {({ session, saved }) => <Assess session={session} saved={saved} />}
      </Load>
    </Page>
  );
}
