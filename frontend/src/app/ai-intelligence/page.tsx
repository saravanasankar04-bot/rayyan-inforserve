"use client";

import React, { useEffect, useState } from "react";
import {
  BrainCircuit,
  CheckCircle2,
  FileBarChart2,
  RefreshCw,
  Sparkles,
  XCircle,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, EmptyState, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, extractResults, getStoredUser } from "@/lib/api";
import { formatDateTime, humanize } from "@/lib/format";

export default function AIIntelligencePage() {
  const [tab, setTab] = useState<"findings" | "reports">("findings");
  const [findings, setFindings] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [statusFilter, setStatusFilter] = useState("open");
  const [sevFilter, setSevFilter] = useState("");
  const [selected, setSelected] = useState<any>(null);
  const [note, setNote] = useState("");
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });
  const user = getStoredUser();
  const canApprove = user?.role === "admin" || user?.role === "manager";

  async function load() {
    setLoading(true);
    try {
      const q = new URLSearchParams();
      if (statusFilter) q.set("status", statusFilter);
      if (sevFilter) q.set("severity", sevFilter);
      const [fRes, rRes] = await Promise.all([
        apiFetch(`/ai/findings/?${q.toString()}`),
        apiFetch("/ai/reports/"),
      ]);
      setFindings(extractResults(fRes));
      setReports(extractResults(rRes));
    } catch (e: any) {
      setToast({ msg: e.message || "Access restricted or failed to load AI findings.", type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [statusFilter, sevFilter]);

  async function runAudit() {
    setRunning(true);
    try {
      const res = await apiFetch("/ai/run-audit/", { method: "POST" });
      setToast({ msg: `Audit scanned ${res.rules_evaluated} rule suites — ${res.new_findings_created} new, ${res.total_open_findings} open.`, type: "success" });
      load();
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    } finally {
      setRunning(false);
    }
  }

  async function generateReport() {
    setGenerating(true);
    try {
      await apiFetch("/ai/reports/", { method: "POST", body: JSON.stringify({ report_type: "on_demand" }) });
      setToast({ msg: "New AI Business Intelligence Report generated.", type: "success" });
      setTab("reports");
      load();
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    } finally {
      setGenerating(false);
    }
  }

  async function submitReview(decision: "approved" | "dismissed" | "resolved") {
    if (!selected) return;
    try {
      await apiFetch(`/ai/findings/${selected.id}/review/`, {
        method: "POST",
        body: JSON.stringify({ decision, note }),
      });
      setSelected(null);
      setNote("");
      setToast({ msg: `Finding marked as ${decision}. Decision logged to tamper-resistant audit chain.`, type: "success" });
      load();
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="AI Business Intelligence & Auditing"
        subtitle="Automated anomaly detection, evidence-backed risk explanations, periodic AI reports, and human-approved remediation."
        actions={
          <>
            <button onClick={generateReport} disabled={generating} className="btn-secondary">
              <FileBarChart2 className="w-4 h-4 text-indigo-600" />
              {generating ? "Generating..." : "Generate AI Report"}
            </button>
            <button onClick={runAudit} disabled={running} className="btn-primary">
              <RefreshCw className={`w-4 h-4 ${running ? "animate-spin" : ""}`} />
              {running ? "Scanning Data..." : "Run AI Audit Now"}
            </button>
          </>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          <button onClick={() => setTab("findings")} className={`px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${tab === "findings" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"}`}>
            Audit Findings ({findings.length})
          </button>
          <button onClick={() => setTab("reports")} className={`px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${tab === "reports" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"}`}>
            Periodic AI Reports ({reports.length})
          </button>
        </div>

        {tab === "findings" && (
          <div className="flex gap-2">
            <select className="input w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="open">Pending Review</option>
              <option value="approved">Approved</option>
              <option value="resolved">Resolved</option>
              <option value="dismissed">Dismissed</option>
            </select>
            <select className="input w-36" value={sevFilter} onChange={(e) => setSevFilter(e.target.value)}>
              <option value="">All Severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        )}
      </div>

      {loading ? (
        <Spinner />
      ) : tab === "findings" ? (
        findings.length === 0 ? (
          <div className="card">
            <EmptyState icon={BrainCircuit} title="No findings match these filters" description="Run an AI audit scan or switch status filters to inspect past decisions." />
          </div>
        ) : (
          <div className="space-y-3">
            {findings.map((f) => (
              <div key={f.id} className="card p-5 hover:border-indigo-300/80 transition flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge value={f.severity} />
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-[11px] font-medium text-slate-600">{humanize(f.category)}</span>
                    <Badge value={f.status} />
                    <span className="text-[11px] text-slate-400">Confidence {Math.round(Number(f.confidence) * 100)}%</span>
                  </div>
                  <h3 className="text-sm font-bold text-slate-900">{f.title}</h3>
                  <p className="text-xs text-slate-600 leading-relaxed max-w-4xl">{f.explanation}</p>
                  {f.reviewed_by_name && (
                    <p className="text-[11px] text-emerald-700 font-medium">
                      Reviewed by {f.reviewed_by_name} on {formatDateTime(f.reviewed_at)}{f.review_note ? ` — "${f.review_note}"` : ""}
                    </p>
                  )}
                </div>
                <button onClick={() => { setSelected(f); setNote(f.review_note || ""); }} className="btn-secondary shrink-0">
                  Inspect Evidence & Review
                </button>
              </div>
            ))}
          </div>
        )
      ) : (
        <div className="space-y-5">
          {reports.length === 0 ? (
            <div className="card"><EmptyState icon={FileBarChart2} title="No AI reports generated yet" /></div>
          ) : (
            reports.map((r) => (
              <div key={r.id} className="card p-6 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-indigo-600" />
                      <h3 className="text-base font-bold text-slate-900">{r.period_label}</h3>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Generated {formatDateTime(r.created_at)} · Engine: <code className="text-indigo-700">{r.generated_by_ai}</code> · By {r.created_by_name}
                    </p>
                  </div>
                  <Badge value={r.report_type} />
                </div>
                <p className="text-sm text-slate-700 leading-relaxed">{r.executive_summary}</p>
                <div className="grid md:grid-cols-3 gap-4">
                  <div className="rounded-xl bg-emerald-50/60 border border-emerald-100 p-4">
                    <div className="text-xs font-bold uppercase text-emerald-800 mb-2">Key Highlights</div>
                    <ul className="space-y-1.5 text-xs text-emerald-900 list-disc pl-4">
                      {(r.highlights || []).map((h: string, i: number) => <li key={i}>{h}</li>)}
                    </ul>
                  </div>
                  <div className="rounded-xl bg-rose-50/60 border border-rose-100 p-4">
                    <div className="text-xs font-bold uppercase text-rose-800 mb-2">Risks Flagged</div>
                    <ul className="space-y-1.5 text-xs text-rose-900 list-disc pl-4">
                      {(r.risks || []).map((h: string, i: number) => <li key={i}>{h}</li>)}
                    </ul>
                  </div>
                  <div className="rounded-xl bg-indigo-50/60 border border-indigo-100 p-4">
                    <div className="text-xs font-bold uppercase text-indigo-800 mb-2">Recommended Actions</div>
                    <ul className="space-y-1.5 text-xs text-indigo-900 list-disc pl-4">
                      {(r.recommendations || []).map((h: string, i: number) => <li key={i}>{h}</li>)}
                    </ul>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Evidence & Human Approval Modal */}
      <Modal open={!!selected} title="AI Finding Evidence & Human Approval" onClose={() => setSelected(null)} wide>
        {selected && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge value={selected.severity} />
              <Badge value={selected.status} />
              <span className="text-xs text-slate-500">Source: {selected.source} · Confidence: {Math.round(Number(selected.confidence) * 100)}%</span>
            </div>
            <h3 className="text-base font-bold text-slate-900">{selected.title}</h3>
            <p className="text-sm text-slate-700 leading-relaxed">{selected.explanation}</p>

            <div>
              <div className="label">Supporting Evidence</div>
              <pre className="rounded-xl bg-slate-950 text-indigo-100 p-4 text-xs overflow-x-auto font-mono">
                {JSON.stringify(selected.evidence, null, 2)}
              </pre>
            </div>

            <div>
              <div className="label">Recommended Actions</div>
              <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
                {(selected.recommended_actions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}
              </ul>
            </div>

            {canApprove ? (
              <div className="border-t border-slate-200 pt-4 space-y-3">
                <div>
                  <label className="label">Authorised Reviewer Note (recorded in immutable audit chain)</label>
                  <textarea className="input" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Document approval reasoning or remediation action taken..." />
                </div>
                <div className="flex flex-wrap justify-end gap-2">
                  <button onClick={() => submitReview("dismissed")} className="btn-danger">
                    <XCircle className="w-4 h-4" /> Dismiss Finding
                  </button>
                  <button onClick={() => submitReview("resolved")} className="btn-secondary">
                    Mark Resolved
                  </button>
                  <button onClick={() => submitReview("approved")} className="btn-primary">
                    <CheckCircle2 className="w-4 h-4" /> Approve Recommended Action
                  </button>
                </div>
              </div>
            ) : (
              <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-800">
                Human approval requires an Administrator or Manager role. You have read-only inspection access.
              </div>
            )}
          </div>
        )}
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
