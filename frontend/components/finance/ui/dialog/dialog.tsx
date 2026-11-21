import * as React from "react"
import { createPortal } from "react-dom"
import { cn } from "@/components/parts/helpers/utils"
import { Slot } from "@radix-ui/react-slot"
import { X } from "lucide-react"

interface DialogProps {
  open?: boolean
  onOpenChange?: (open: boolean) => void
  children: React.ReactNode
}

const Dialog = ({ open, onOpenChange, children }: DialogProps) => {
  return (
    <>
      {React.Children.map(children, child => {
        if (React.isValidElement(child)) {
          return React.cloneElement(child as React.ReactElement<Record<string, unknown>>, {
            open,
            onOpenChange,
          })
        }
        return child
      })}
    </>
  )
}

interface DialogTriggerProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  asChild?: boolean
  onOpenChange?: (open: boolean) => void
}

const DialogTrigger = React.forwardRef<
  HTMLButtonElement,
  DialogTriggerProps
>(({ className, onClick, asChild, onOpenChange, ...props }, ref) => {
  const Comp = asChild ? Slot : "button"

  return (
    <Comp
      ref={ref}
      className={cn(className)}
      onClick={(e) => {
        onOpenChange?.(true)
        onClick?.(e)
      }}
      {...props}
    />
  )
})
DialogTrigger.displayName = "DialogTrigger"

interface DialogContentProps extends React.HTMLAttributes<HTMLDivElement> {
  open?: boolean
  onOpenChange?: (open: boolean) => void
  /** Show the top-right close button. Default true: a dialog that grows past
   *  the viewport on a phone leaves no backdrop to tap. */
  showCloseButton?: boolean
}

const DialogContent = React.forwardRef<
  HTMLDivElement,
  DialogContentProps
>(({ className, children, open, onOpenChange, showCloseButton = true, ...props }, forwardedRef) => {
  const [shouldRender, setShouldRender] = React.useState(false)
  const [visible, setVisible] = React.useState(false)
  const [mounted, setMounted] = React.useState(false)
  const panelRef = React.useRef<HTMLDivElement | null>(null)

  // The forwarded ref may be a callback, and may be null. Keep our own
  // object for the focus trap and hand the node on to whoever asked.
  const setRef = React.useCallback(
    (node: HTMLDivElement | null) => {
      panelRef.current = node
      if (typeof forwardedRef === "function") forwardedRef(node)
      else if (forwardedRef) forwardedRef.current = node
    },
    [forwardedRef]
  )

  React.useEffect(() => {
    setMounted(true)
  }, [])

  React.useEffect(() => {
    if (open) {
      setShouldRender(true)
      const raf = requestAnimationFrame(() => {
        requestAnimationFrame(() => setVisible(true))
      })
      return () => cancelAnimationFrame(raf)
    } else if (shouldRender) {
      setVisible(false)
      const timer = setTimeout(() => setShouldRender(false), 500)
      return () => clearTimeout(timer)
    }
  }, [open]) // eslint-disable-line react-hooks/exhaustive-deps

  React.useEffect(() => {
    if (!shouldRender) return
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = "hidden"
    return () => {
      document.body.style.overflow = prevOverflow
    }
  }, [shouldRender])

  // Escape closes the dialog. A modal that cannot be dismissed with the
  // keyboard traps people inside it.
  React.useEffect(() => {
    if (!open) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation()
        onOpenChange?.(false)
      }
    }
    document.addEventListener("keydown", onKeyDown)
    return () => document.removeEventListener("keydown", onKeyDown)
  }, [open, onOpenChange])

  // Keep focus inside the dialog while it is open, and give it back to
  // whatever opened it on close.
  //
  // ``shouldRender`` is a dependency on purpose: a dialog that mounts
  // already open (its state starts as open, rather than opening later)
  // runs this effect once while the panel is still unrendered — the
  // ref is null and the effect bails. Without the extra dependency it
  // would never run again, and the dialog would never take the focus:
  // the keystrokes meant for its input went to whatever was focused
  // before, which is how a PIN typed into a modal ended up in the
  // search box behind it.
  React.useEffect(() => {
    if (!open) return
    const node = panelRef.current
    if (!node) return
    const previous = document.activeElement as HTMLElement | null
    const focusables = () => {
      const all = Array.from(
        node.querySelectorAll<HTMLElement>(
          'a[href],button:not([disabled]),textarea:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])'
        ),
      )
      // Prefer the ones that are actually on screen — a collapsed
      // section's controls should not take the focus. When nothing can
      // be measured (no layout engine), fall back to all of them:
      // focusing a real control beats focusing nothing.
      const visible = all.filter(
        el => el.offsetParent !== null || el === document.activeElement,
      )
      return visible.length > 0 ? visible : all
    }

    const first = focusables()[0]
    first?.focus()

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return
      const items = focusables()
      if (items.length === 0) return
      const firstItem = items[0]
      const lastItem = items[items.length - 1]
      if (e.shiftKey && document.activeElement === firstItem) {
        e.preventDefault()
        lastItem.focus()
      } else if (!e.shiftKey && document.activeElement === lastItem) {
        e.preventDefault()
        firstItem.focus()
      }
    }
    node.addEventListener("keydown", onKeyDown)
    return () => {
      node.removeEventListener("keydown", onKeyDown)
      previous?.focus?.()
    }
  }, [open, shouldRender])

  if (!mounted || (!open && !shouldRender)) return null

  const content = (
    <div className="fixed inset-0 z-[500] flex items-center justify-center p-4">
      <div
        className={cn(
          "fixed inset-0 bg-black/60 backdrop-blur-sm transition-opacity duration-300",
          visible ? "opacity-100" : "opacity-0"
        )}
        onClick={() => onOpenChange?.(false)}
      />
      <div
        ref={setRef}
        role="dialog"
        aria-modal="true"
        className={cn(
          "relative z-[501] bg-background shadow-2xl rounded-lg w-full max-w-[56rem] border border-border p-4 transition-[opacity,transform] duration-300 overscroll-contain",
          visible ? "opacity-100 scale-100" : "opacity-0 scale-95",
          className
        )}
        {...props}
      >
        {children}
        {showCloseButton && (
          <button
            type="button"
            onClick={() => onOpenChange?.(false)}
            aria-label="Close"
            className="absolute top-3 right-3 z-10 inline-flex h-8 w-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  )

  return createPortal(content, document.body)
})
DialogContent.displayName = "DialogContent"

const DialogHeader = ({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) => {
  return (
    <div
      className={cn("flex flex-col space-y-1.5 text-center sm:text-left", className)}
      {...props}
    />
  )
}
DialogHeader.displayName = "DialogHeader"

const DialogTitle = React.forwardRef<
  HTMLHeadingElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => {
  return (
    <h2
      ref={ref}
      className={cn("text-lg font-semibold leading-none tracking-tight", className)}
      {...props}
    />
  )
})
DialogTitle.displayName = "DialogTitle"

const DialogDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => {
  return (
    <p
      ref={ref}
      className={cn("text-sm text-muted-foreground", className)}
      {...props}
    />
  )
})
DialogDescription.displayName = "DialogDescription"

const DialogFooter = ({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) => {
  return (
    <div
      className={cn(
        "flex flex-col-reverse sm:flex-row sm:justify-end sm:space-x-2",
        className
      )}
      {...props}
    />
  )
}
DialogFooter.displayName = "DialogFooter"

export {
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
}
