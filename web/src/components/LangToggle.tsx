import { useLang } from "../lib/i18n";

export function LangToggle() {
  const { lang, setLang } = useLang();
  const on = "rounded-s bg-accent px-2 font-bold text-on-accent";
  return (
    <button
      type="button"
      className="btn-quiet gap-1"
      aria-pressed={lang === "hi"}
      onClick={() => setLang(lang === "hi" ? "en" : "hi")}
    >
      <span lang="hi" className={lang === "hi" ? on : "px-2"}>हिन्दी</span>
      <span aria-hidden="true">/</span>
      <span lang="en" className={lang === "en" ? on : "px-2"}>English</span>
    </button>
  );
}
