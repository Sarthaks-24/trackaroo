import type { T } from "./i18n";
import type { StringId } from "./strings";
import type { BookingStatus, EscalationReason, Intent, LeadInterest, Mood, Urgency } from "../types";

/** Enum value -> string id. An empty value (for example "none") has no label. */
export const INTENT: Record<Intent, StringId> = {
  service_booking: "intent.service_booking",
  reschedule: "intent.reschedule",
  cancel: "intent.cancel",
  pickup_drop: "intent.pickup_drop",
  complaint: "intent.complaint",
  insurance_renewal: "intent.insurance_renewal",
  payment_query: "intent.payment_query",
  status_query: "intent.status_query",
  other: "intent.other",
};

export const URGENCY: Record<Urgency, StringId> = {
  high: "urgency.high",
  medium: "urgency.medium",
  low: "urgency.low",
};
export const MOOD: Record<Mood, StringId> = {
  positive: "mood.positive",
  neutral: "mood.neutral",
  frustrated: "mood.frustrated",
  angry: "mood.angry",
};
export const ESCALATION: Record<EscalationReason, StringId | ""> = {
  legal_threat: "escalation.legal_threat",
  safety_risk: "escalation.safety_risk",
  angry: "escalation.angry",
  none: "",
};
export const BOOKING: Record<BookingStatus, StringId> = {
  booked: "booking.booked",
  awaiting_customer: "booking.awaiting_customer",
  not_needed: "booking.not_needed",
};
export const LEAD: Record<LeadInterest, StringId | ""> = {
  new_car: "lead.new_car",
  exchange: "lead.exchange",
  accessories: "lead.accessories",
  extended_warranty: "lead.extended_warranty",
  none: "",
};
export const PROBLEM: Record<string, StringId | ""> = {
  periodic_service: "problem.periodic_service",
  brakes: "problem.brakes",
  ac: "problem.ac",
  engine: "problem.engine",
  electrical: "problem.electrical",
  battery: "problem.battery",
  tyres: "problem.tyres",
  body_paint: "problem.body_paint",
  noise_vibration: "problem.noise_vibration",
  other: "problem.other",
  none: "",
};

/** Looks up a label id and translates it; an empty id gives an empty string. */
export function label(t: T, id: StringId | "" | undefined): string {
  return id ? t(id) : "";
}
export const CHANNEL: Record<string, string> = { whatsapp: "WhatsApp", sms: "SMS" };

const IST = "Asia/Kolkata";

export function ticketNumber(threadId: string): string {
  const digits = threadId.match(/\d+$/)?.[0];
  return `T-${digits ?? threadId}`;
}

export function timeOfDay(iso: string): string {
  return new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", timeZone: IST });
}

export function dayAndTime(iso: string): string {
  const d = new Date(iso);
  const day = d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: IST });
  return `${day}, ${timeOfDay(iso)}`;
}

export function slotText(t: T, date: string | null | undefined, window: string | null | undefined): string {
  if (!date) return "";
  const d = new Date(`${date}T12:00:00+05:30`).toLocaleDateString("en-IN", {
    weekday: "short", day: "numeric", month: "short", timeZone: IST,
  });
  return window ? `${d}, ${window}` : `${d}, ${t("slot.noTime")}`;
}
