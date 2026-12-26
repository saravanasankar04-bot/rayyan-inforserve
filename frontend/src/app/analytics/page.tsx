"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Download, ExternalLink, FileSpreadsheet } from "lucide-react";
import AppShell from "@/components/AppShell";
import { KpiCard, PageHeader, Spinner, Toast } from "@/components/UI";
import { METABASE_URL, apiFetch, downloadFile } from "@/lib/api";
import { formatINR } from "@/lib/format";

const PERIODS = ["daily", "weekly", "monthly", "quarterly", "yearly"];

export default function AnalyticsPage() {
  const [period, setPeriod] = useState("monthly");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function load(p = period) {
    setLoading(true);
    try {
      const res = await apiFetch(`/analytics/dashboard/?period=${p}`);
      setData(res);
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(period);
  }, [period]);

  const k = data?.kpis;

  return (
    <AppShell>
      <PageHeader
        title="Analytics, Reports & BI Exports"
        subtitle="Period-over-period comparisons, revenue vs expenses, customer growth, employee KPIs & Metabase SQL views."
        actions={
          <>
            <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
              {PERIODS.map((p) => (
                <button
                  key={p}
                  onClick={() => setPeriod(p)}
                  className={`px-2.5 py-1.5 rounded-md text-xs font-medium capitalize transition ${
                    period === p ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <button onClick={() => downloadFile(`/analytics/export/excel/?period=${period}`, `rayyan_report_${period}.xlsx`)} className="btn-secondary">
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Excel
            </button>
            <button onClick={() => downloadFile(`/analytics/export/pdf/?period=${period}`, `rayyan_report_${period}.pdf`)} className="btn-primary">
              <Download className="w-4 h-4" /> Export PDF
            </button>
          </>
        }
      />

      {loading || !data ? (
        <Spinner />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <KpiCard label="Period Billed Revenue" value={formatINR(k.billed_revenue.value, true)} delta={k.billed_revenue.delta_pct} sub="vs prior period" accent="indigo" />
            <KpiCard label="Period Collections" value={formatINR(k.collected_revenue.value, true)} delta={k.collected_revenue.delta_pct} sub="vs prior period" accent="emerald" />
            <KpiCard label="Period Expenses" value={formatINR(k.expenses.value, true)} delta={k.expenses.delta_pct} sub="vs prior period" accent="amber" />
            <KpiCard label="New Customers" value={k.new_customers.value} delta={k.new_customers.delta_pct} sub={`${k.total_customers} total accounts`} accent="slate" />
          </div>

          <div className="grid lg:grid-cols-2 gap-5">
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-1">Profitability Comparison</h2>
              <p className="text-xs text-slate-500 mb-4">Collected revenue vs expenses vs net operating profit</p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.monthly_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} tickFormatter={(v) => `₹${(v / 100000).toFixed(0)}L`} />
                    <Tooltip formatter={(val: any) => formatINR(val)} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="collected" name="Collected" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="expenses" name="Expenses" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="profit" name="Net Profit" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-1">Customer Growth Curve</h2>
              <p className="text-xs text-slate-500 mb-4">Cumulative active customer footprint over 6 months</p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.monthly_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} allowDecimals={false} />
                    <Tooltip />
                    <Line type="monotone" dataKey="customers" name="Total Customers" stroke="#4f46e5" strokeWidth={2.5} dot={{ r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Employee Activity & Execution Metrics</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.employee_performance}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} allowDecimals={false} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="customers" name="Customers" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="completed_tasks" name="Completed Tasks" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="overdue_tasks" name="Overdue Tasks" fill="#ef4444" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="interactions" name="Interactions" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-gradient-to-r from-slate-900 to-indigo-950 text-white border-0">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <BarChart3 className="w-4 h-4 text-indigo-300" />
                Metabase SQL Business Intelligence Workspace
              </div>
              <p className="text-xs text-slate-300 max-w-2xl">
                Pre-configured PostgreSQL views (<code className="text-indigo-200">vw_monthly_revenue_expenses</code>,{" "}
                <code className="text-indigo-200">vw_customer_ltv</code>,{" "}
                <code className="text-indigo-200">vw_employee_workload</code>) are ready in{" "}
                <code className="text-indigo-200">infrastructure/sql/metabase_views.sql</code> for self-service BI dashboards in Docker.
              </p>
            </div>
            <a href={METABASE_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-lg bg-white/10 hover:bg-white/20 px-4 py-2 text-xs font-semibold transition shrink-0">
              Open Metabase <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
