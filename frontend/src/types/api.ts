/** Friendly names for the generated API types. Regenerate schema.ts with `npm run types`. */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Profile = Schemas["ProfileOut"];
export type Category = Schemas["CategoryOut"];
export type SpecField = Schemas["SpecField"];
export type DeviceInput = Schemas["DeviceIn"];
export type Device = Schemas["DeviceOut"];
export type UsageEventInput = Schemas["UsageEventIn"];
export type UsageEvent = Schemas["UsageEventOut"]["event"];
export type Alert = Schemas["AlertOut"];
export type DeviceImage = Schemas["ImageOut"];
export type Analysis = Schemas["AnalysisOut"];
export type Finding = Schemas["FindingOut"];
export type Session = Schemas["SessionOut"];
export type SessionSummary = Schemas["SessionSummary"];
export type Question = Schemas["QuestionOut"];
export type Fault = Schemas["FaultOut"];
export type FaultStatus = Fault["status"];
export type Evidence = Schemas["EvidenceOut"];
export type Explanation = Schemas["ExplainOut"];
export type Results = Schemas["ResultsOut"];
export type Step = Schemas["StepOut"];
export type AssessmentInput = Schemas["AssessmentIn"];
export type AssessmentResult = Schemas["AssessmentResult"];
export type Assessment = Schemas["AssessmentOut"];
export type Outcome = AssessmentResult["outcome"];
export type ReportSummary = Schemas["ReportSummary"];
export type Report = Schemas["ReportOut"];
export type DashboardSummary = Schemas["DashboardSummary"];
export type Impact = Schemas["ImpactOut"];
export type DeviceState = Schemas["DeviceImpact"]["state"];
export type Capabilities = Schemas["Capabilities"];
