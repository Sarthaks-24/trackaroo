import { PRODUCT_NAME } from "../brand";
import { Conversation } from "../components/Conversation";
import { Icon } from "../components/Icon";
import { ThemeToggle } from "../components/ThemeToggle";
import { TicketSummary } from "../components/TicketSummary";
import { FIXTURES } from "../fixtures";
import { Link } from "../lib/nav";
import { sentenceFor } from "../lib/triage";

const SAMPLE = FIXTURES.find((r) => r.thread_id === "D015")!;

/** Numbers come from cache/v1/probe-2026-12-09-rev2.json (20 sample threads, first test). */
const PROBE = { threads: 20, parsed: 20, secondsPerMessage: 1.3 };

const POINTS = [
  {
    title: "Sorted by what to do",
    text: "The list has three groups: needs you now, waiting for the customer, and done. The most urgent ticket is always on top.",
  },
  {
    title: "Shows the customer's own words",
    text: "Every finding is highlighted in the conversation, so the advisor can see exactly why the ticket says what it says.",
  },
  {
    title: "Treats hidden orders as plain text",
    text: "If a message tells the system to mark a bill as paid, the desk flags it and ignores it. The ticket follows what the customer really asked for.",
  },
  {
    title: "Keeps the technical side closed",
    text: "Model, timing and raw data sit in a drawer called Behind the scenes. The advisor never has to open it.",
  },
];

function Checker() {
  return (
    <svg className="block h-4 w-full text-on-accent" aria-hidden="true" focusable="false">
      <defs>
        <pattern id="check" width="32" height="32" patternUnits="userSpaceOnUse">
          <rect width="16" height="16" fill="currentColor" />
          <rect x="16" y="16" width="16" height="16" fill="currentColor" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#check)" />
    </svg>
  );
}

export default function Landing() {
  return (
    <div>
      <section className="hero bg-accent text-on-accent">
        <div className="mx-auto flex max-w-6xl flex-col px-6 pt-4 pb-12 sm:pb-20">
          <header className="flex items-center justify-between gap-4">
            <p className="m-0 flex items-center gap-2 font-display text-2xl font-extrabold [font-stretch:75%]">
              <span className="grid size-9 place-items-center rounded-s bg-on-accent text-accent">
                <Icon name="car" />
              </span>
              {PRODUCT_NAME}
            </p>
            <ThemeToggle />
          </header>
          <h1 className="display mb-6 mt-16 max-w-5xl text-[clamp(3.25rem,10vw,8.5rem)] leading-[0.92]">
            Every customer message becomes a ticket you can act on.
          </h1>
          <p className="mb-10 mt-0 max-w-2xl text-xl leading-snug">
            {PRODUCT_NAME} reads the WhatsApp and SMS messages your customers send, in Hindi, Hinglish or English, and
            writes a plain ticket that tells your service advisor what to do next.
          </p>
          <div>
            <Link href="/app" className="btn-ink">
              Open the desk
            </Link>
          </div>
        </div>
        <Checker />
      </section>

      <main>
        <section aria-labelledby="example" className="mx-auto max-w-6xl px-6 py-16 sm:py-24">
          <h2 id="example" className="display mb-3 mt-0 text-5xl leading-none sm:text-6xl">
            One message, one ticket
          </h2>
          <p className="mb-10 mt-0 max-w-2xl text-lg text-ink-2">
            This message is from our sample set, shown exactly as the customer wrote it. The ticket beside it is what the
            desk makes of it.
          </p>
          <div className="grid gap-10 lg:grid-cols-2 lg:gap-0">
            <div className="lg:pr-10">
              <h3 className="mb-4 mt-0 text-xl font-bold [font-stretch:80%]">What the customer sent</h3>
              <Conversation record={SAMPLE} />
            </div>
            <div className="border-accent lg:border-l-8 lg:pl-10">
              <h3 className="mb-4 mt-0 text-xl font-bold [font-stretch:80%]">What the advisor sees</h3>
              <div className="rounded-m border-2 border-ink bg-surface p-5">
                <p className="mb-3 mt-0 text-lg font-semibold">{sentenceFor(SAMPLE)}</p>
                <TicketSummary record={SAMPLE} />
              </div>
            </div>
          </div>
        </section>

        <section aria-labelledby="how" className="border-t border-line bg-surface">
          <div className="mx-auto max-w-6xl px-6 py-16 sm:py-24">
            <h2 id="how" className="display mb-10 mt-0 text-5xl leading-none sm:text-6xl">
              Built for the person at the desk
            </h2>
            <ul className="m-0 flex list-none flex-col p-0">
              {POINTS.map((p) => (
                <li key={p.title} className="grid gap-2 border-t border-line py-6 md:grid-cols-[18rem_1fr] md:gap-10">
                  <h3 className="m-0 text-2xl font-bold [font-stretch:80%]">{p.title}</h3>
                  <p className="m-0 max-w-2xl text-lg">{p.text}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section aria-labelledby="measured" className="mx-auto max-w-6xl px-6 py-16 sm:py-24">
          <h2 id="measured" className="display mb-6 mt-0 text-5xl leading-none sm:text-6xl">
            What we have measured so far
          </h2>
          <p className="m-0 max-w-2xl text-lg">
            In a first test on {PROBE.threads} sample messages, each message needed one call to the language model and took
            about {PROBE.secondsPerMessage} seconds. All {PROBE.parsed} of {PROBE.threads} answers could be read by the
            system. We are not quoting accuracy here: that number will come from a final test on messages the system was not
            tuned on.
          </p>
        </section>
      </main>

      <footer className="border-t border-line bg-accent text-on-accent">
        <div className="hero mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-6 py-10">
          <p className="m-0 max-w-xl text-lg">
            {PRODUCT_NAME} is a working prototype built for the Trackaroo Round 2 take-home. The tickets you see are examples.
          </p>
          <Link href="/app" className="btn-ink">
            Open the desk
          </Link>
        </div>
      </footer>
    </div>
  );
}
