// Chart color tokens for the analytics dashboard, taken verbatim from the
// dataviz skill's pre-validated reference palette (references/palette.md) --
// every value here already passes the CVD/contrast validator in both light
// and dark mode, so nothing here should be hand-tweaked without re-running
// that validator. This is intentionally a separate token set from the
// app's own teal/coral brand tokens (App.css) -- chart series colors need
// CVD-safe fixed hue ordering, which is a different constraint than a
// brand accent color.
export const VIZ = {
  light: {
    chartSurface: "#fcfcfb",
    textPrimary: "#0b0b0b",
    textSecondary: "#52514e",
    textMuted: "#898781",
    gridline: "#e1e0d9",
    baseline: "#c3c2b7",
    // Categorical slots 1-3 (fixed order -- validates all-pairs in both modes)
    series1: "#2a78d6", // blue
    series2: "#eb6834", // orange
    series3: "#1baf7a", // aqua
    // Sequential (single hue, blue, mid step for bars)
    sequential: "#2a78d6",
    // Status palette (fixed, never themed)
    good: "#0ca30c",
    warning: "#fab219",
    critical: "#d03b3b",
  },
  dark: {
    chartSurface: "#1a1a19",
    textPrimary: "#ffffff",
    textSecondary: "#c3c2b7",
    textMuted: "#898781",
    gridline: "#2c2c2a",
    baseline: "#383835",
    series1: "#3987e5",
    series2: "#d95926",
    series3: "#199e70",
    sequential: "#3987e5",
    good: "#0ca30c",
    warning: "#fab219",
    critical: "#d03b3b",
  },
};
