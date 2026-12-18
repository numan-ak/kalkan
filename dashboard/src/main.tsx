import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { httpApi, type Api } from "./api";
import "./styles.css";

// The demo build (GitHub Pages) has no gateway behind it: it runs the in-browser simulation. It is
// loaded only there, so the gateway's own dashboard carries none of it.
const load: Promise<Api> = import.meta.env.MODE === "demo"
  ? import("./demo").then((m) => m.demoApi)
  : Promise.resolve(httpApi);

load.then((api) => createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App api={api} />
  </StrictMode>,
));
