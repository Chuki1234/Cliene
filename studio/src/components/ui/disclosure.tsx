"use client"

import * as React from "react"
import { Collapsible as CollapsiblePrimitive } from "radix-ui"
import { ChevronRightIcon } from "lucide-react"
import { cn } from "@/lib/utils"

/** Cliene's own open / close block (instead of the browser's <details>/<summary> widget and its marker). */
function Disclosure({ summary, children, className, summaryClassName, defaultOpen = false, toggleId, ...rest }: {
  summary: React.ReactNode
  children: React.ReactNode
  className?: string
  summaryClassName?: string
  defaultOpen?: boolean
  toggleId?: string
} & Omit<React.ComponentProps<"div">, "children">) {
  return (
    <CollapsiblePrimitive.Root defaultOpen={defaultOpen} className={cn("group/disclosure", className)} {...rest}>
      <CollapsiblePrimitive.Trigger
        data-swarm-id={toggleId}
        data-swarm-role={toggleId ? "button" : undefined}
        className={cn(
          "flex w-full items-center gap-2 rounded-md text-left outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50",
          summaryClassName
        )}
      >
        <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-fg-3 transition-transform duration-200 group-data-[state=open]/disclosure:rotate-90 motion-reduce:transition-none" />
        <span className="min-w-0 flex-1">{summary}</span>
      </CollapsiblePrimitive.Trigger>
      <CollapsiblePrimitive.Content>{children}</CollapsiblePrimitive.Content>
    </CollapsiblePrimitive.Root>
  )
}

export { Disclosure }
