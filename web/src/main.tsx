import { lazy, Suspense, StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import { PRODUCT_NAME } from "./brand";

const Landing = lazy(() => import("./pages/Landing"));
const Cockpit = lazy(() => import("./pages/Cockpit"));

function usePath() {
  const [path, setPath] = useState(location.pathname);
  useEffect(() => {
    const sync = () => setPath(location.pathname);
    addEventListener("popstate", sync);
    return () => removeEventListener("popstate", sync);
  }, []);
  return path;
}

function App() {
  const path = usePath().replace(/\/+$/, "") || "/";
  const isCockpit = path === "/app";
  useEffect(() => {
    document.title = isCockpit ? `Tickets - ${PRODUCT_NAME}` : `${PRODUCT_NAME}: customer messages into clear tickets`;
  }, [isCockpit]);
  return (
    <Suspense fallback={<p className="p-6">Loading</p>}>{isCockpit ? <Cockpit /> : <Landing />}</Suspense>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
