import type {
  Assessment,
  AssessmentInput,
  AssessmentResult,
  Capabilities,
  Category,
  DashboardSummary,
  Device,
  DeviceImage,
  DeviceInput,
  Explanation,
  Impact,
  Profile,
  Report,
  ReportSummary,
  Results,
  Session,
  SessionSummary,
  UsageEventInput,
} from "@/types/api";
import { http } from "./http";

async function get<T>(path: string, params?: Record<string, string>): Promise<T> {
  return (await http.get<T>(path, { params })).data;
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  return (await http.post<T>(path, body)).data;
}

export interface PhotoUpload {
  file: File;
  view: string;
}

export const api = {
  // System
  capabilities: () => get<Capabilities>("/capabilities"),
  categories: () => get<Category[]>("/device-categories"),

  // Profile
  profile: () => get<Profile>("/profile"),
  updateProfile: async (name: string, currency: string) =>
    (await http.put<Profile>("/profile", { name, currency })).data,

  // Devices
  devices: () => get<Device[]>("/devices"),
  device: (id: string) => get<Device>(`/devices/${id}`),
  createDevice: (input: DeviceInput) => post<Device>("/devices", input),
  updateDevice: async (id: string, input: DeviceInput) => (await http.put<Device>(`/devices/${id}`, input)).data,
  deleteDevice: async (id: string) => void (await http.delete(`/devices/${id}`)),
  addUsageEvent: (id: string, event: UsageEventInput) => post<Device>(`/devices/${id}/usage`, event),
  undoUsageEvent: async (id: string) => (await http.delete<Device>(`/devices/${id}/usage/latest`)).data,
  resolveAlert: (id: string, reason: "inspected" | "mistake") =>
    post<void>(`/safety-alerts/${id}/resolve`, { reason }),

  // Photos
  deviceImages: (deviceId: string) => get<DeviceImage[]>(`/devices/${deviceId}/images`),
  uploadImages: (deviceId: string, photos: PhotoUpload[], sessionId?: string) => {
    const form = new FormData();
    for (const { file, view } of photos) {
      form.append("files", file);
      form.append("views", view);
    }
    if (sessionId) form.append("session_id", sessionId);
    return post<DeviceImage[]>(`/devices/${deviceId}/images`, form);
  },
  analyseImage: (id: string) => post<DeviceImage>(`/images/${id}/analyze`),
  reviewFinding: (imageId: string, finding_id: string, review: "confirmed" | "rejected") =>
    post<DeviceImage>(`/images/${imageId}/review`, { finding_id, review }),
  deleteImage: async (id: string) => void (await http.delete(`/images/${id}`)),
  imageFile: async (id: string) => (await http.get<Blob>(`/images/${id}/file`, { responseType: "blob" })).data,

  // Diagnosis
  sessions: (deviceId?: string) => get<SessionSummary[]>("/diagnosis", deviceId ? { device_id: deviceId } : undefined),
  /** `allow_online`: the user agreed that this description may go to an online language model. */
  startSession: (device_id: string, description: string, image_ids: string[], allow_online: boolean) =>
    post<Session>("/diagnosis/start", { device_id, description, image_ids, allow_online }),
  session: (id: string) => get<Session>(`/diagnosis/${id}`),
  answer: (id: string, question_key: string, values: string[]) =>
    post<Session>(`/diagnosis/${id}/answer`, { question_key, values }),
  explain: (id: string, message: string) => post<Explanation>(`/diagnosis/${id}/explain`, { message }),
  finishSession: (id: string) => post<Session>(`/diagnosis/${id}/finish`),
  results: (id: string) => get<Results>(`/diagnosis/${id}/results`),

  // Repair or replace
  latestAssessment: (sessionId: string) => get<Assessment | null>(`/diagnosis/${sessionId}/assessment`),
  previewAssessment: (input: AssessmentInput) => post<AssessmentResult>("/repair-assessment/preview", input),
  saveAssessment: (input: AssessmentInput) => post<Assessment>("/repair-assessment", input),

  // Reports
  reports: () => get<ReportSummary[]>("/reports"),
  report: (id: string) => get<Report>(`/reports/${id}`),
  createReport: (session_id: string) => post<Report>("/reports/generate", { session_id }),
  reportFile: (id: string) => http.get<Blob>(`/reports/${id}/download`, { responseType: "blob" }),

  // Dashboard
  summary: () => get<DashboardSummary>("/dashboard/summary"),
  impact: () => get<Impact>("/dashboard/impact"),
};
