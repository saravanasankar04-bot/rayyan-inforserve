"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Clock,
  Download,
  FileText,
  MessageSquarePlus,
  Plus,
  ReceiptIndianRupee,
  ShieldCheck,
  AlertCircle,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, EmptyState, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, downloadFile, extractResults } from "@/lib/api";
import { formatDate, formatDateTime, formatINR } from "@/lib/format";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "timeline", label: "Activity Timeline" },
  { id: "billing", label: "Billing & Invoices" },
  { id: "documents", label: "Documents" },
  { id: "complaints", label: "Complaints" },
  { id: "audit", label: "Audit Trail" },
];

export default function CustomerDetailPage() {
  const params = useParams();
  const id = String(params?.id || "");
  const [tab, setTab] = useState("overview");
  const [customer, setCustomer] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [invoices, setInvoices] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [complaints, setComplaints] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [intModal, setIntModal] = useState(false);
  const [cmpModal, setCmpModal] = useState(false);
  const [intForm, setIntForm] = useState({ interaction_type: "call", subject: "", summary: "", outcome: "" });
  const [cmpForm, setCmpForm] = useState({ subject: "", description: "", priority: "medium" });
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function loadAll() {
    setLoading(true);
    try {
      const [c, tl, bil, dc, cm, au] = await Promise.all([
        apiFetch(`/customers/${id}/`),
        apiFetch(`/customers/${id}/timeline/`),
        apiFetch(`/billing/documents/?customer=${id}`),
        apiFetch(`/documents/?customer=${id}`),
        apiFetch(`/customers/complaints/?customer=${id}`),
        apiFetch(`/customers/${id}/audit_history/`),
      ]);
      setCustomer(c);
      setTimeline(extractResults(tl));
      setInvoices(extractResults(bil));
      setDocs(extractResults(dc));
      setComplaints(extractResults(cm));
      setAuditLogs(extractResults(au));
    } catch (e: any) {
      setToast({ msg: e.message || "Failed to load customer 360° profile", type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (id) loadAll();
  }, [id]);

  async function submitInteraction(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/customers/interactions/", {
        method: "POST",
        body: JSON.stringify({ ...intForm, customer: id, occurred_at: new Date().toISOString() }),
      });
      setIntModal(false);
      setIntForm({ interaction_type: "call", subject: "", summary: "", outcome: "" });
      setToast({ msg: "Interaction logged on customer timeline.", type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function submitComplaint(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/customers/complaints/", {
        method: "POST",
        body: JSON.stringify({ ...cmpForm, customer: id }),
      });
      setCmpModal(false);
      setCmpForm({ subject: "", description: "", priority: "medium" });
      setToast({ msg: "Complaint ticket opened.", type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <div className="mb-3">
        <Link href="/customers" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-indigo-600">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Customer Directory
        </Link>
      </div>

      {loading || !customer ? (
        <Spinner />
      ) : (
        <>
          <PageHeader
            title={customer.display_name}
            subtitle={`${customer.customer_code} · Owner: ${customer.assigned_to_name} · ${customer.city}, ${customer.state}`}
            actions={
              <>
                <button onClick={() => setIntModal(true)} className="btn-secondary">
                  <MessageSquarePlus className="w-4 h-4" /> Log Interaction
                </button>
                <button onClick={() => setCmpModal(true)} className="btn-secondary">
                  <AlertCircle className="w-4 h-4" /> Open Complaint
                </button>
              </>
            }
          />

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <div className="card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Total Billed</div>
              <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">{formatINR(customer.total_billed)}</div>
            </div>
            <div className="card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Outstanding Balance</div>
              <div className="text-xl font-bold text-amber-700 tabular-nums mt-1">{formatINR(customer.total_outstanding)}</div>
            </div>
            <div className="card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Documents Stored</div>
              <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">{customer.document_count}</div>
            </div>
            <div className="card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Open Complaints</div>
              <div className="text-xl font-bold text-rose-600 tabular-nums mt-1">{customer.open_complaints}</div>
            </div>
          </div>

          <div className="border-b border-slate-200 mb-5 flex gap-1 overflow-x-auto">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`px-4 py-2.5 text-sm font-medium border-b-2 transition whitespace-nowrap ${
                  tab === t.id
                    ? "border-indigo-600 text-indigo-600"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {tab === "overview" && (
            <div className="grid lg:grid-cols-2 gap-5">
              <div className="card p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">Account Profile</h3>
                  <div className="space-x-1.5"><Badge value={customer.category} /><Badge value={customer.status} /></div>
                </div>
                <dl className="grid grid-cols-2 gap-y-3 gap-x-4 text-sm">
                  <div><dt className="text-xs text-slate-400">Customer Type</dt><dd className="font-medium text-slate-800 capitalize">{customer.customer_type || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">Service Type</dt><dd className="font-medium text-emerald-700">{customer.service_type === "on_call" ? "On-Call" : (customer.service_type || "amc").toUpperCase()}</dd></div>
                  <div><dt className="text-xs text-slate-400">Primary Contact</dt><dd className="font-medium text-slate-800">{customer.primary_contact_name || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">Industry</dt><dd className="font-medium text-slate-800">{customer.industry || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">Email</dt><dd className="font-medium text-slate-800 break-all">{customer.email || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">Phone</dt><dd className="font-medium text-slate-800">{customer.phone || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">GSTIN</dt><dd className="font-mono text-xs text-slate-800">{customer.gstin || "Missing"}</dd></div>
                  <div><dt className="text-xs text-slate-400">PAN (Encrypted)</dt><dd className="font-mono text-xs text-slate-800">{customer.pan_masked || "—"}</dd></div>
                  <div><dt className="text-xs text-slate-400">Credit Limit</dt><dd className="font-medium text-slate-800 tabular-nums">{formatINR(customer.credit_limit)}</dd></div>
                  <div><dt className="text-xs text-slate-400">Created By</dt><dd className="font-medium text-slate-800">{customer.created_by_name}</dd></div>
                </dl>
              </div>
              <div className="card p-5 space-y-3">
                <h3 className="text-sm font-semibold text-slate-900">Address & Requirements</h3>
                <div className="text-sm text-slate-700">
                  <div className="text-xs text-slate-400 mb-0.5">Billing Address</div>
                  {customer.billing_address || "—"}, {customer.city}, {customer.state} ({customer.state_code}) {customer.postal_code}
                </div>
                <div className="text-sm text-slate-700">
                  <div className="text-xs text-slate-400 mb-0.5">Requirements / Notes</div>
                  {customer.requirements || customer.notes || "No special requirements recorded."}
                </div>
              </div>
            </div>
          )}

          {tab === "timeline" && (
            <div className="card p-5">
              {timeline.length === 0 ? (
                <EmptyState icon={Clock} title="No timeline events yet" />
              ) : (
                <div className="relative pl-6 border-l-2 border-slate-200 space-y-5">
                  {timeline.map((ev) => (
                    <div key={ev.id} className="relative">
                      <span className="absolute -left-[29px] top-1 w-3 h-3 rounded-full bg-indigo-600 ring-4 ring-white" />
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">{ev.title}</span>
                        <Badge value={ev.kind} />
                        <span className="text-xs text-slate-400 ml-auto">{formatDateTime(ev.timestamp)}</span>
                      </div>
                      <p className="text-xs text-slate-600 mt-1">{ev.description}</p>
                      <div className="text-[11px] text-slate-400 mt-0.5">By {ev.actor}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === "billing" && (
            <div className="card overflow-hidden">
              {invoices.length === 0 ? (
                <EmptyState icon={ReceiptIndianRupee} title="No billing records yet" />
              ) : (
                <table className="w-full">
                  <thead>
                    <tr>
                      <th className="table-th">Number</th>
                      <th className="table-th">Type</th>
                      <th className="table-th">Issue Date</th>
                      <th className="table-th">Status</th>
                      <th className="table-th text-right">Total</th>
                      <th className="table-th text-right">Balance</th>
                      <th className="table-th text-right">PDF</th>
                    </tr>
                  </thead>
                  <tbody>
                    {invoices.map((b) => (
                      <tr key={b.id}>
                        <td className="table-td font-mono text-xs font-semibold text-slate-800">{b.document_number}</td>
                        <td className="table-td capitalize">{b.doc_type}</td>
                        <td className="table-td text-xs">{formatDate(b.issue_date)}</td>
                        <td className="table-td"><Badge value={b.status} /></td>
                        <td className="table-td text-right font-semibold tabular-nums">{formatINR(b.total_amount)}</td>
                        <td className="table-td text-right tabular-nums text-amber-700 font-medium">{formatINR(b.balance_due)}</td>
                        <td className="table-td text-right">
                          <button onClick={() => downloadFile(`/billing/documents/${b.id}/pdf/`, `${b.document_number}.pdf`)} className="btn-secondary !px-2.5 !py-1 !text-xs">
                            <Download className="w-3 h-3" /> PDF
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "documents" && (
            <div className="card overflow-hidden">
              {docs.length === 0 ? (
                <EmptyState icon={FileText} title="No documents uploaded for this customer" />
              ) : (
                <table className="w-full">
                  <thead>
                    <tr>
                      <th className="table-th">Title</th>
                      <th className="table-th">Category</th>
                      <th className="table-th">Date</th>
                      <th className="table-th">Version</th>
                      <th className="table-th text-right">Download</th>
                    </tr>
                  </thead>
                  <tbody>
                    {docs.map((d) => (
                      <tr key={d.id}>
                        <td className="table-td font-semibold text-slate-900">{d.title}</td>
                        <td className="table-td"><Badge value={d.category} /></td>
                        <td className="table-td text-xs">{formatDate(d.document_date)}</td>
                        <td className="table-td text-xs font-mono">v{d.current_version}</td>
                        <td className="table-td text-right">
                          <button onClick={() => downloadFile(`/documents/${d.id}/download/`, d.title)} className="btn-secondary !px-2.5 !py-1 !text-xs">
                            <Download className="w-3 h-3" /> Download
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "complaints" && (
            <div className="card overflow-hidden">
              {complaints.length === 0 ? (
                <EmptyState icon={AlertCircle} title="No complaints logged" />
              ) : (
                <table className="w-full">
                  <thead>
                    <tr>
                      <th className="table-th">Ticket</th>
                      <th className="table-th">Subject</th>
                      <th className="table-th">Priority</th>
                      <th className="table-th">Status</th>
                      <th className="table-th">Assigned To</th>
                    </tr>
                  </thead>
                  <tbody>
                    {complaints.map((c) => (
                      <tr key={c.id}>
                        <td className="table-td font-mono text-xs">{c.ticket_code}</td>
                        <td className="table-td"><div className="font-semibold text-slate-900">{c.subject}</div><div className="text-xs text-slate-500">{c.description}</div></td>
                        <td className="table-td"><Badge value={c.priority} /></td>
                        <td className="table-td"><Badge value={c.status} /></td>
                        <td className="table-td text-xs">{c.assigned_to_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "audit" && (
            <div className="card overflow-hidden">
              {auditLogs.length === 0 ? (
                <EmptyState icon={ShieldCheck} title="No audit events yet" />
              ) : (
                <table className="w-full">
                  <thead>
                    <tr>
                      <th className="table-th">Seq</th>
                      <th className="table-th">Timestamp</th>
                      <th className="table-th">Actor</th>
                      <th className="table-th">Action</th>
                      <th className="table-th">Summary</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditLogs.map((l) => (
                      <tr key={l.id}>
                        <td className="table-td font-mono text-xs">#{l.sequence}</td>
                        <td className="table-td text-xs">{formatDateTime(l.timestamp)}</td>
                        <td className="table-td text-xs">{l.actor_name}</td>
                        <td className="table-td"><Badge value={l.severity} className="mr-1" /><span className="font-mono text-xs">{l.action}</span></td>
                        <td className="table-td text-xs">{l.summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </>
      )}

      <Modal open={intModal} title="Log Customer Interaction" onClose={() => setIntModal(false)}>
        <form onSubmit={submitInteraction} className="space-y-4">
          <div>
            <label className="label">Type</label>
            <select className="input" value={intForm.interaction_type} onChange={(e) => setIntForm({ ...intForm, interaction_type: e.target.value })}>
              <option value="call">Phone Call</option>
              <option value="email">Email</option>
              <option value="meeting">Meeting</option>
              <option value="whatsapp">WhatsApp / Chat</option>
              <option value="service">Service Visit</option>
              <option value="note">Internal Note</option>
            </select>
          </div>
          <div><label className="label">Subject *</label><input className="input" required value={intForm.subject} onChange={(e) => setIntForm({ ...intForm, subject: e.target.value })} /></div>
          <div><label className="label">Summary *</label><textarea className="input" rows={3} required value={intForm.summary} onChange={(e) => setIntForm({ ...intForm, summary: e.target.value })} /></div>
          <div><label className="label">Outcome / Next Step</label><input className="input" value={intForm.outcome} onChange={(e) => setIntForm({ ...intForm, outcome: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setIntModal(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Save</button></div>
        </form>
      </Modal>

      <Modal open={cmpModal} title="Open Customer Complaint" onClose={() => setCmpModal(false)}>
        <form onSubmit={submitComplaint} className="space-y-4">
          <div><label className="label">Subject *</label><input className="input" required value={cmpForm.subject} onChange={(e) => setCmpForm({ ...cmpForm, subject: e.target.value })} /></div>
          <div>
            <label className="label">Priority</label>
            <select className="input" value={cmpForm.priority} onChange={(e) => setCmpForm({ ...cmpForm, priority: e.target.value })}>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <div><label className="label">Description *</label><textarea className="input" rows={3} required value={cmpForm.description} onChange={(e) => setCmpForm({ ...cmpForm, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setCmpModal(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Submit Ticket</button></div>
        </form>
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
