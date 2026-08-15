import { useEffect, useState } from "react";

// This app has no explicit light/dark toggle (see index.css -- only a
// prefers-color-scheme media query), so OS preference is the only signal
// that matters for picking which half of vizPalette.js to feed recharts,
// which (unlike CSS) needs a concrete hex string, not a custom property.
export function useColorScheme() {
  const [scheme, setScheme] = useState(() =>
    window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
  );

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = (e) => setScheme(e.matches ? "dark" : "light");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  return scheme;
}
