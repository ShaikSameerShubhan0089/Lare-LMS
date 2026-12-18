// Browser speech helpers for interview and communication practice.
// Speech-to-text runs in the browser (Web Speech API, Chrome and Edge). No audio
// or video leaves the device: only the transcript text and the speaking time
// are sent to the server.
import { useCallback, useEffect, useRef, useState } from "react";

const Recognition = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);

export const speechSupported = Boolean(Recognition);

// Reads text aloud (the interviewer's question). Returns false when unsupported.
export function speak(text) {
  if (typeof window === "undefined" || !window.speechSynthesis || !text) return false;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-IN";
  u.rate = 0.97;
  window.speechSynthesis.speak(u);
  return true;
}

export function stopSpeaking() {
  if (typeof window !== "undefined") window.speechSynthesis?.cancel();
}

// useDictation: start/stop listening, live transcript, and elapsed seconds.
// The text can also be typed or edited, so the same flow works without a mic.
export function useDictation() {
  const [text, setText] = useState("");
  const [interim, setInterim] = useState("");
  const [listening, setListening] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const rec = useRef(null);
  const want = useRef(false);
  const startedAt = useRef(0);
  const carried = useRef(0);
  const tick = useRef(null);

  const stopClock = () => {
    if (tick.current) clearInterval(tick.current);
    tick.current = null;
    if (startedAt.current) carried.current += (Date.now() - startedAt.current) / 1000;
    startedAt.current = 0;
    setSeconds(Math.round(carried.current));
  };

  const stop = useCallback(() => {
    want.current = false;
    try { rec.current?.stop(); } catch { /* already stopped */ }
    setListening(false);
    setInterim("");
    stopClock();
  }, []);

  const start = useCallback(() => {
    setError("");
    if (!Recognition) {
      setError("Voice input needs Chrome or Edge. You can type your answer instead.");
      return;
    }
    const r = new Recognition();
    r.lang = "en-IN";
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (e) => {
      let fin = "";
      let mid = "";
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) fin += t;
        else mid += t;
      }
      if (fin) setText((prev) => `${prev}${prev && !prev.endsWith(" ") ? " " : ""}${fin.trim()}`);
      setInterim(mid);
    };
    r.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        setError("Microphone permission was denied. Allow it in the browser, or type your answer.");
        want.current = false;
      } else if (e.error !== "no-speech" && e.error !== "aborted") {
        setError(`Voice input stopped (${e.error}). You can continue by typing.`);
      }
    };
    // Browsers end recognition after a pause; restart while the user still wants it.
    r.onend = () => {
      if (want.current) {
        try { r.start(); return; } catch { /* fall through */ }
      }
      setListening(false);
      setInterim("");
      stopClock();
    };
    rec.current = r;
    want.current = true;
    try {
      r.start();
      setListening(true);
      startedAt.current = Date.now();
      tick.current = setInterval(() => {
        setSeconds(Math.round(carried.current + (Date.now() - startedAt.current) / 1000));
      }, 500);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  const reset = useCallback(() => {
    stop();
    carried.current = 0;
    setSeconds(0);
    setText("");
    setError("");
  }, [stop]);

  useEffect(() => () => { want.current = false; try { rec.current?.abort(); } catch { /* noop */ } if (tick.current) clearInterval(tick.current); }, []);

  return { text, setText, interim, listening, seconds, setSeconds, error, start, stop, reset };
}

// A small stopwatch for typed answers so pace can still be estimated.
export function useStopwatch(running) {
  const [sec, setSec] = useState(0);
  useEffect(() => {
    if (!running) return undefined;
    const t0 = Date.now() - sec * 1000;
    const id = setInterval(() => setSec(Math.round((Date.now() - t0) / 1000)), 1000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);
  return [sec, setSec];
}

export const fmtSec = (s) => `${Math.floor((s || 0) / 60)}:${String(Math.round(s || 0) % 60).padStart(2, "0")}`;

export const scoreTone = (v) => (v == null ? "slate" : v >= 75 ? "teal" : v >= 50 ? "amber" : "rose");
