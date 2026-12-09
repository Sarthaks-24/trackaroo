import type { TraceRecord } from "../types";
import { translate, type T } from "./i18n";
import { ESCALATION, LEAD, label, slotText } from "./labels";
import type { StringId } from "./strings";

export type Group = "now" | "waiting" | "done";
export type Action = "manager" | "call" | "sales" | "confirm" | "done";

export interface Progress {
  done?: StringId;
  called?: boolean;
}

export const GROUPS: { id: Group; title: StringId; empty: StringId }[] = [
  { id: "now", title: "group.now.title", empty: "group.now.empty" },
  { id: "waiting", title: "group.waiting.title", empty: "group.waiting.empty" },
  { id: "done", title: "group.done.title", empty: "group.done.empty" },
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

export const BUTTON: Record<Action, StringId> = {
  manager: "button.manager",
  call: "button.call",
  sales: "button.sales",
  confirm: "button.confirm",
  done: "button.done",
};

export const DONE_NOTE: Record<Action, StringId> = {
  manager: "note.manager",
  call: "note.call",
  sales: "note.sales",
  confirm: "note.confirm",
  done: "note.done",
};

export function sentenceFor(r: TraceRecord, t: T = (id, vars) => translate("en", id, vars)): string {
  const tk = r.ticket;
  switch (actionFor(r)) {
    case "manager":
      return t(`next.manager.${tk.escalation.reason}`);
    case "call":
      return t("next.call");
    case "sales":
      return t("next.sales", { lead: label(t, LEAD[tk.sales_lead.interest]) });
    case "confirm": {
      const s = tk.requested_slot;
      return s ? t("next.confirmSlot", { slot: slotText(t, s.date, s.window) }) : t("next.confirm");
    }
    default:
      return t("next.done");
  }
}

export function escalationLabel(r: TraceRecord, t: T): string {
  return label(t, ESCALATION[r.ticket.escalation.reason]);
}

export interface FreeSlot {
  date: string;
  window: string;
}

/** Slots the availability step reported as free, if the agent included them. */
export function nearbySlots(r: TraceRecord, t: T): { asked: string; free: FreeSlot[] } | null {
  const step = r.steps.find((s) => s.name === "slot_availability");
  const d = step?.detail as { date?: string; window?: string | null; free?: FreeSlot[] } | undefined;
  if (!d || typeof d !== "object") {
    const q = r.ticket.requested_slot;
    return q ? { asked: slotText(t, q.date, q.window), free: [] } : null;
  }
  const asked = slotText(t, d.date ?? r.ticket.requested_slot?.date, d.window ?? r.ticket.requested_slot?.window ?? null);
  return { asked, free: Array.isArray(d.free) ? d.free : [] };
}
