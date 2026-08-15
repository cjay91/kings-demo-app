import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Header } from "../components/Header";
import { StatTile } from "../components/Dashboard/StatTile";
import { useColorScheme } from "../hooks/useColorScheme";
import { useDashboardData } from "../hooks/useDashboardData";
import { VIZ } from "../lib/vizPalette";

const LANGUAGE_LABELS = { en: "English", si: "Sinhala", ta: "Tamil" };

const INTENT_LABELS = {
  general_inquiry: "Answered (KB match)",
  general_inquiry_not_found: "No KB match",
  route: "Routed to department",
  route_not_found: "Route not found",
  safeguard: "Safeguarded (declined)",
  emergency: "Emergency escalation",
};

function Panel({ title, subtitle, children }) {
  return (
    <section className="dash-panel">
      <div className="dash-panel__head">
        <h2>{title}</h2>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {children}
    </section>
  );
}

function ChartTooltip({ active, payload, label, colors }) {
  if (!active || !payload?.length) return null;
  return (
    <div
      style={{
        background: colors.chartSurface,
        border: `1px solid ${colors.gridline}`,
        borderRadius: 8,
        padding: "6px 10px",
        fontSize: 12,
        color: colors.textPrimary,
      }}
    >
      <div style={{ color: colors.textSecondary, marginBottom: 2 }}>{label}</div>
      {payload.map((p) => (
        <div key={p.dataKey}>{p.value}</div>
      ))}
    </div>
  );
}

export function Dashboard() {
  const { data, error, loading } = useDashboardData();
  const scheme = useColorScheme();
  const colors = VIZ[scheme];

  const axisStyle = { fill: colors.textMuted, fontSize: 12 };

  const outcomeSummary = data?.outcome_summary ?? {};
  const totalCalls = Object.values(outcomeSummary).reduce((sum, n) => sum + n, 0);

  const volumeData = (data?.call_volumes_by_hour ?? []).map((r) => ({
    hour: r.hour.slice(-5),
    count: r.count,
  }));

  const missedData = (data?.missed_calls_by_hour ?? []).map((r) => ({
    hour: r.hour.slice(-5),
    count: r.count,
  }));

  const languageMix = Object.entries(data?.language_mix ?? {}).map(([lang, count], i) => ({
    name: LANGUAGE_LABELS[lang] ?? lang,
    count,
    fill: [colors.series1, colors.series2, colors.series3][i % 3],
  }));

  const intentDistribution = Object.entries(data?.intent_distribution ?? {})
    .map(([type, count]) => ({ name: INTENT_LABELS[type] ?? type, count }))
    .sort((a, b) => b.count - a.count);

  const recentCalls = data?.recent_calls ?? [];

  return (
    <div className="page">
      <Header />

      <main className="dash">
        <h1 className="dash__title">Call Analytics</h1>
        <p className="dash__subtitle">
          Live from this demo's call log — updates automatically as calls happen.
        </p>
        {error && <p className="dash__error">Couldn't reach the dashboard endpoint: {error}</p>}
        {loading && !data && <p className="dash__loading">Loading…</p>}

        {data && (
          <>
            <div className="stat-tile-row">
              <StatTile icon="☎" label="Total calls" value={totalCalls} tone="neutral" />
              <StatTile icon="✓" label="Contained" value={outcomeSummary.contained ?? 0} tone="good" />
              <StatTile icon="→" label="Routed" value={outcomeSummary.routed ?? 0} tone="neutral" />
              <StatTile
                icon="⚑"
                label="Safeguarded"
                value={outcomeSummary.safeguarded ?? 0}
                tone="neutral"
              />
              <StatTile
                icon="!"
                label="Emergency"
                value={outcomeSummary.emergency ?? 0}
                tone="critical"
              />
              <StatTile icon="⚠" label="Missed" value={outcomeSummary.missed ?? 0} tone="warning" />
            </div>

            <Panel title="Call volume" subtitle="Calls started per hour">
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={volumeData}>
                  <CartesianGrid vertical={false} stroke={colors.gridline} />
                  <XAxis dataKey="hour" tick={axisStyle} axisLine={{ stroke: colors.baseline }} tickLine={false} />
                  <YAxis allowDecimals={false} tick={axisStyle} axisLine={false} tickLine={false} width={28} />
                  <Tooltip content={<ChartTooltip colors={colors} />} />
                  <Bar dataKey="count" name="Calls" fill={colors.sequential} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Panel>

            <div className="dash__grid">
              <Panel title="Language mix" subtitle="Calls by language selected at the opening prompt">
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={languageMix} layout="vertical" margin={{ left: 8 }}>
                    <CartesianGrid horizontal={false} stroke={colors.gridline} />
                    <XAxis type="number" allowDecimals={false} tick={axisStyle} axisLine={false} tickLine={false} />
                    <YAxis
                      dataKey="name"
                      type="category"
                      tick={axisStyle}
                      axisLine={false}
                      tickLine={false}
                      width={70}
                    />
                    <Tooltip content={<ChartTooltip colors={colors} />} />
                    <Bar dataKey="count" name="Calls" radius={[0, 4, 4, 0]}>
                      {languageMix.map((entry) => (
                        <Cell key={entry.name} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Panel>

              <Panel title="Intent distribution" subtitle="What callers actually asked for">
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={intentDistribution} layout="vertical" margin={{ left: 8 }}>
                    <CartesianGrid horizontal={false} stroke={colors.gridline} />
                    <XAxis type="number" allowDecimals={false} tick={axisStyle} axisLine={false} tickLine={false} />
                    <YAxis
                      dataKey="name"
                      type="category"
                      tick={{ ...axisStyle, fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      width={140}
                    />
                    <Tooltip content={<ChartTooltip colors={colors} />} />
                    <Bar dataKey="count" name="Events" fill={colors.sequential} radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Panel>
            </div>

            <Panel
              title="⚠ Missed calls"
              subtitle="Calls turned away once the demo's simulated concurrency ceiling was reached"
            >
              <ResponsiveContainer width="100%" height={160}>
                <BarChart data={missedData}>
                  <CartesianGrid vertical={false} stroke={colors.gridline} />
                  <XAxis dataKey="hour" tick={axisStyle} axisLine={{ stroke: colors.baseline }} tickLine={false} />
                  <YAxis allowDecimals={false} tick={axisStyle} axisLine={false} tickLine={false} width={28} />
                  <Tooltip content={<ChartTooltip colors={colors} />} />
                  <Bar dataKey="count" name="Missed calls" fill={colors.warning} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Panel>

            <Panel title="Recent calls" subtitle="Most recent activity (stands in for caller history — see README)">
              <div className="recent-calls-table-wrap">
                <table className="recent-calls-table">
                  <thead>
                    <tr>
                      <th>Started</th>
                      <th>Language</th>
                      <th>Outcome</th>
                      <th>Routed to</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentCalls.map((call) => (
                      <tr key={call.call_id}>
                        <td>{call.started_at}</td>
                        <td>{LANGUAGE_LABELS[call.language] ?? call.language}</td>
                        <td>{call.outcome ?? "in progress"}</td>
                        <td>{call.routed_to ?? "—"}</td>
                      </tr>
                    ))}
                    {recentCalls.length === 0 && (
                      <tr>
                        <td colSpan={4} className="recent-calls-table__empty">
                          No calls logged yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Panel>
          </>
        )}
      </main>
    </div>
  );
}
