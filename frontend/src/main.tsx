import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { createHttpApiClient } from "./api";
import "./styles.css";

const api = createHttpApiClient();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App api={api} />
  </StrictMode>,
);
