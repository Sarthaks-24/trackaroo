import { FIXTURES, FIXTURE_SAMPLES, FIXTURE_START } from "../fixtures";
import type { SampleInfo, TicketListItem, TraceRecord } from "../types";

const TIMEOUT_MS = 4000;

/** Carries a sentence the advisor can read, taken from the server when it sends one. */
export class ApiError extends Error {
  constructor(message: string, readonly friendly?: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(path, { ...init, signal: ctl.signal });
    if (!res.ok) {
      const body = await res.json().catch(() => null);
      const detail = res.status === 429 && typeof body?.detail === "string" ? body.detail : undefined;
      throw new ApiError(`${path} answered ${res.status}`, detail);
    }
    const type = res.headers.get("content-type") ?? "";
    if (!type.includes("json")) throw new Error(`${path} did not answer with data`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export interface Loaded {
  records: TraceRecord[];
  samples: SampleInfo[];
  live: boolean;
}

function toSamples(raw: unknown): SampleInfo[] {
  const list = Array.isArray(raw) ? raw : (raw as { samples?: unknown[] } | null)?.samples ?? [];
  return list.map((s) => {
    const o = s as Record<string, unknown>;
    const text = o.preview ?? o.title ?? o.label ?? o.name ?? o.text ?? o.first_message ?? "";
    return { id: String(o.id ?? o.thread_id), preview: String(text) };
  });
}

export async function loadAll(): Promise<Loaded> {
  try {
    const raw = await call<TicketListItem[] | { tickets: TicketListItem[] }>("/api/tickets");
    const items = Array.isArray(raw) ? raw : raw.tickets;
    if (items.length === 0) throw new Error("no tickets yet");
    const records = await Promise.all(
      items.map((i) => call<TraceRecord>(`/api/tickets/${encodeURIComponent(i.thread_id)}`)),
    );
    const samples = await call<unknown>("/api/samples").then(toSamples).catch(() => FIXTURE_SAMPLES);
    return { records, samples, live: true };
  } catch {
    return { records: FIXTURE_START, samples: FIXTURE_SAMPLES, live: false };
  }
}

export async function handOver(rec: TraceRecord, live: boolean): Promise<TraceRecord["handover"]> {
  if (live) {
    return call<NonNullable<TraceRecord["handover"]>>(
      `/api/tickets/${encodeURIComponent(rec.thread_id)}/handover`,
      { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ by: "advisor" }) },
    );
  }
  return { by: "advisor", at: new Date().toISOString() };
}

export async function runSample(id: string, live: boolean): Promise<TraceRecord> {
  if (live) return call<TraceRecord>(`/api/run-sample/${encodeURIComponent(id)}`, { method: "POST" });
  await new Promise((r) => setTimeout(r, 900));
  const found = FIXTURES.find((r) => r.thread_id === id);
  if (!found) throw new Error("That sample is not available.");
  return found;
}
