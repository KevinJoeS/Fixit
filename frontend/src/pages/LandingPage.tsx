import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { type Callout, LaptopDiagram } from "@/components/diagram/LaptopDiagram";
import { ComparisonTable } from "@/components/AssessmentView";
import { FaultList } from "@/components/FaultList";
import { ButtonLink } from "@/components/ui/Button";
import { useTitle } from "@/components/ui/Page";
import { Wordmark } from "@/components/Wordmark";
import example from "@/content/example.json";
import type { AssessmentResult, Fault, Question, Session } from "@/types/api";
import { OUTCOME } from "@/utils/labels";

const PARTS: Callout[] = [
  { part: "display", text: "Display" },
  { part: "hinges", text: "Hinges" },
  { part: "keyboard", text: "Keyboard" },
  { part: "cooling", text: "Cooling fan" },
  { part: "storage", text: "Storage" },
  { part: "memory", text: "Memory" },
  { part: "ports", text: "Ports" },
  { part: "battery", text: "Battery" },
  { part: "speakers", text: "Speakers" },
  { part: "casing", text: "Casing" },
  { part: "charger", text: "Charger" },
];

interface Example {
  problem: Session["problem"];
  screen: Question;
  question: Question;
  faults: Fault[];
  assessment: AssessmentResult;
}

/** A check that really ran. A backend test fails when the rules no longer return this. */
const EXAMPLE = example as Example;
const SHOWN_FAULTS = ["charger_fault", "power_circuit_fault", "outlet_problem"];
const SHOWN_HAZARDS = ["swollen_battery", "burning_smell", "smoke", "sparks", "liquid_damage", "none"];

const LIMITS = [
  {
    title: "Tell you to open the device",
    text: "Every step stays on the outside. Anything behind a screw goes to a technician, with the questions to ask.",
  },
  {
    title: "Put a percentage on a guess",
    text: "A cause is supported, possible, less likely or ruled out, and you can read why.",
  },
  {
    title: "Carry on past a danger sign",
    text: "A swollen battery, smoke, sparks or liquid ends the check at once. No AI model can overrule that.",
  },
  {
    title: "Make up a price",
    text: "You enter the quotes you have. FixIt shows at what price its recommendation would change.",
  },
];

function Step({ title, text, children }: { title: string; text: string; children: ReactNode }) {
  return (
    <li className="grid gap-x-12 gap-y-5 border-t border-line py-10 [counter-increment:step] lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="flex gap-4">
        <span
          aria-hidden
          className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-ink font-bold text-white before:content-[counter(step)]"
        />
        <div>
          <h3 className="text-2xl font-bold">{title}</h3>
          <p className="mt-2 max-w-md text-lg text-muted">{text}</p>
        </div>
      </div>
      <div className="min-w-0">{children}</div>
    </li>
  );
}

function Options({ options, chosen }: { options: Question["options"]; chosen?: string }) {
  return (
    <ul className="mt-4 grid gap-2 sm:grid-cols-2">
      {options.map((option) => (
        <li
          key={option.value}
          className={`flex items-center justify-between gap-3 rounded-control border px-4 py-2.5 ${option.value === chosen ? "border-accent bg-accent-soft font-semibold" : "border-line bg-surface text-muted"}`}
        >
          {option.label}
          {option.value === chosen && <Check aria-label="Chosen" className="size-5 shrink-0 text-accent" />}
        </li>
      ))}
    </ul>
  );
}

export default function LandingPage() {
  useTitle("How FixIt works");
  return (
    <>
      <div className="on-dark overflow-x-clip bg-accent-deep text-white">
        <header className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-4 sm:px-8">
          <Wordmark dark />
          <nav aria-label="Main" className="flex items-center gap-2 sm:gap-6">
            <a href="#how" className="hidden min-h-11 items-center hover:underline sm:flex">
              How it works
            </a>
            <a href="#e-waste" className="hidden min-h-11 items-center hover:underline sm:flex">
              E-waste
            </a>
            <ButtonLink to="/app" variant="light">
              Open FixIt
            </ButtonLink>
          </nav>
        </header>
        <div className="mx-auto grid max-w-7xl items-center gap-x-6 gap-y-10 px-4 pt-8 pb-14 sm:px-8 lg:grid-cols-[minmax(0,10fr)_minmax(0,12fr)] lg:pt-4 lg:pb-16">
          <div>
            <h1 className="text-[clamp(2.6rem,6.2vw,4.6rem)] leading-[1.02] font-extrabold tracking-[-0.02em]">
              Find out what's wrong before you replace it.
            </h1>
            <p className="mt-6 max-w-xl text-xl leading-relaxed text-accent-soft">
              FixIt asks about the fault, weighs every answer as evidence, and helps you compare a repair with a new
              device. You can see its reasons at every step.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <ButtonLink to="/app" variant="light" className="px-6 text-lg">
                Open FixIt
              </ButtonLink>
              <a
                href="#how"
                className="inline-flex min-h-11 items-center rounded-control border border-white/50 px-6 text-lg font-semibold hover:bg-white/10"
              >
                See an example
              </a>
            </div>
            <p className="mt-5 text-accent-soft">For laptops today. Phones and other devices are planned.</p>
          </div>
          <LaptopDiagram
            dark
            naming="names"
            callouts={PARTS}
            title="A laptop drawn as separate layers, with its display, hinges, keyboard, fan, storage, memory, ports, battery, speakers, casing and charger named"
            className="hidden w-full md:block"
          />
          <LaptopDiagram dark title="A laptop drawn as separate layers" className="mx-auto w-full max-w-sm md:hidden" />
        </div>
      </div>

      <main>
        <section className="mx-auto grid max-w-7xl gap-x-12 gap-y-4 px-4 py-16 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <h2 className="text-3xl font-bold sm:text-4xl">The same symptom can be a small repair or a big one.</h2>
          <p className="max-w-2xl text-xl leading-relaxed">
            A laptop that won't charge may need a new charger, or a new main board. If you can't tell which, buying a
            new laptop can feel like the safe choice. FixIt narrows it down first, so you know what to ask for and
            whether a repair is worth the money.
          </p>
        </section>

        <section id="how" className="mx-auto max-w-7xl px-4 pb-10 sm:px-8">
          <h2 className="text-3xl font-bold sm:text-4xl">How a check works</h2>
          <p className="mt-2 max-w-2xl pb-8 text-lg text-muted">An example, from the first sentence to the decision. The questions, evidence and advice come from a check that really ran.</p>
          <ol className="[counter-reset:step]">
            <Step
              title="Say what happens"
              text="Use your own words. FixIt shows which problem it recognised, and you can correct it. Photos of visible damage help too."
            >
              <blockquote className="border-l-4 border-accent pl-5 text-2xl font-semibold">
                “{EXAMPLE.problem.description}”
              </blockquote>
              <p className="mt-3 pl-6 text-muted">Recognised as: {EXAMPLE.problem.title}</p>
            </Step>
            <Step
              title="Rule out danger"
              text="Every check begins with the same safety question. If something is dangerous, the check ends and tells you what to do."
            >
              <p className="text-xl font-bold">{EXAMPLE.screen.text}</p>
              <Options
                options={EXAMPLE.screen.options.filter((option) => SHOWN_HAZARDS.includes(option.value))}
                chosen="none"
              />
            </Step>
            <Step
              title="Answer a few questions"
              text="Each question is chosen because it helps tell the remaining causes apart. If you can't test something, you can say so."
            >
              <p className="text-xl font-bold">{EXAMPLE.question.text}</p>
              <Options options={EXAMPLE.question.options} chosen={EXAMPLE.question.values[0]} />
            </Step>
            <Step
              title="Read the evidence"
              text="Every possible cause has a status, with what speaks for it and against it. You can go back and change any answer."
            >
              <FaultList faults={EXAMPLE.faults.filter((fault) => SHOWN_FAULTS.includes(fault.key))} />
              <p className="mt-3 text-muted">Three of the {EXAMPLE.faults.length} causes this check looked at.</p>
            </Step>
            <Step
              title="Compare the two options"
              text="Enter a repair quote and the price of a comparable device. Cost counts, and so do age, parts, warranty and how well the device still suits you."
            >
              <p className="mb-3 text-xl font-bold text-accent">{OUTCOME[EXAMPLE.assessment.outcome]}</p>
              <ComparisonTable rows={EXAMPLE.assessment.comparison} />
              <p className="mt-3 text-muted">The prices are made up for this example.</p>
            </Step>
          </ol>
        </section>

        <section className="border-y border-line bg-surface">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-8">
            <h2 className="text-3xl font-bold sm:text-4xl">What FixIt will not do</h2>
            <dl className="mt-8 grid gap-x-12 gap-y-8 sm:grid-cols-2">
              {LIMITS.map((limit) => (
                <div key={limit.title}>
                  <dt className="text-xl font-bold">{limit.title}</dt>
                  <dd className="mt-1 max-w-lg text-lg text-muted">{limit.text}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section
          id="e-waste"
          className="mx-auto grid max-w-7xl gap-x-12 gap-y-6 px-4 py-16 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]"
        >
          <h2 className="text-3xl font-bold sm:text-4xl">Repaired and still in use. Only then does it count.</h2>
          <div className="max-w-2xl space-y-6 text-xl leading-relaxed">
            <p>
              Every device that stays in use a few years longer is one that isn't thrown away yet, and often one that
              doesn't have to be bought.
            </p>
            <p>
              A recommendation alone saves nothing. FixIt adds a device to your e-waste total after you confirm that it
              was repaired and is still in use. Until then it is listed as potential.
            </p>
            <ButtonLink to="/app" className="px-6 text-lg">
              Open FixIt
            </ButtonLink>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-6 sm:px-8">
          <Wordmark />
          <p className="max-w-xl text-sm text-muted">
            FixIt gives an AI-assisted preliminary assessment. It is not a certified technician's diagnosis.
          </p>
        </div>
      </footer>
    </>
  );
}
