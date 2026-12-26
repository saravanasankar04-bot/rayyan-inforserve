export function formatINR(value: number | string | null | undefined, compact = false): string {
  const num = Number(value || 0);
  if (Number.isNaN(num)) return "₹0";
  if (compact) {
    const abs = Math.abs(num);
    if (abs >= 10000000) return `₹${(num / 10000000).toFixed(2)} Cr`;
    if (abs >= 100000) return `₹${(num / 100000).toFixed(2)} L`;
    if (abs >= 1000) return `₹${(num / 1000).toFixed(1)} K`;
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: num % 1 === 0 ? 0 : 2,
  }).format(num);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatBytes(bytes: number): string {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function statusBadgeClass(status: string): string {
  const s = (status || "").toLowerCase();
  if (["active", "paid", "completed", "approved", "resolved", "healthy", "valid"].includes(s)) {
    return "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20";
  }
  if (["lead", "sent", "in_progress", "pending", "medium", "info", "investigating"].includes(s)) {
    return "bg-indigo-50 text-indigo-700 ring-1 ring-inset ring-indigo-600/20";
  }
  if (["partially_paid", "at_risk", "warning", "high", "urgent", "open"].includes(s)) {
    return "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-600/20";
  }
  if (["overdue", "critical", "churned", "cancelled", "failed", "dismissed"].includes(s)) {
    return "bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-600/20";
  }
  return "bg-slate-100 text-slate-600 ring-1 ring-inset ring-slate-500/15";
}

export function humanize(text: string): string {
  return (text || "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
