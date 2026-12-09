import type { TraceRecord } from "../types";
import { ESCALATION, LEAD, slotText } from "./labels";

export type Group = "now" | "waiting" | "done";
export type Action = "manager" | "call" | "sales" | "confirm" | "done";

export interface Progress {
  done?: string;
  called?: boolean;
}

export const GROUPS: { id: Group; title: string; empty: string }[] = [
  { id: "now", title: "Needs you now", empty: "Nothing needs you right now." },
  { id: "waiting", title: "Waiting for customer", empty: "No one is being waited on." },
  { id: "done", title: "Done", empty: "Nothing is done yet." },
];

export function actionFor(r: TraceRecord): Action {
  const t = r.ticket;
  if (t.escalation.escalate) return "manager";
  if (t.booking.status === "awaiting_customer") return "call";
  if (t.sales_lead.is_lead && t.sales_lead.interest !== "none") return "sales";
  if (t.booking.status === "booked") return "confirm";
  return "done";
}

export function groupFor(r: TraceRecord, p: Progress | undefined): Group {
  if (r.handover || p?.done) return "done";
  return actionFor(r) === "call" ? "waiting" : "now";
}

const URGENCY_RANK = { high: 0, medium: 1, low: 2 } as const;

export function byUrgency(a: TraceRecord, b: TraceRecord): number {
  const esc = Number(b.ticket.escalation.escalate) - Number(a.ticket.escalation.escalate);
  if (esc) return esc;
  const u = URGENCY_RANK[a.ticket.urgency] - URGENCY_RANK[b.ticket.urgency];
  if (u) return u;
  return b.received_at.localeCompare(a.received_at);
}

export const BUTTON: Record<Action, string> = {
  manager: "Hand to manager",
  call: "Call customer to pick a slot",
  sales: "Pass to sales",
  confirm: "Mark as confirmed",
  done: "Mark as done",
};

export const DONE_NOTE: Record<Action, string> = {
  manager: "With the manager",
  call: "Customer called",
  sales: "Passed to sales",
  confirm: "Confirmed",
  done: "Marked as done",
};

const WHY_MANAGER = {
  legal_threat: "is talking about legal action",
  safety_risk: "says the car is not safe to drive",
  angry: "is very angry",
  none: "needs a manager",
} as const;

export function sentenceFor(r: TraceRecord): string {
  const t = r.ticket;
  switch (actionFor(r)) {
    case "manager":
      return `This customer ${WHY_MANAGER[t.escalation.reason]}. Hand the ticket to the manager now.`;
    case "call":
      return "The customer has not picked a slot yet. Call them and help them choose one.";
    case "sales":
      return `${LEAD[t.sales_lead.interest]}. Pass this to the sales team.`;
    case "confirm": {
      const s = t.requested_slot;
      return `The slot is booked${s ? ` for ${slotText(s.date, s.window)}` : ""}. Let the customer know it is confirmed.`;
    }
    default:
      return "Nothing more is needed. Mark this as done.";
  }
}

export function escalationLabel(r: TraceRecord): string {
  return ESCALATION[r.ticket.escalation.reason];
}

export interface FreeSlot {
  date: string;
  window: string;
}

/** Slots the availability step reported as free, if the agent included them. */
export function nearbySlots(r: TraceRecord): { asked: string; free: FreeSlot[] } | null {
  const step = r.steps.find((s) => s.name === "slot_availability");
  const d = step?.detail as { date?: string; window?: string | null; free?: FreeSlot[] } | undefined;
  if (!d || typeof d !== "object") {
    const q = r.ticket.requested_slot;
    return q ? { asked: slotText(q.date, q.window), free: [] } : null;
  }
  const asked = slotText(d.date ?? r.ticket.requested_slot?.date, d.window ?? r.ticket.requested_slot?.window ?? null);
  return { asked, free: Array.isArray(d.free) ? d.free : [] };
}
