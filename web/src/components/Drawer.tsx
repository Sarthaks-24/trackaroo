import { useId, useState } from "react";
import { useLang } from "../lib/i18n";
import type { TraceRecord } from "../types";
import { Icon } from "./Icon";

function stat(label: string, value: string | number) {
  return (
    <div className="min-w-32">
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className="m-0 text-lg font-semibold">{value}</dd>
    </div>
  );
}

function detailText(d: unknown): string {
  if (d == null) return "";
  return typeof d === "string" ? d : JSON.stringify(d);
}

const TIER_NAME = { 1: "main model", 2: "backup model", 3: "rules only" } as const;

export function Drawer({
  record,
  all,
  open,
  onToggle,
}: {
  record: TraceRecord | undefined;
  all: TraceRecord[];
  open: boolean;
  onToggle: () => void;
}) {
  const { t } = useLang();
  const id = useId();
  const [showJson, setShowJson] = useState(false);
  const calls = all.reduce((n, r) => n + (r.llm?.calls ?? 0), 0);
  const tokens = all.reduce((n, r) => n + (r.llm ? r.llm.prompt_tokens + r.llm.completion_tokens : 0), 0);
  const retries = record?.steps.filter((s) => s.status === "retry").length ?? 0;
  const example = all.some((r) => r.example);

  return (
    <section aria-label={t("drawer.title")} className="border-t border-line bg-surface">
      <h2 className="m-0 text-base">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={onToggle}
          className="flex min-h-12 w-full items-center gap-3 border-0 bg-transparent px-4 text-left font-semibold"
        >
          <span className={open ? "" : "-rotate-90"}>
            <Icon name="down" />
          </span>
          <span className="whitespace-nowrap">{t("drawer.title")}</span>
          <span className="hidden font-normal text-ink-2 sm:inline">
            {t("drawer.tag")}
          </span>
        </button>
      </h2>
      {open && record && (
        <div id={id} lang="en" className="drawer-body max-h-[42dvh] overflow-y-auto px-4 pb-4 text-base">
          {example && (
            <p className="mt-0 text-ink-2">
              These numbers belong to example tickets bundled with the app. They were not measured.
            </p>
          )}
          <dl className="m-0 mb-4 flex flex-wrap gap-x-8 gap-y-3">
            {stat("Model", record.llm?.model ?? "none used")}
            {stat("Tier", `${record.tier} (${TIER_NAME[record.tier]})`)}
            {stat("Model calls", record.llm?.calls ?? 0)}
            {stat("Prompt tokens", record.llm?.prompt_tokens ?? 0)}
            {stat("Completion tokens", record.llm?.completion_tokens ?? 0)}
            {stat("Model time", `${record.llm?.latency_ms ?? 0} ms`)}
            {stat("Retries", retries)}
            {stat("All tickets: calls", calls)}
            {stat("All tickets: tokens", tokens.toLocaleString("en-IN"))}
          </dl>
          <h3 className="mb-2 mt-0 text-base">Tool calls</h3>
          <div className="overflow-x-auto">
            <table className="mb-4 w-full border-collapse text-left">
              <thead>
                <tr className="text-ink-2">
                  <th className="py-1 pr-4 font-normal">Step</th>
                  <th className="py-1 pr-4 font-normal">Starts at</th>
                  <th className="py-1 pr-4 font-normal">Took</th>
                  <th className="py-1 pr-4 font-normal">Result</th>
                  <th className="py-1 font-normal">Detail</th>
                </tr>
              </thead>
              <tbody>
                {record.steps.map((s, i) => (
                  <tr key={i} className="border-t border-line align-top">
                    <td className="py-1 pr-4 font-semibold">{s.name}</td>
                    <td className="py-1 pr-4">{s.started_ms} ms</td>
                    <td className="py-1 pr-4">{s.duration_ms} ms</td>
                    <td className="py-1 pr-4">{s.status}</td>
                    <td className="py-1 break-words">{detailText(s.detail)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {record.rules_fired.length > 0 && (
            <>
              <h3 className="mb-2 mt-0 text-base">Rules that fired</h3>
              <ul className="mb-4 mt-0 pl-6">
                {record.rules_fired.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </>
          )}
          <button type="button" className="btn-quiet" aria-expanded={showJson} onClick={() => setShowJson((v) => !v)}>
            {showJson ? "Hide raw JSON" : "Show raw JSON"}
          </button>
          {showJson && (
            <pre tabIndex={0} className="mb-0 mt-3 max-h-80 overflow-auto rounded-s border border-line bg-surface-2 p-3 text-sm">
              {JSON.stringify(record, null, 2)}
            </pre>
          )}
        </div>
      )}
    </section>
  );
}
