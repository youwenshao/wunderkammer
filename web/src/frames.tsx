import { useState, type ReactNode } from "react";
import { paperIndex } from "./model";

export function Picture({
  src,
  label,
  fallback,
}: {
  src: string;
  label: string | null;
  fallback: ReactNode;
}) {
  const [failed, setFailed] = useState(false);
  if (failed) return fallback;
  return (
    <span className="frame">
      <img
        src={src}
        alt=""
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
      {label ? <span className="frame-label">{label}</span> : null}
    </span>
  );
}

export function Plate({
  id,
  kicker,
  lines,
  label,
}: {
  id: string;
  kicker: string;
  lines: string;
  label?: string | null;
}) {
  return (
    <span className={`frame plate plate-${paperIndex(id)}`}>
      <span className="plate-kicker">{kicker}</span>
      <span className="plate-lines">{lines}</span>
      {label ? <span className="frame-label">{label}</span> : null}
    </span>
  );
}
