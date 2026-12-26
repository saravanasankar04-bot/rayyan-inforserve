"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  Download,
  IndianRupee,
  RefreshCw,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, KpiCard, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, downloadFile, extractResults } from "@/lib/api";
import { formatDateTime, formatINR, humanize } from "@/lib/format";

const PERIODS = ["daily", "weekly", "monthly", "quarterly", "yearly"];
const PIE_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444", "#0ea5e9", "#8b5cf6"];

export default function DashboardPage() {
  const [period, setPeriod] = useState("monthly");
  const [data, setData] = useState<any>(null);
  const [findings, setFindings] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [auditing, setAuditing] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function loadAll(p = period) {
    setLoading(true);
    try {
      const [dash, fRes, tRes] = await Promise.all([
        apiFetch(`/analytics/dashboard/?period=${p}`),
        apiFetch("/ai/findings/?status=open").catch(() => ({ results: [] })),
        apiFetch("/tasks/?overdue=true").catch(() => ({ results: [] })),
      ]);
      setData(dash);
      setFindings(extractResults(fRes).slice(0, 5));
      setTasks(extractResults(tRes).slice(0, 5));
    } catch (e: any) {
      setToast({ msg: e.message || "Failed to load dashboard", type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll(period);
  }, [period]);

  async function handleRunAudit() {
    setAuditing(true);
    try {
      const res = await apiFetch("/ai/run-audit/", { method: "POST" });
      setToast({
        msg: `AI Audit complete: ${res.new_findings_created} new, ${res.total_open_findings} open findings.`,
        type: "success",
      });
      await loadAll(period);
    } catch (e: any) {
      setToast({ msg: e.message || "Audit failed", type: "error" });
    } finally {
      setAuditing(false);
    }
  }

  const k = data?.kpis;

  return (
    <AppShell>
      <PageHeader
        title="Executive Command Center"
        subtitle="Real-time customer, financial, operational, and AI-audited business intelligence."
        actions={
          <>
            <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 shadow-sm">
              {PERIODS.map((p) => (
                <button
                  key={p}
                  onClick={() => setPeriod(p)}
                  className={`px-2.5 py-1.5 rounded-md text-xs font-medium capitalize transition ${
                    period === p
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <button
              onClick={handleRunAudit}
              disabled={auditing}
              className="btn-primary"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${auditing ? "animate-spin" : ""}`} />
              {auditing ? "Auditing..." : "Run AI Audit"}
            </button>
            <button
              onClick={() => downloadFile(`/analytics/export/pdf/?period=${period}`, `report_${period}.pdf`)}
              className="btn-secondary"
            >
              <Download className="w-3.5 h-3.5" />
              PDF
            </button>
          </>
        }
      />

      {loading || !data ? (
        <Spinner />
      ) : (
        <div className="space-y-6">
          {/* KPI Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <KpiCard
              label="All-Time Billed Revenue"
              value={formatINR(k.all_time_billed, true)}
              delta={k.billed_revenue.delta_pct}
              sub={`${formatINR(k.billed_revenue.value, true)} this ${period}`}
              icon={IndianRupee}
              accent="indigo"
            />
            <KpiCard
              label="Collected Cashflow"
              value={formatINR(k.all_time_collected, true)}
              delta={k.collected_revenue.delta_pct}
              sub={`Net period profit: ${formatINR(k.net_profit, true)}`}
              icon={Wallet}
              accent="emerald"
            />
            <KpiCard
              label="Outstanding Receivables"
              value={formatINR(k.total_outstanding, true)}
              sub={`${formatINR(k.total_overdue, true)} overdue`}
              icon={AlertTriangle}
              accent={k.total_overdue > 0 ? "amber" : "slate"}
            />
            <KpiCard
              label="AI Risk Findings"
              value={k.open_ai_findings}
              sub={`${k.critical_ai_findings} high/critical · ${k.overdue_tasks} overdue tasks`}
              icon={BrainCircuit}
              accent={k.critical_ai_findings > 0 ? "rose" : "indigo"}
            />
          </div>

          {/* Secondary Metric Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="card px-4 py-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Customers</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">{k.total_customers}</div>
              </div>
              <span className="text-xs font-semibold text-emerald-600">{k.active_customers} active</span>
            </div>
            <div className="card px-4 py-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Documents</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">{k.total_documents}</div>
              </div>
              <span className="text-xs text-slate-500">Versioned Vault</span>
            </div>
            <div className="card px-4 py-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Open Complaints</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">{k.open_complaints}</div>
              </div>
              <span className="text-xs font-semibold text-amber-600">SLA Tracking</span>
            </div>
            <div className="card px-4 py-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Pending Tasks</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">{k.pending_tasks}</div>
              </div>
              <span className="text-xs font-semibold text-rose-600">{k.overdue_tasks} overdue</span>
            </div>
          </div>

          {/* Main Charts Row */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
            <div className="card p-5 xl:col-span-8">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Revenue, Collections & Expenses</h2>
                  <p className="text-xs text-slate-500">6-month financial performance trajectory</p>
                </div>
                <TrendingUp className="w-4 h-4 text-indigo-500" />
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.monthly_trend}>
                    <defs>
                      <linearGradient id="gBilled" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="gColl" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} tickFormatter={(v) => `₹${(v / 100000).toFixed(0)}L`} />
                    <Tooltip formatter={(val: any) => formatINR(val)} contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Area type="monotone" dataKey="billed" name="Billed" stroke="#4f46e5" strokeWidth={2} fill="url(#gBilled)" />
                    <Area type="monotone" dataKey="collected" name="Collected" stroke="#10b981" strokeWidth={2} fill="url(#gColl)" />
                    <Area type="monotone" dataKey="expenses" name="Expenses" stroke="#f59e0b" strokeWidth={2} fill="none" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5 xl:col-span-4">
              <div className="mb-4">
                <h2 className="text-sm font-semibold text-slate-900">Receivables Aging</h2>
                <p className="text-xs text-slate-500">Outstanding invoice balance by age bucket</p>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.aging_buckets}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} />
                    <Tooltip formatter={(val: any) => formatINR(val)} contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }} />
                    <Bar dataKey="amount" name="Balance Due" radius={[6, 6, 0, 0]}>
                      {data.aging_buckets.map((_: any, idx: number) => (
                        <Cell key={idx} fill={["#10b981", "#6366f1", "#f59e0b", "#ef4444"][idx % 4]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Bottom Panels: AI Findings + Overdue Tasks + Top Customers */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
            <div className="card p-5 xl:col-span-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                    <BrainCircuit className="w-4 h-4 text-indigo-600" />
                    Priority AI Audit Findings
                  </h2>
                  <p className="text-xs text-slate-500">Flagged anomalies awaiting human review & approval</p>
                </div>
                <Link href="/ai-intelligence" className="text-xs font-semibold text-indigo-600 hover:underline flex items-center gap-1">
                  Review all <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
              {findings.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500 flex flex-col items-center gap-2">
                  <CheckCircle2 className="w-6 h-6 text-emerald-500" />
                  All clear — no open AI audit findings!
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {findings.map((f) => (
                    <Link
                      key={f.id}
                      href="/ai-intelligence"
                      className="py-3 flex items-start justify-between gap-3 hover:bg-slate-50/70 px-2 rounded-lg transition"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-slate-800 truncate">{f.title}</div>
                        <div className="text-[11px] text-slate-500 mt-0.5 line-clamp-1">{f.explanation}</div>
                      </div>
                      <Badge value={f.severity} />
                    </Link>
                  ))}
                </div>
              )}
            </div>

            <div className="card p-5 xl:col-span-3">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <CalendarClock className="w-4 h-4 text-amber-500" />
                  Overdue Tasks
                </h2>
                <Link href="/tasks" className="text-xs font-semibold text-indigo-600 hover:underline">View</Link>
              </div>
              {tasks.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500">No overdue tasks 🎉</div>
              ) : (
                <div className="space-y-3">
                  {tasks.map((t) => (
                    <div key={t.id} className="rounded-lg border border-amber-200/70 bg-amber-50/40 p-2.5">
                      <div className="text-xs font-semibold text-slate-800 line-clamp-1">{t.title}</div>
                      <div className="text-[11px] text-slate-500 mt-1 flex items-center justify-between">
                        <span>{t.assigned_to_name}</span>
                        <span className="text-rose-600 font-medium">{formatDateTime(t.due_at).split(",")[0]}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card p-5 xl:col-span-3">
              <div className="mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Expense Mix</h2>
                <p className="text-xs text-slate-500">Spend distribution by category</p>
              </div>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.expense_by_category}
                      dataKey="amount"
                      nameKey="category"
                      innerRadius={45}
                      outerRadius={72}
                      paddingAngle={3}
                    >
                      {data.expense_by_category.map((_: any, idx: number) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val: any, name: any) => [formatINR(val), humanize(name)]} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Top Customers Table */}
          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Users className="w-4 h-4 text-slate-500" />
                <h2 className="text-sm font-semibold text-slate-900">Top Customers by Billed Revenue</h2>
              </div>
              <Link href="/customers" className="text-xs font-semibold text-indigo-600 hover:underline flex items-center gap-1">
                All customers <ArrowRight className="w-3 h-3" />
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="table-th">Customer ID</th>
                    <th className="table-th">Account</th>
                    <th className="table-th">Tier</th>
                    <th className="table-th">Status</th>
                    <th className="table-th text-right">Total Billed</th>
                    <th className="table-th text-right">Outstanding</th>
                  </tr>
                </thead>
                <tbody>
                  {data.top_customers.map((c: any) => (
                    <tr key={c.id} className="hover:bg-slate-50/70 transition">
                      <td className="table-td font-mono text-xs text-slate-500">{c.customer_code}</td>
                      <td className="table-td font-semibold text-slate-900">
                        <Link href={`/customers/${c.id}`} className="hover:text-indigo-600">
                          {c.display_name}
                        </Link>
                      </td>
                      <td className="table-td"><Badge value={c.category} /></td>
                      <td className="table-td"><Badge value={c.status} /></td>
                      <td className="table-td text-right font-semibold tabular-nums">{formatINR(c.billed)}</td>
                      <td className="table-td text-right tabular-nums text-amber-700 font-medium">{formatINR(c.outstanding)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
