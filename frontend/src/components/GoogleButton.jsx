// "Sign in with Google" for LARE Learn. Shown only when VITE_GOOGLE_CLIENT_ID is
// set; the ID token is verified by the auth service against Google's keys.
import { useEffect, useRef } from "react";
import { googleLogin, tokens } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";

const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;

function loadScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client";
    s.async = true;
    s.onload = resolve;
    s.onerror = reject;
    document.head.appendChild(s);
  });
}

export default function GoogleButton({ onDone, onError }) {
  const ref = useRef(null);
  const { reload } = useAuth();
  useEffect(() => {
    if (!CLIENT_ID) return;
    let live = true;
    loadScript().then(() => {
      if (!live || !ref.current) return;
      window.google.accounts.id.initialize({
        client_id: CLIENT_ID,
        callback: async ({ credential }) => {
          try {
            tokens.set(await googleLogin(credential));
            await reload();
            onDone?.();
          } catch (e) {
            onError?.(e.message || "Google sign-in failed");
          }
        },
      });
      window.google.accounts.id.renderButton(ref.current, { theme: "outline", size: "large", width: 320 });
    }).catch(() => onError?.("Could not load Google sign-in"));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!CLIENT_ID) return null;
  return <div className="flex justify-center"><div ref={ref} /></div>;
}
