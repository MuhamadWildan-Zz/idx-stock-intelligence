"use client";

import type { ReactNode } from "react";

interface CardProps {
  title?: string;
  subtitle?: string;
  icon?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function Card({
  title,
  subtitle,
  icon,
  action,
  children,
  className = "",
}: CardProps) {
  return (
    <section
      className={`rounded-xl border border-borderSubtle bg-surface p-4 sm:p-5 ${className}`}
    >
      {(title || action) && (
        <div className="mb-3.5 flex flex-wrap items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            {icon && <span className="mt-0.5 text-sky-400">{icon}</span>}
            <div>
              {title && (
                <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
              )}
              {subtitle && (
                <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>
              )}
            </div>
          </div>
          {action && <div className="flex items-center gap-2">{action}</div>}
        </div>
      )}
      {children}
    </section>
  );
}
