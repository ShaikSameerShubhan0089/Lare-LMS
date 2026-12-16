import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { AuthProvider } from "./lib/auth.jsx";
import App from "./App.jsx";
import { initTheme } from "./lib/theme.js";
import "./index.css";

initTheme(); // apply persisted light/dark before first paint

// Pages are separate chunks. After a redeploy, an open tab may ask for a chunk
// the new build no longer has: reload once to pick up the new build instead of
// showing a broken page. (The session flag stops a reload loop.)
window.addEventListener("vite:preloadError", (e) => {
  if (sessionStorage.getItem("lare-chunk-reload")) return;
  sessionStorage.setItem("lare-chunk-reload", "1");
  e.preventDefault();
  window.location.reload();
});
window.addEventListener("load", () => setTimeout(() => sessionStorage.removeItem("lare-chunk-reload"), 10000));

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
