"use client";

import { useEffect, useState } from "react";

/** Shown inside a loading state: says why, once the wait is longer than a normal one. */
export function Waking() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(timer);
  }, []);
  if (!slow) return null;
  return (
    <p role="status" className="text-sm text-gold">
      Waking up the kitchen. The first visit after a quiet spell can take about a minute.
    </p>
  );
}
