import type { Message, TraceRecord } from "../types";
import { useLang, type T } from "../lib/i18n";
import { CHANNEL, timeOfDay } from "../lib/labels";

function segments(m: Message, r: TraceRecord) {
  // The agent counts offsets its own way; trust them only when they match the quoted words.
  const spans = r.evidence
    .filter((e) => e.msg_id === m.id && e.text)
    .map((e) => {
      if (m.text.slice(e.start, e.end) === e.text) return e;
      const at = m.text.indexOf(e.text);
      return at < 0 ? null : { ...e, start: at, end: at + e.text.length };
    })
    .filter((e) => e !== null)
    .sort((a, b) => a.start - b.start);
  const out: { text: string; hit: boolean }[] = [];
  let at = 0;
  for (const s of spans) {
    if (s.start < at) continue;
    if (s.start > at) out.push({ text: m.text.slice(at, s.start), hit: false });
    out.push({ text: m.text.slice(s.start, s.end), hit: true });
    at = s.end;
  }
  if (at < m.text.length) out.push({ text: m.text.slice(at), hit: false });
  return out;
}

function who(m: Message, t: T) {
  if (m.sender === "customer") return t("sender.customer");
  if (m.sender === "forwarded") return t("sender.forwarded");
  return t("sender.dealer");
}

export function Conversation({ record }: { record: TraceRecord }) {
  const { t } = useLang();
  return (
    <ol className="m-0 flex list-none flex-col gap-4 p-0">
      {record.thread.messages.map((m) => {
        const mine = m.sender === "dealer";
        return (
          <li key={m.id} className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
            <p className="m-0 mb-1 text-base text-ink-2">
              {who(m, t)}, {CHANNEL[m.channel] ?? m.channel}, {timeOfDay(m.ts)}
            </p>
            <p
              lang={/[ऀ-ॿ]/.test(m.text) ? "hi" : undefined}
              className={`m-0 max-w-[85%] rounded-m border border-line px-4 py-3 text-lg leading-relaxed ${
                mine ? "bg-surface-2" : "bg-surface"
              }`}
            >
              {segments(m, record).map((s, i) =>
                s.hit ? (
                  <mark key={i} className="finding">
                    {s.text}
                  </mark>
                ) : (
                  <span key={i}>{s.text}</span>
                ),
              )}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
