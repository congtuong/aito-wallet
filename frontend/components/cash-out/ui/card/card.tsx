import * as React from "react"

import { cn } from "@/components/parts/helpers/utils"
import { cva, type VariantProps } from "class-variance-authority"

const cardVariants = cva(
  "text-card-foreground transition-colors",
  {
    variants: {
      variant: {
        default: "rounded-lg border bg-card shadow-sm",
        glass: "rounded-lg border border-border/40 bg-card/60 backdrop-blur-md supports-[backdrop-filter]:bg-card/50",
        elevated: "rounded-lg border bg-card shadow-lg",
        "glow-primary": "rounded-lg border border-primary/20 bg-card shadow-glow-primary",
        "glow-accent": "rounded-lg border border-accent/20 bg-card shadow-glow-accent",
      },
    },
    defaultVariants: { variant: "default" },
  },
)

export interface CardProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof cardVariants> {}

function Card({ className, variant, ...props }: CardProps) {
  return (
    <div
      data-slot="card"
      data-variant={variant ?? "default"}
      className={cn(cardVariants({ variant }), className)}
      {...props}
    />
  )
}

function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("flex flex-col space-y-1.5 p-4", className)} {...props} />
  )
}

function CardTitle({
  className,
  as: Tag = "h3",
  ...props
}: React.HTMLAttributes<HTMLHeadingElement> & { as?: "h1" | "h2" | "h3" | "h4" }) {
  return (
    <Tag
      className={cn("font-semibold leading-none tracking-tight", className)}
      {...props}
    />
  )
}

function CardDescription({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p className={cn("text-sm text-muted-foreground", className)} {...props} />
  )
}

function CardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-6 pt-0", className)} {...props} />
}

function CardFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("flex items-center p-6 pt-0", className)} {...props} />
  )
}

export { Card, CardHeader, CardFooter, CardTitle, CardDescription, CardContent, cardVariants }
