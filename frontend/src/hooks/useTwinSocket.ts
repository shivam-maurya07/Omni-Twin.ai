import { useEffect, useRef, useState } from "react";
import type { TwinSnapshot } from "../types/twin";

type ConnStatus = "connecting" | "open" | "closed" | "error";

export function useTwinSocket() {
  const [snapshot, setSnapshot] = useState<TwinSnapshot | null>(null);
  const [status, setStatus] = useState<ConnStatus>("connecting");
  const [demoLog, setDemoLog] = useState<string[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef(0);

  useEffect(() => {
    let cancelled = false;
    let pingTimer: number | undefined;

    function connect() {
      if (cancelled) return;
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const url = `${proto}://${window.location.host}/ws/twin`;
      setStatus("connecting");
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        setStatus("open");
        retryRef.current = 0;
        // keep the connection alive / detect drops promptly
        pingTimer = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 15000);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === "snapshot") {
            setSnapshot(msg.data as TwinSnapshot);
          } else if (msg.type === "demo_log") {
            setDemoLog((prev) => [...prev.slice(-30), msg.message as string]);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        setStatus("closed");
        if (pingTimer) window.clearInterval(pingTimer);
        if (!cancelled) {
          const delay = Math.min(5000, 500 * Math.pow(1.6, retryRef.current++));
          window.setTimeout(connect, delay);
        }
      };

      ws.onerror = () => {
        setStatus("error");
      };
    }

    connect();
    return () => {
      cancelled = true;
      if (pingTimer) window.clearInterval(pingTimer);
      wsRef.current?.close();
    };
  }, []);

  return { snapshot, status, demoLog };
}
