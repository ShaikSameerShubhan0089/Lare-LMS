// Colleges without an MOU (outreach). Their people use only Workshops & Events,
// so the app shell and route guard ask once per sign-in whether this person is
// LARE outreach staff, or belongs only to such colleges.
import { useEffect, useState } from "react";
import { wem } from "./api.js";

let cache = { user: null, promise: null };

function load(userId) {
  if (cache.user !== userId || !cache.promise) {
    cache = { user: userId, promise: wem.get("/outreach/me").catch(() => null) };
  }
  return cache.promise;
}

/** null while loading or signed out; then {outreach_staff, outreach_only, ...}. */
export function useOutreach(user) {
  const id = user?.id || user?.user_id || null;
  const [scope, setScope] = useState(null);
  useEffect(() => {
    let live = true;
    if (!id) { setScope(null); return undefined; }
    load(id).then((d) => { if (live) setScope(d || {}); });
    return () => { live = false; };
  }, [id]);
  return scope;
}

// Pages people of a college without an MOU (staff and students) can open.
export const OUTREACH_ONLY_PATHS = ["/wem", "/wem/messages", "/wem/ideas", "/wem/studio", "/outreach"];
