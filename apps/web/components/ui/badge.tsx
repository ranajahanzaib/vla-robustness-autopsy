import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center gap-1 rounded px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.08em]", {
  variants: {
    variant: {
      default: "bg-muted text-muted-foreground",
      success: "bg-emerald-500/10 text-emerald-400",
      warning: "bg-amber-500/10 text-amber-300",
      danger: "bg-rose-500/10 text-rose-300",
      info: "bg-cyan-500/10 text-cyan-300",
      violet: "bg-violet-500/10 text-violet-300",
    },
  },
  defaultVariants: { variant: "default" },
});

export function Badge({ className, variant, ...props }: HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
