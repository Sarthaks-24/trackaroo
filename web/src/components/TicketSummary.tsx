import type { ReactNode } from "react";
import type { TraceRecord } from "../types";
import { useLang } from "../lib/i18n";
import { BOOKING, ESCALATION, INTENT, LEAD, MOOD, PROBLEM, URGENCY, label, slotText } from "../lib/labels";
import { customerPhone } from "../lib/findings";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[7.5rem_1fr] gap-x-4 border-t border-line py-2 first:border-t-0">
      <dt className="text-ink-2">{label}</dt>
      <dd className="m-0 font-semibold">{children}</dd>
    </div>
  );
}

export function TicketSummary({ record }: { record: TraceRecord }) {
  const { t: tr } = useLang();
  const t = record.ticket;
  const phone = customerPhone(record);
  const car = [t.vehicle.model, t.vehicle.reg_number].filter(Boolean).join(", ");
  const problem = label(tr, PROBLEM[t.issue_category]);
  return (
    <dl className="m-0">
      {t.escalation.escalate && (
        <Row label={tr("row.warning")}>
          <span className="text-danger">{label(tr, ESCALATION[t.escalation.reason])}</span>
        </Row>
      )}
      <Row label={tr("row.want")}>{tr(INTENT[t.intent])}</Row>
      {problem && <Row label={tr("row.problem")}>{problem}</Row>}
      <Row label={tr("row.urgency")}>{tr(URGENCY[t.urgency])}</Row>
      <Row label={tr("row.mood")}>{tr(MOOD[t.mood])}</Row>
      <Row label={tr("row.slot")}>
        {tr(BOOKING[t.booking.status])}
        {t.requested_slot && (
          <span className="block font-normal text-ink-2">
            {tr("row.askedFor", { slot: slotText(tr, t.requested_slot.date, t.requested_slot.window) })}
          </span>
        )}
      </Row>
      <Row label={tr("row.car")}>{car || <span className="font-normal text-ink-2">{tr("row.carUnclear")}</span>}</Row>
      <Row label={tr("row.customer")}>
        {phone ?? tr("row.phoneUnknown")}
        {!t.customer_id && <span className="block font-normal text-ink-2">{tr("row.notInRecords")}</span>}
      </Row>
      {t.sales_lead.is_lead && t.sales_lead.interest !== "none" && <Row label={tr("row.sales")}>{label(tr, LEAD[t.sales_lead.interest])}</Row>}
      {t.injection_detected && (
        <Row label={tr("row.note")}>
          <span className="font-normal">{tr("row.injection")}</span>
        </Row>
      )}
    </dl>
  );
}
