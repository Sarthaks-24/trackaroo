import { useEffect, useState } from "react";
import { useLang } from "../lib/i18n";
import { Icon } from "./Icon";

type Theme = "light" | "dark";

function current(): Theme {
  const set = document.documentElement.dataset.theme;
  if (set === "light" || set === "dark") return set;
  return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeToggle() {
  const { t } = useLang();
  const [theme, setTheme] = useState<Theme>(current);

  useEffect(() => {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const follow = () => {
      if (!localStorage.getItem("gd-theme")) setTheme(current());
    };
    mq.addEventListener("change", follow);
    return () => mq.removeEventListener("change", follow);
  }, []);

  const next: Theme = theme === "dark" ? "light" : "dark";
  const flip = () => {
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("gd-theme", next);
    } catch {
      /* storage can be blocked; the theme still changes for this visit */
    }
    setTheme(next);
  };

  return (
    <button type="button" className="btn-quiet" onClick={flip}>
      <Icon name={theme === "dark" ? "sun" : "moon"} />
      {theme === "dark" ? t("theme.light") : t("theme.dark")}
    </button>
  );
}
