import * as React from "react";

import { cn } from "@/lib/utils";

/** Underlined editorial input. Large type, one rule, no box. */
function Input({ className, type, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      type={type}
      className={cn(
        "h-14 w-full border-b border-ink/25 bg-transparent text-xl text-ink placeholder:text-muted/70",
        "transition-colors focus:border-ink focus:outline-none aria-[invalid=true]:border-accent",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
