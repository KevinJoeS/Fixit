import type { Device, DeviceState, FaultStatus, Outcome, SessionSummary, UsageEvent } from "@/types/api";

export const FAULT_STATUS: Record<FaultStatus, { label: string; meaning: string }> = {
  supported: { label: "Supported", meaning: "The evidence points to this." },
  professional_inspection: {
    label: "Requires professional inspection",
    meaning: "The evidence points here, but only an inspection inside the device can confirm it.",
  },
  possible: { label: "Possible", meaning: "Some evidence points here, but not enough to say more." },
  unknown: { label: "Unknown", meaning: "There is no evidence either way." },
  less_likely: { label: "Less likely", meaning: "More speaks against this than for it." },
  ruled_out: { label: "Ruled out", meaning: "The evidence excludes this." },
};

const ANSWER_SOURCE: Record<string, string> = {
  description: "Taken from your description",
  device: "Taken from the device details",
};

/** Says where an answer comes from, unless the user gave it directly. */
export const answerSource = (source: string | null) => (source ? ANSWER_SOURCE[source] : undefined);

export const FINDING_REVIEW = {
  confirmed: "you confirmed it",
  rejected: "you rejected it",
  open: "possible, nobody has confirmed it",
};

export const OUTCOME: Record<Outcome, string> = {
  repair_recommended: "Repair recommended",
  professional_inspection_required: "Professional inspection required",
  replacement_may_be_more_economical: "Replacement may be more economical",
};

export const SESSION_STATUS: Record<SessionSummary["status"], string> = {
  in_progress: "In progress",
  completed: "Finished",
  safety_stopped: "Stopped for safety",
};

export const CONDITION: Record<Device["condition"], string> = {
  like_new: "Like new",
  good: "Good",
  worn: "Worn",
  damaged: "Damaged",
};

export const WARRANTY: Record<Device["warranty_status"], string> = {
  active: "Active",
  expired: "Expired",
  none: "None",
  unknown: "Not sure",
};

export const USAGE_EVENT: Record<UsageEvent, string> = {
  repaired: "Repaired",
  in_use: "Confirmed in use",
  replaced: "Replaced",
  recycled: "Recycled",
};

export const DEVICE_STATE: Record<DeviceState, string> = {
  not_assessed: "Not assessed yet",
  assessed: "Assessed, no repair recorded",
  repaired: "Repaired, use not confirmed",
  kept_in_use: "Repaired and in use",
  replaced: "Replaced",
  recycled: "Recycled",
};

export const CURRENCIES: Record<string, string> = {
  AED: "UAE dirham",
  AUD: "Australian dollar",
  BDT: "Bangladeshi taka",
  BRL: "Brazilian real",
  CAD: "Canadian dollar",
  CHF: "Swiss franc",
  CNY: "Chinese yuan",
  EUR: "Euro",
  GBP: "British pound",
  IDR: "Indonesian rupiah",
  INR: "Indian rupee",
  JPY: "Japanese yen",
  KES: "Kenyan shilling",
  LKR: "Sri Lankan rupee",
  MXN: "Mexican peso",
  MYR: "Malaysian ringgit",
  NGN: "Nigerian naira",
  NPR: "Nepalese rupee",
  NZD: "New Zealand dollar",
  PHP: "Philippine peso",
  PKR: "Pakistani rupee",
  SAR: "Saudi riyal",
  SEK: "Swedish krona",
  SGD: "Singapore dollar",
  THB: "Thai baht",
  USD: "US dollar",
  VND: "Vietnamese dong",
  ZAR: "South African rand",
};
