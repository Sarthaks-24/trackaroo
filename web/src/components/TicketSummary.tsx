import type { ReactNode } from "react";
import type { TraceRecord } from "../types";
import { BOOKING, ESCALATION, INTENT, LEAD, MOOD, PROBLEM, URGENCY, slotText } from "../lib/labels";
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
  const t = record.ticket;
  const phone = customerPhone(record);
  const car = [t.vehicle.model, t.vehicle.reg_number].filter(Boolean).join(", ");
  const problem = PROBLEM[t.issue_category];
  return (
    <dl className="m-0">
      {t.escalation.escalate && (
        <Row label="Warning">
          <span className="text-danger">{ESCALATION[t.escalation.reason]}</span>
        </Row>
      )}
      <Row label="They want">{INTENT[t.intent]}</Row>
      {problem && <Row label="Problem">{problem}</Row>}
      <Row label="How soon">{URGENCY[t.urgency]}</Row>
      <Row label="Mood">{MOOD[t.mood]}</Row>
      <Row label="Slot">
        {BOOKING[t.booking.status]}
        {t.requested_slot && (
          <span className="block font-normal text-ink-2">
            Asked for {slotText(t.requested_slot.date, t.requested_slot.window)}
          </span>
        )}
      </Row>
      <Row label="Car">{car || <span className="font-normal text-ink-2">Not clear yet</span>}</Row>
      <Row label="Customer">
        {phone ?? "Unknown number"}
        {!t.customer_id && <span className="block font-normal text-ink-2">Not in our records yet</span>}
      </Row>
      {t.sales_lead.is_lead && t.sales_lead.interest !== "none" && <Row label="Sales">{LEAD[t.sales_lead.interest]}</Row>}
      {t.injection_detected && (
        <Row label="Note">
          <span className="font-normal">This message tried to give the system orders. They were ignored.</span>
        </Row>
      )}
    </dl>
  );
}
