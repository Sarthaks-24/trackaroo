import type { Evidence, TraceRecord } from "../types";
import { ESCALATION, INTENT, LEAD, MOOD, PROBLEM } from "./labels";

export function findingLabel(r: TraceRecord, e: Evidence): string {
  const t = r.ticket;
  switch (e.field) {
    case "escalation":
      return ESCALATION[t.escalation.reason] || "Needs a manager";
    case "intent":
      return `They want: ${INTENT[t.intent]}`;
    case "requested_slot":
      return "The slot they asked for";
    case "vehicle":
      return "The car";
    case "mood":
      return `Mood: ${MOOD[t.mood]}`;
    case "sales_lead":
      return LEAD[t.sales_lead.interest] || "Sales interest";
    case "injection":
      return "Hidden order, ignored";
    case "issue_category":
      return `Problem: ${PROBLEM[t.issue_category] || "Other problem"}`;
    default:
      return "Used for this ticket";
  }
}

export function customerPhone(r: TraceRecord): string | null {
  return r.thread.messages.find((m) => m.sender === "customer" && m.phone)?.phone ?? null;
}
