/** Two stacked layers, the same idea as the exploded drawing. */
export function Wordmark({ dark = false }: { dark?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 text-2xl font-extrabold tracking-tight">
      <svg viewBox="0 0 24 24" aria-hidden className="size-7">
        <path
          d="M2 16.5 12 11l10 5.5L12 22z"
          fill="none"
          stroke={dark ? "#9fd0c8" : "var(--color-accent)"}
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <path d="M2 7.5 12 2l10 5.5L12 13z" fill={dark ? "#ffffff" : "var(--color-accent-deep)"} />
      </svg>
      FixIt
    </span>
  );
}
