import type { AnchorHTMLAttributes } from "react";

type Variant = "primary" | "secondary";

interface LinkButtonProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  variant?: Variant;
  small?: boolean;
}

/** A real link styled as a button: navigation stays a link for keyboards and readers. */
export function LinkButton({ variant = "primary", small = false, className = "", ...props }: LinkButtonProps) {
  const classes = `btn btn--${variant}${small ? " btn--small" : ""}${className ? ` ${className}` : ""}`;
  return <a className={classes} {...props} />;
}
