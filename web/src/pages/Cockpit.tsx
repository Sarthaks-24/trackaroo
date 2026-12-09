import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { PRODUCT_NAME } from "../brand";
import { Conversation } from "../components/Conversation";
import { Drawer } from "../components/Drawer";
import { Icon } from "../components/Icon";
import { ThemeToggle } from "../components/ThemeToggle";
import { TicketSummary } from "../components/TicketSummary";
import { ApiError, handOver, loadAll, runSample, type Loaded } from "../lib/api";
import { findingLabel, customerPhone } from "../lib/findings";
import { INTENT, URGENCY, dayAndTime, ticketNumber, timeOfDay } from "../lib/labels";
import { Link } from "../lib/nav";
import {
  BUTTON, DONE_NOTE, GROUPS, actionFor, byUrgency, escalationLabel, groupFor, nearbySlots, sentenceFor,
  type Group, type Progress,
} from "../lib/triage";
import type { TraceRecord } from "../types";

export default function Cockpit() {
  const [data, setData] = useState<Loaded | null>(null);
  const [records, setRecords] = useState<TraceRecord[]>([]);
  const [progress, setProgress] = useState<Record<string, Progress>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const [showDetail, setShowDetail] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const menu = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadAll().then((d) => {
      setData(d);
      setRecords(d.records);
    });
  }, []);

  const grouped = useMemo(() => {
    const g: Record<Group, TraceRecord[]> = { now: [], waiting: [], done: [] };
    for (const r of [...records].sort(byUrgency)) g[groupFor(r, progress[r.thread_id])].push(r);
    return g;
  }, [records, progress]);

  const order = useMemo(() => [...grouped.now, ...grouped.waiting, ...grouped.done], [grouped]);
  const current = records.find((r) => r.thread_id === selected) ?? order[0];
  const live = data?.live ?? false;

  const choose = useCallback((id: string) => {
    setSelected(id);
    setShowDetail(true);
    setMessage("");
  }, []);

  const step = useCallback(
    (dir: 1 | -1) => {
      if (!order.length) return;
      const at = order.findIndex((r) => r.thread_id === current?.thread_id);
      const next = order[Math.min(order.length - 1, Math.max(0, at + dir))];
      choose(next.thread_id);
    },
    [order, current, choose],
  );

  const mainAction = useCallback(async () => {
    if (!current || busy) return;
    const id = current.thread_id;
    const act = actionFor(current);
    const p = progress[id];
    if (act === "manager") {
      setBusy(id);
      try {
        const handover = await handOver(current, live);
        setRecords((rs) => rs.map((r) => (r.thread_id === id ? { ...r, handover } : r)));
        setMessage(`Ticket ${ticketNumber(id)} is now with the manager.`);
      } catch {
        setMessage("The manager could not be reached. Nothing changed. Try again.");
      } finally {
        setBusy(null);
      }
      return;
    }
    if (act === "call" && !p?.called) {
      setProgress((s) => ({ ...s, [id]: { ...s[id], called: true } }));
      setMessage("Noted that you called the customer.");
      return;
    }
    const note = act === "call" ? "Marked as done" : DONE_NOTE[act];
    setProgress((s) => ({ ...s, [id]: { ...s[id], done: note } }));
    setMessage(`${note}. Ticket ${ticketNumber(id)} moved to Done.`);
  }, [current, busy, progress, live]);

  const undo = () => {
    if (!current) return;
    setProgress((s) => ({ ...s, [current.thread_id]: {} }));
    setMessage("Moved back to your list.");
  };

  const loadSample = async (id: string) => {
    menu.current?.hidePopover?.();
    setBusy("sample");
    setMessage("Reading the sample message.");
    try {
      const rec = await runSample(id, live);
      setRecords((rs) => [...rs.filter((r) => r.thread_id !== rec.thread_id), rec]);
      setProgress((s) => ({ ...s, [rec.thread_id]: {} }));
      choose(rec.thread_id);
      setMessage(`Sample ready: Ticket ${ticketNumber(rec.thread_id)}.`);
    } catch (e) {
      setMessage((e instanceof ApiError && e.friendly) || "The sample could not be loaded. Try another one.");
    } finally {
      setBusy(null);
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) return;
      if (e.key === "j") step(1);
      else if (e.key === "k") step(-1);
      else if (e.key === "m") void mainAction();
      else if (e.key === "b") setDrawer((v) => !v);
      else if (e.key === "s") menu.current?.showPopover?.();
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [step, mainAction]);

  const act = current ? actionFor(current) : "done";
  const p = current ? progress[current.thread_id] : undefined;
  const isDone = current ? groupFor(current, p) === "done" : false;
  const called = act === "call" && p?.called;
  const buttonText = called ? BUTTON.done : BUTTON[act];
  const sentence = current
    ? called
      ? "You called the customer. Mark this as done once they have picked a slot."
      : sentenceFor(current)
    : "";
  const slots = current && act === "call" ? nearbySlots(current) : null;
  const evidence = current
    ? current.evidence.filter((e, i, all) => all.findIndex((x) => x.text === e.text && x.field === e.field) === i)
    : [];

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2">
        <Link href="/" className="flex items-center gap-2 font-display text-xl font-extrabold text-ink no-underline [font-stretch:75%]">
          <span className="grid size-8 place-items-center rounded-s bg-accent text-on-accent">
            <Icon name="car" />
          </span>
          {PRODUCT_NAME}
        </Link>
        {data && !live && <p className="m-0 text-ink-2">Showing example tickets</p>}
        <p role="status" className="m-0 min-w-0 basis-full text-ink-2 md:flex-1 md:basis-0">
          {message}
        </p>
        <div className="ml-auto flex flex-wrap gap-2">
          <button type="button" className="btn-quiet" popoverTarget="samples" disabled={busy === "sample"}>
            <Icon name="sample" />
            Load a sample
          </button>
          <ThemeToggle />
        </div>
      </header>

      <div id="samples" popover="auto" ref={menu} aria-label="Sample messages">
        <p className="m-0 px-3 py-2 font-semibold">Pick a sample message to read</p>
        <ul className="m-0 flex max-h-[28rem] list-none flex-col gap-1 overflow-y-auto p-0">
          {(data?.samples ?? []).map((s) => (
            <li key={s.id}>
              <button
                type="button"
                onClick={() => loadSample(s.id)}
                lang={/[ऀ-ॿ]/.test(s.preview) ? "hi" : undefined}
                className="min-h-12 w-full rounded-s border-0 bg-transparent px-3 py-2 text-left hover:bg-surface-2"
              >
                <span className="line-clamp-2">{s.preview || `Sample ${s.id}`}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <main className="min-h-0 flex-1 overflow-y-auto lg:grid lg:grid-cols-[20rem_minmax(0,1fr)] lg:overflow-hidden xl:grid-cols-[20rem_minmax(0,1fr)_23rem]">
        <nav
          aria-label="Tickets"
          className={`flex-col border-line bg-surface lg:flex lg:overflow-y-auto lg:border-r ${showDetail ? "hidden" : "flex"}`}
        >
          {!data && <p className="p-4">Loading your tickets.</p>}
          {GROUPS.map((g) => (
            <section key={g.id} aria-labelledby={`g-${g.id}`} className="border-b border-line px-2 py-3">
              <h2 id={`g-${g.id}`} className="m-0 px-2 pb-2 text-xl font-bold [font-stretch:80%]">
                {g.title} <span className="font-normal text-ink-2">{grouped[g.id].length}</span>
              </h2>
              {grouped[g.id].length === 0 ? (
                <p className="m-0 px-2 text-ink-2">{g.empty}</p>
              ) : (
                <ul className="m-0 flex list-none flex-col gap-1 p-0">
                  {grouped[g.id].map((r) => {
                    const on = r.thread_id === current?.thread_id;
                    const esc = escalationLabel(r);
                    return (
                      <li key={r.thread_id}>
                        <button
                          type="button"
                          aria-current={on ? "true" : undefined}
                          onClick={() => choose(r.thread_id)}
                          className={`block min-h-14 w-full rounded-s border px-3 py-2 text-left ${
                            on ? "border-ink bg-surface-2" : "border-transparent bg-transparent hover:bg-surface-2"
                          }`}
                        >
                          <span className="flex items-baseline justify-between gap-2">
                            <span className="font-semibold">{INTENT[r.ticket.intent]}</span>
                            <span className="text-ink-2">{URGENCY[r.ticket.urgency]}</span>
                          </span>
                          <span className="flex flex-wrap items-baseline gap-x-2 text-ink-2">
                            <span>Ticket {ticketNumber(r.thread_id)}</span>
                            <span>{timeOfDay(r.received_at)}</span>
                            {g.id === "done" ? (
                              <span className="text-ok">{r.handover ? "With the manager" : progress[r.thread_id]?.done}</span>
                            ) : (
                              esc && <span className="font-semibold text-danger">{esc}</span>
                            )}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          ))}
          <p className="m-0 hidden p-4 text-ink-2 lg:block">
            Keys: J and K change ticket, M does the main step, S loads a sample, B opens Behind the scenes.
          </p>
        </nav>

        {current ? (
          <div className={`lg:block lg:overflow-y-auto xl:contents ${showDetail ? "" : "hidden lg:block xl:contents"}`}>
            <section aria-label="Conversation" tabIndex={0} className="p-4 lg:p-6 xl:overflow-y-auto">
              <button type="button" className="btn-quiet mb-4 lg:hidden" onClick={() => setShowDetail(false)}>
                <Icon name="back" />
                Back to the list
              </button>
              <h2 className="mb-1 mt-0 text-2xl font-bold [font-stretch:80%]">
                <span className="whitespace-nowrap">Ticket {ticketNumber(current.thread_id)}</span>: {INTENT[current.ticket.intent]}
              </h2>
              <p className="mb-5 mt-0 text-ink-2">
                Received {dayAndTime(current.received_at)} from {customerPhone(current) ?? "an unknown number"}.
                Highlighted words are what the system used.
              </p>
              <Conversation record={current} />
            </section>

            <aside aria-label="Ticket" className="border-t border-line bg-surface p-4 lg:p-6 xl:overflow-y-auto xl:border-l xl:border-t-0">
              <section aria-labelledby="todo" className="rounded-m border-2 border-ink p-4">
                <h2 id="todo" className="mb-2 mt-0 text-xl font-bold [font-stretch:80%]">
                  {isDone ? "Status" : "What to do"}
                </h2>
                {isDone ? (
                  <>
                    <p className="mt-0 text-lg font-semibold text-ok">
                      {current.handover ? `With the manager since ${timeOfDay(current.handover.at)}.` : `${p?.done}.`}
                    </p>
                    {!current.handover && (
                      <button type="button" className="btn-quiet" onClick={undo}>
                        Move back to my list
                      </button>
                    )}
                  </>
                ) : (
                  <>
                    <p className="mt-0 text-lg">{sentence}</p>
                    {act === "call" && !called && (
                      <>
                        {customerPhone(current) && (
                          <p className="mt-0">
                            Phone: <a className="font-semibold" href={`tel:${customerPhone(current)}`}>{customerPhone(current)}</a>
                          </p>
                        )}
                        {slots && (
                          <div className="mb-3">
                            <p className="m-0">They asked for: <strong>{slots.asked}</strong></p>
                            {slots.free.length > 0 && (
                              <>
                                <p className="mb-1 mt-2">Free slots nearby:</p>
                                <ul className="m-0 pl-6">
                                  {slots.free.map((f) => (
                                    <li key={f.date + f.window}>{dayLabel(f.date, f.window)}</li>
                                  ))}
                                </ul>
                              </>
                            )}
                          </div>
                        )}
                      </>
                    )}
                    <button type="button" className="btn-main w-full" onClick={mainAction} disabled={busy === current.thread_id}>
                      <Icon name={called ? "check" : iconFor(act)} />
                      {buttonText}
                    </button>
                  </>
                )}
              </section>

              <h2 className="mb-2 mt-6 text-xl font-bold [font-stretch:80%]">About this ticket</h2>
              <TicketSummary record={current} />

              <h2 className="mb-2 mt-6 text-xl font-bold [font-stretch:80%]">Why we think so</h2>
              <p className="mb-2 mt-0 font-semibold">The customer said:</p>
              {evidence.length === 0 ? (
                <p className="m-0 text-ink-2">No single phrase stood out for this ticket.</p>
              ) : (
                <ul className="m-0 flex list-none flex-col gap-3 p-0">
                  {evidence.map((e) => (
                    <li key={e.field + e.text}>
                      <q lang={/[ऀ-ॿ]/.test(e.text) ? "hi" : undefined}>
                        <mark className="finding">{e.text}</mark>
                      </q>
                      <span className="block text-ink-2">{findingLabel(current, e)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </aside>
          </div>
        ) : (
          data && <p className="p-6 lg:col-span-2">Pick a sample to start. Use Load a sample at the top.</p>
        )}
      </main>

      <Drawer record={current} all={records} open={drawer} onToggle={() => setDrawer((v) => !v)} />
    </div>
  );
}

function dayLabel(date: string, window: string) {
  return new Date(`${date}T12:00:00+05:30`).toLocaleDateString("en-IN", {
    weekday: "long", day: "numeric", month: "long", timeZone: "Asia/Kolkata",
  }) + `, ${window}`;
}

function iconFor(a: ReturnType<typeof actionFor>) {
  return a === "manager" ? "manager" : a === "call" ? "phone" : a === "done" || a === "confirm" ? "check" : "done";
}
