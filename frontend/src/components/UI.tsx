"use client";

import React from "react";
import { X } from "lucide-react";
import { humanize, statusBadgeClass } from "@/lib/format";

export function Badge({
  value,
  className = "",
}: {
  value: string;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-wide whitespace-nowrap ${statusBadgeClass(
        value
      )} ${className}`}
    >
      {humanize(value)}
    </span>
  );
}

export function KpiCard({
  label,
  value,
  sub,
  delta,
  icon: Icon,
  accent = "indigo",
}: {
  label: string;
  value: string | number;
  sub?: string;
  delta?: number;
  icon?: any;
  accent?: "indigo" | "emerald" | "amber" | "rose" | "slate";
}) {
  const accentMap = {
    indigo: "bg-indigo-50 text-indigo-600",
    emerald: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
    rose: "bg-rose-50 text-rose-600",
    slate: "bg-slate-100 text-slate-600",
  };
  return (
    <div className="card p-5 flex flex-col justify-between gap-3 hover:border-slate-300/80 transition">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          {label}
        </span>
        {Icon && (
          <div className={`p-2 rounded-lg ${accentMap[accent]}`}>
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
      <div>
        <div className="text-2xl font-bold text-slate-900 tabular-nums tracking-tight">
          {value}
        </div>
        <div className="mt-1 flex items-center gap-2 text-xs text-slate-500">
          {typeof delta === "number" && (
            <span
              className={`font-semibold tabular-nums ${
                delta > 0
                  ? "text-emerald-600"
                  : delta < 0
                  ? "text-rose-600"
                  : "text-slate-500"
              }`}
            >
              {delta > 0 ? `+${delta}%` : `${delta}%`}
            </span>
          )}
          {sub && <span className="truncate">{sub}</span>}
        </div>
      </div>
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
  wide = false,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 backdrop-blur-[2px] p-4">
      <div
        className={`w-full ${
          wide ? "max-w-3xl" : "max-w-lg"
        } max-h-[90vh] flex flex-col rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden`}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 bg-slate-50/70">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
          {title}
        </h1>
        {subtitle && (
          <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
}: {
  icon?: any;
  title: string;
  description?: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
      {Icon && (
        <div className="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mb-3">
          <Icon className="w-6 h-6" />
        </div>
      )}
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      {description && (
        <p className="text-xs text-slate-500 mt-1 max-w-sm">{description}</p>
      )}
    </div>
  );
}

export function Spinner() {
  return (
    <div className="flex items-center justify-center py-16">
      <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-200 border-t-indigo-600" />
    </div>
  );
}

export function Toast({
  message,
  type = "success",
  onClose,
}: {
  message: string;
  type?: "success" | "error";
  onClose: () => void;
}) {
  if (!message) return null;
  return (
    <div className="fixed bottom-5 right-5 z-[60]">
      <div
        className={`flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium shadow-lg border ${
          type === "error"
            ? "bg-rose-600 text-white border-rose-500"
            : "bg-slate-900 text-white border-slate-800"
        }`}
      >
        <span>{message}</span>
        <button onClick={onClose} className="opacity-70 hover:opacity-100">
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
