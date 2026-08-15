import { useEffect, useState } from "react";

const DASHBOARD_ENDPOINT = import.meta.env.VITE_DASHBOARD_ENDPOINT;
const POLL_INTERVAL_MS = 5000;

/**
 * Polls the dashboard summary endpoint (backend/token_server.py or
 * backend/api/index.py's /dashboard/summary -- see db.py for the
 * aggregation queries behind it) so the page reflects new calls as testers
 * make them, without needing a websocket for what's a low-frequency demo
 * signal. See db.py's module docstring for why this only shows real
 * activity in local dev, not a split Vercel + LiveKit Cloud deployment.
 */
export function useDashboardData() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      try {
        const res = await fetch(DASHBOARD_ENDPOINT);
        if (!res.ok) throw new Error(`Dashboard request failed (${res.status})`);
        const json = await res.json();
        if (!cancelled) {
          setData(json);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    poll();
    const interval = setInterval(poll, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  return { data, error, loading };
}
