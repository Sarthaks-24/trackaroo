import type { BookingStatus, EscalationReason, Intent, LeadInterest, Mood, Urgency } from "../types";

export const INTENT: Record<Intent, string> = {
  service_booking: "Book a service",
  reschedule: "Change booking",
  cancel: "Cancel booking",
  pickup_drop: "Pick up the car",
  complaint: "Complaint",
  insurance_renewal: "Renew insurance",
  payment_query: "Bill question",
  status_query: "Asking about the car",
  other: "Other",
};

export const URGENCY: Record<Urgency, string> = { high: "Today", medium: "This week", low: "No rush" };
export const MOOD: Record<Mood, string> = { positive: "Happy", neutral: "Calm", frustrated: "Annoyed", angry: "Angry" };
export const ESCALATION: Record<EscalationReason, string> = {
  legal_threat: "Legal threat",
  safety_risk: "Car unsafe",
  angry: "Very angry",
  none: "",
};
export const BOOKING: Record<BookingStatus, string> = {
  booked: "Slot booked",
  awaiting_customer: "Waiting for customer to pick a slot",
  not_needed: "No slot needed",
};
export const LEAD: Record<LeadInterest, string> = {
  new_car: "Wants a new car",
  exchange: "Wants to exchange the car",
  accessories: "Wants accessories",
  extended_warranty: "Wants extended warranty",
  none: "",
};
export const PROBLEM: Record<string, string> = {
  periodic_service: "Regular service",
  brakes: "Brakes",
  ac: "Air conditioner",
  engine: "Engine",
  electrical: "Electrical",
  battery: "Battery",
  tyres: "Tyres",
  body_paint: "Body and paint",
  noise_vibration: "Noise or shaking",
  other: "Other problem",
  none: "",
};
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

export function slotText(date: string | null | undefined, window: string | null | undefined): string {
  if (!date) return "";
  const d = new Date(`${date}T12:00:00+05:30`).toLocaleDateString("en-IN", {
    weekday: "short", day: "numeric", month: "short", timeZone: IST,
  });
  return window ? `${d}, ${window}` : `${d}, time not chosen yet`;
}
