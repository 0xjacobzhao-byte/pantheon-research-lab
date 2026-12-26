import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../playground.css";
import "./false-alpha.css";
import { FalseAlpha } from "./FalseAlpha";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <FalseAlpha />
  </StrictMode>,
);
