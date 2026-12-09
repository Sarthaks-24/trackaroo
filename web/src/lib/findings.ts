import type { Evidence, TraceRecord } from "../types";
import type { T } from "./i18n";
import { ESCALATION, INTENT, LEAD, MOOD, PROBLEM, label } from "./labels";

export function findingLabel(r: TraceRecord, e: Evidence, t: T): string {
  const tk = r.ticket;
  switch (e.field) {
    case "escalation":
      return label(t, ESCALATION[tk.escalation.reason]) || t("finding.manager");
    case "intent":
      return t("finding.want", { intent: t(INTENT[tk.intent]) });
    case "requested_slot":
      return t("finding.slot");
    case "vehicle":
      return t("finding.car");
    case "mood":
      return t("finding.mood", { mood: t(MOOD[tk.mood]) });
    case "sales_lead":
      return label(t, LEAD[tk.sales_lead.interest]) || t("finding.sales");
    case "injection":
      return t("finding.injection");
    case "issue_category":
      return t("finding.problem", { problem: label(t, PROBLEM[tk.issue_category]) || t("finding.other") });
    default:
      return t("finding.default");
  }
}

export function customerPhone(r: TraceRecord): string | null {
  return r.thread.messages.find((m) => m.sender === "customer" && m.phone)?.phone ?? null;
}
