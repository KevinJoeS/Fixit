/** Made-up data for tests, in the exact shape of the API. */
import type { Alert, AssessmentResult, Category, Device, Evidence, Fault, Profile, Question } from "@/types/api";

export const profile = (values: Partial<Profile> = {}): Profile => ({
  name: "Test Person",
  currency: "USD",
  ...values,
});

export const alert = (values: Partial<Alert> = {}): Alert => ({
  id: "alert-1",
  created_at: "2026-01-05T10:00:00Z",
  device_id: "device-1",
  session_id: null,
  condition_key: "swollen_battery",
  severity: "critical",
  source: "answer",
  title: "Possible swollen battery",
  message: "Stop using the laptop.",
  actions: ["Unplug the charger.", "Take it to a technician."],
  trigger: "Swelling, or a bulging case or trackpad",
  resolved_at: null,
  resolution: null,
  ...values,
});

export const evidence = (statement: string, values: Partial<Evidence> = {}): Evidence => ({
  direction: "supports",
  strength: 2,
  statement,
  source: "answer",
  ...values,
});

export const fault = (values: Partial<Fault> = {}): Fault => ({
  key: "charger_fault",
  name: "Faulty charger",
  part: "charger",
  status: "possible",
  explains_problem: true,
  evidence: [],
  uncertainties: [],
  next_steps: [],
  repair: "Replace the charger.",
  cost: "part",
  ...values,
});

export const question = (values: Partial<Question> = {}): Question => ({
  key: "charging_light",
  text: "Does the charging light come on?",
  help: null,
  kind: "single",
  options: [
    { value: "yes", label: "Yes" },
    { value: "no", label: "No" },
  ],
  reason: null,
  values: [],
  answer: null,
  source: null,
  quote: null,
  ...values,
});

export const device = (values: Partial<Device> = {}): Device =>
  ({
    id: "device-1",
    name: "Acme Book 14",
    category: "laptop",
    category_name: "Laptop",
    age_years: 4,
    open_alerts: [],
    usage_history: [],
    ...values,
  }) as Device;

export const views: Category["image_views"] = [
  { key: "front", label: "Front", guidance: "The closed lid." },
  { key: "screen", label: "Screen", guidance: "The screen, switched on." },
];

export const result = (values: Partial<AssessmentResult> = {}): AssessmentResult => ({
  outcome: "repair_recommended",
  headline: "Repair recommended",
  reasons: ["The repair costs 10% of a comparable replacement."],
  cost_ratio: 10,
  factors: [],
  comparison: [],
  switch_point: { amount: 500, ratio: 50 },
  uncertainties: [],
  needs_verification: false,
  repair_options: [],
  potential_waste_avoided_kg: 2,
  waste_basis: "An assumed weight.",
  currency: "USD",
  ...values,
});
