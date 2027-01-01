import { LoaderCircle } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router";

type Variant = "primary" | "secondary" | "quiet" | "danger" | "light";

const BASE =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-control py-2 text-base font-semibold transition-colors disabled:opacity-60";
const VARIANTS: Record<Variant, string> = {
  primary: "btn-primary bg-accent px-4 text-white hover:bg-accent-deep",
  secondary: "btn-secondary border border-edge bg-surface px-4 text-ink hover:bg-wash",
  quiet: "-mx-2 px-2 text-accent underline decoration-1 underline-offset-4 hover:bg-wash hover:decoration-2",
  danger: "border border-danger bg-surface px-4 text-danger hover:bg-danger-wash",
  light: "bg-white px-4 text-accent-deep hover:bg-accent-soft",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  pending?: boolean;
  children: ReactNode;
}

export function Button({ variant = "primary", pending = false, className = "", children, ...props }: ButtonProps) {
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || pending}
      aria-busy={pending || undefined}
      className={`${BASE} ${VARIANTS[variant]} ${className}`}
    >
      {pending && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant = "primary", className = "", ...props }: LinkProps & { variant?: Variant }) {
  return <Link {...props} className={`${BASE} ${VARIANTS[variant]} ${className}`} />;
}
