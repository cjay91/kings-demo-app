import { CallOutcome } from "../hooks/useVoiceAgent";

// Mirrors the status-color roles used on the dashboard (see
// lib/vizPalette.js) -- contained is a genuine success, emergency is
// critical, missed is a capacity warning; routed/safeguarded are normal,
// correct operational outcomes, not problems, so they stay neutral.
const OUTCOME_META = {
  [CallOutcome.CONTAINED]: { icon: "✓", label: "Answered by AI", tone: "good" },
  [CallOutcome.ROUTED]: { icon: "→", label: "Routed to department", tone: "neutral" },
  [CallOutcome.SAFEGUARDED]: { icon: "⚑", label: "Safeguarded", tone: "neutral" },
  [CallOutcome.EMERGENCY]: { icon: "!", label: "Emergency escalation", tone: "critical" },
  [CallOutcome.MISSED]: { icon: "⚠", label: "Missed (lines busy)", tone: "warning" },
};

/**
 * Shown right after a call ends, once the backend has logged the final
 * outcome (see useVoiceAgent.js's fetchCallOutcome) -- since routing and
 * safeguarding are simulated here (no real PBX), this is labelled plainly
 * rather than implying a real transfer happened.
 */
export function OutcomeBadge({ call }) {
  if (!call) return null;
  const meta = OUTCOME_META[call.outcome];
  if (!meta) return null;

  return (
    <div className={`outcome-badge outcome-badge--${meta.tone}`}>
      <span className="outcome-badge__icon" aria-hidden="true">
        {meta.icon}
      </span>
      <span>
        {meta.label}
        {call.outcome === CallOutcome.ROUTED && call.routed_to ? ` — ${call.routed_to}` : ""}
      </span>
    </div>
  );
}
