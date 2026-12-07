"use client";

import type { ReactNode } from "react";
import { Inbox } from "lucide-react";
import { Button } from "@/components/ui/Button";

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  actionDisabled?: boolean;
  icon?: ReactNode;
}

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
  actionDisabled = false,
  icon,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-start gap-2.5 rounded-lg border border-dashed border-borderSubtle bg-elevated/60 p-4 text-xs">
      <div className="flex items-center gap-2 text-slate-200">
        <span className="text-sky-400">{icon ?? <Inbox className="h-4 w-4" />}</span>
        <h3 className="font-semibold">{title}</h3>
      </div>
      <p className="leading-relaxed text-slate-400">{description}</p>
      {actionLabel && onAction && (
        <Button variant="primary" onClick={onAction} disabled={actionDisabled}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
