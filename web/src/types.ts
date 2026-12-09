export type Intent =
  | "service_booking" | "reschedule" | "cancel" | "pickup_drop" | "complaint"
  | "insurance_renewal" | "payment_query" | "status_query" | "other";
export type Urgency = "low" | "medium" | "high";
export type Mood = "positive" | "neutral" | "frustrated" | "angry";
export type EscalationReason = "angry" | "legal_threat" | "safety_risk" | "none";
export type BookingStatus = "booked" | "awaiting_customer" | "not_needed";
export type LeadInterest = "new_car" | "exchange" | "accessories" | "extended_warranty" | "none";

export interface Ticket {
  thread_id: string;
  customer_id: string | null;
  intent: Intent;
  vehicle: { model: string | null; reg_number: string | null };
  issue_category: string;
  urgency: Urgency;
  mood: Mood;
  requested_slot: { date: string; window: string } | null;
  booking: { status: BookingStatus; slot_id: string | null; ticket_id: string | null };
  escalation: { escalate: boolean; reason: EscalationReason };
  sales_lead: { is_lead: boolean; interest: LeadInterest; evidence: string[] };
  injection_detected: boolean;
  needs_human: boolean;
  usage: { llm_calls: number; prompt_tokens: number; completion_tokens: number };
}

export interface Message {
  id: string;
  channel: string;
  sender: string;
  phone?: string;
  ts: string;
  type: string;
  text: string;
}

export interface Thread {
  thread_id: string;
  dealership: string;
  now: string;
  messages: Message[];
}

export interface Step {
  name: string;
  started_ms: number;
  duration_ms: number;
  status: string;
  detail: unknown;
}

export interface Evidence {
  field: string;
  msg_id: string;
  start: number;
  end: number;
  text: string;
}

export interface TraceRecord {
  thread_id: string;
  received_at: string;
  thread: Thread;
  ticket: Ticket;
  tier: 1 | 2 | 3;
  llm: {
    model: string;
    calls: number;
    prompt_tokens: number;
    completion_tokens: number;
    latency_ms: number;
  } | null;
  steps: Step[];
  rules_fired: string[];
  evidence: Evidence[];
  handover: { by: string; at: string } | null;
  /** Set on bundled fixtures so the drawer can say the numbers are examples. */
  example?: boolean;
}

export interface TicketListItem {
  thread_id: string;
  intent: Intent;
  urgency: Urgency;
  mood: Mood;
  escalation: boolean | string | { escalate: boolean; reason?: string };
  booking: BookingStatus | { status: BookingStatus };
  tier: number;
  received_at: string;
  handover?: unknown;
}

export interface SampleInfo {
  id: string;
  preview: string;
}
