import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { en, hi, type StringId } from "./strings";

export type Lang = "en" | "hi";
export type Vars = Record<string, string | number>;
export type T = (id: StringId, vars?: Vars) => string;

const KEY = "gd-lang";
const TABLES: Record<Lang, Record<StringId, string>> = { en, hi };

export function translate(lang: Lang, id: StringId, vars?: Vars): string {
  const text = TABLES[lang][id];
  return vars ? text.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m)) : text;
}

function stored(): Lang {
  try {
    return localStorage.getItem(KEY) === "hi" ? "hi" : "en";
  } catch {
    return "en";
  }
}

interface Ctx {
  lang: Lang;
  t: T;
  setLang: (l: Lang) => void;
}

const Context = createContext<Ctx>({ lang: "en", t: (id, vars) => translate("en", id, vars), setLang: () => {} });

export const useLang = () => useContext(Context);

/** Wraps the cockpit only. The landing page stays English, so it never sees this provider. */
export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(stored);

  useEffect(() => {
    document.documentElement.lang = lang;
    return () => {
      document.documentElement.lang = "en";
    };
  }, [lang]);

  const value = useMemo<Ctx>(
    () => ({
      lang,
      t: (id, vars) => translate(lang, id, vars),
      setLang: (l) => {
        try {
          localStorage.setItem(KEY, l);
        } catch {
          /* storage can be blocked; the language still changes for this visit */
        }
        setLangState(l);
      },
    }),
    [lang],
  );

  return <Context value={value}>{children}</Context>;
}
