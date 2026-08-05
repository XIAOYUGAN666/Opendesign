import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./App";
import { initializeFonts } from "./fonts/fontPreferences";
import { initializeTheme } from "./theme/theme";
import "./index.css";

initializeTheme();
initializeFonts();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
