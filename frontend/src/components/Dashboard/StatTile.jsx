// A handful of headline numbers is a KPI row of stat tiles, not a chart
// (dataviz skill, choosing-a-form.md). `tone` maps to the fixed status
// palette for the outcomes that are genuinely good/warning/critical states;
// "neutral" is used for outcomes that are normal, not problems.
export function StatTile({ icon, label, value, tone = "neutral" }) {
  return (
    <div className={`stat-tile stat-tile--${tone}`}>
      <span className="stat-tile__icon" aria-hidden="true">
        {icon}
      </span>
      <div>
        <p className="stat-tile__value">{value}</p>
        <p className="stat-tile__label">{label}</p>
      </div>
    </div>
  );
}
