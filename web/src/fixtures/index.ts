import type { SampleInfo, TraceRecord } from "../types";
import raw from "./traces.json";

export const FIXTURES = raw as unknown as TraceRecord[];

/** Held back from the first list so "Load a sample" has something to add. */
const SAMPLE_ONLY = new Set(["D045"]);

export const FIXTURE_START = FIXTURES.filter((r) => !SAMPLE_ONLY.has(r.thread_id));

export function firstCustomerText(r: TraceRecord): string {
  return r.thread.messages.find((m) => m.sender === "customer")?.text ?? "";
}

export const FIXTURE_SAMPLES: SampleInfo[] = FIXTURES.map((r) => ({
  id: r.thread_id,
  preview: firstCustomerText(r),
}));
