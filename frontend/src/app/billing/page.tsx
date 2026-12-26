"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRightLeft,
  CheckCircle2,
  CreditCard,
  Download,
  Plus,
  ReceiptIndianRupee,
  Trash2,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, KpiCard, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, downloadFile, extractResults } from "@/lib/api";
import { formatDate, formatINR, humanize } from "@/lib/format";

export default function BillingPage() {
  const [tab, setTab] = useState<"documents" | "payments" | "expenses">("documents");
  const [summary, setSummary] = useState<any>(null);
  const [docs, setDocs] = useState<any[]>([]);
  const [payments, setPayments] = useState<any[]>([]);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [payInvoice, setPayInvoice] = useState<any>(null);
  const [expOpen, setExpOpen] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  const [docForm, setDocForm] = useState({
    doc_type: "invoice",
    customer: "",
    due_date: "",
    discount_amount: "0",
    is_gst_applicable: true,
    notes: "",
    items: [{ description: "", hsn_sac: "998314", quantity: "1", unit_price: "", tax_rate: "18" }],
  });
  const [payForm, setPayForm] = useState({ amount: "", method: "bank_transfer", reference_number: "", notes: "" });
  const [expForm, setExpForm] = useState({ title: "", vendor: "", category: "software", amount: "", tax_amount: "0", reference: "" });

  async function loadAll() {
    setLoading(true);
    try {
      const q = typeFilter ? `?doc_type=${typeFilter}` : "";
      const [s, d, p, e, c] = await Promise.all([
        apiFetch("/billing/documents/summary/"),
        apiFetch(`/billing/documents/${q}`),
        apiFetch("/billing/payments/"),
        apiFetch("/billing/expenses/"),
        apiFetch("/customers/?page_size=100"),
      ]);
      setSummary(s);
      setDocs(extractResults(d));
      setPayments(extractResults(p));
      setExpenses(extractResults(e));
      setCustomers(extractResults(c));
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [typeFilter]);

  async function handleCreateDoc(e: React.FormEvent) {
    e.preventDefault();
    try {
      const payload = {
        ...docForm,
        status: docForm.doc_type === "invoice" ? "sent" : "sent",
        due_date: docForm.due_date || null,
        discount_amount: Number(docForm.discount_amount || 0),
        items: docForm.items.map((i) => ({
          description: i.description,
          hsn_sac: i.hsn_sac,
          quantity: Number(i.quantity || 1),
          unit_price: Number(i.unit_price || 0),
          tax_rate: Number(i.tax_rate || 18),
        })),
      };
      await apiFetch("/billing/documents/", { method: "POST", body: JSON.stringify(payload) });
      setCreateOpen(false);
      setToast({ msg: `${humanize(docForm.doc_type)} created with GST calculation.`, type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function handleRecordPayment(e: React.FormEvent) {
    e.preventDefault();
    if (!payInvoice) return;
    try {
      await apiFetch("/billing/payments/", {
        method: "POST",
        body: JSON.stringify({
          invoice: payInvoice.id,
          amount: Number(payForm.amount),
          method: payForm.method,
          reference_number: payForm.reference_number,
          notes: payForm.notes,
        }),
      });
      setPayInvoice(null);
      setPayForm({ amount: "", method: "bank_transfer", reference_number: "", notes: "" });
      setToast({ msg: "Payment recorded and invoice balance updated.", type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function handleConvert(quoteId: string) {
    try {
      await apiFetch(`/billing/documents/${quoteId}/convert-to-invoice/`, { method: "POST" });
      setToast({ msg: "Quotation converted into GST Tax Invoice.", type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function handleCreateExpense(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/billing/expenses/", {
        method: "POST",
        body: JSON.stringify({ ...expForm, amount: Number(expForm.amount), tax_amount: Number(expForm.tax_amount || 0) }),
      });
      setExpOpen(false);
      setExpForm({ title: "", vendor: "", category: "software", amount: "", tax_amount: "0", reference: "" });
      setToast({ msg: "Expense recorded.", type: "success" });
      loadAll();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Billing, GST Invoices & Financials"
        subtitle="Automatic CGST/SGST (intra-state) vs IGST (inter-state), quote-to-invoice conversion, payments & expenses."
        actions={
          <>
            <button onClick={() => setExpOpen(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Record Expense
            </button>
            <button onClick={() => setCreateOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> New Quote / Invoice
            </button>
          </>
        }
      />

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
          <KpiCard label="Total Billed (GST Incl.)" value={formatINR(summary.total_billed, true)} sub={`${summary.invoice_count} invoices · GST ${formatINR(summary.total_gst, true)}`} icon={ReceiptIndianRupee} accent="indigo" />
          <KpiCard label="Total Collected" value={formatINR(summary.total_collected, true)} sub={`Net cashflow: ${formatINR(summary.net_cashflow, true)}`} icon={CheckCircle2} accent="emerald" />
          <KpiCard label="Outstanding Balance" value={formatINR(summary.total_outstanding, true)} sub={`${summary.overdue_count} overdue invoices`} icon={CreditCard} accent="amber" />
          <KpiCard label="Total Overdue" value={formatINR(summary.total_overdue, true)} sub={`Operating expenses: ${formatINR(summary.total_expenses, true)}`} accent="rose" />
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          {(["documents", "payments", "expenses"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3.5 py-1.5 rounded-md text-xs font-semibold capitalize transition ${
                tab === t ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {tab === "documents" && (
          <select className="input w-44" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
            <option value="">All Doc Types</option>
            <option value="invoice">Tax Invoices</option>
            <option value="quotation">Quotations</option>
            <option value="receipt">Receipts</option>
          </select>
        )}
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <Spinner />
        ) : tab === "documents" ? (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Number</th>
                  <th className="table-th">Type</th>
                  <th className="table-th">Customer</th>
                  <th className="table-th">Dates</th>
                  <th className="table-th">GST Split</th>
                  <th className="table-th">Status</th>
                  <th className="table-th text-right">Total</th>
                  <th className="table-th text-right">Balance</th>
                  <th className="table-th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50/70 transition">
                    <td className="table-td font-mono text-xs font-semibold text-slate-900 whitespace-nowrap">{b.document_number}</td>
                    <td className="table-td text-xs capitalize whitespace-nowrap">{b.doc_type}</td>
                    <td className="table-td">
                      <div className="font-medium text-slate-800 text-sm">{b.customer_name}</div>
                      <div className="text-[11px] font-mono text-slate-400">{b.customer_gstin || "No GSTIN"}</div>
                    </td>
                    <td className="table-td text-xs whitespace-nowrap">
                      <div>{formatDate(b.issue_date)}</div>
                      {b.due_date && <div className="text-slate-400">Due {formatDate(b.due_date)}</div>}
                    </td>
                    <td className="table-td text-[11px] whitespace-nowrap">
                      {b.is_gst_applicable ? (
                        b.is_interstate ? (
                          <span className="text-indigo-700 font-medium">IGST: {formatINR(b.igst_amount)}</span>
                        ) : (
                          <span className="text-slate-600">CGST {formatINR(b.cgst_amount)} + SGST {formatINR(b.sgst_amount)}</span>
                        )
                      ) : "Exempt"}
                    </td>
                    <td className="table-td"><Badge value={b.status} /></td>
                    <td className="table-td text-right font-semibold tabular-nums whitespace-nowrap">{formatINR(b.total_amount)}</td>
                    <td className="table-td text-right font-semibold tabular-nums whitespace-nowrap text-amber-700">{formatINR(b.balance_due)}</td>
                    <td className="table-td text-right whitespace-nowrap space-x-1">
                      {b.doc_type === "quotation" && (
                        <button onClick={() => handleConvert(b.id)} className="btn-secondary !px-2 !py-1 !text-xs" title="Convert to Invoice">
                          <ArrowRightLeft className="w-3.5 h-3.5" /> Invoice
                        </button>
                      )}
                      {b.doc_type === "invoice" && Number(b.balance_due) > 0 && (
                        <button
                          onClick={() => {
                            setPayInvoice(b);
                            setPayForm({ ...payForm, amount: String(b.balance_due) });
                          }}
                          className="btn-secondary !px-2 !py-1 !text-xs text-emerald-700"
                        >
                          <CreditCard className="w-3.5 h-3.5" /> Pay
                        </button>
                      )}
                      <button onClick={() => downloadFile(`/billing/documents/${b.id}/pdf/`, `${b.document_number}.pdf`)} className="btn-secondary !px-2 !py-1 !text-xs">
                        <Download className="w-3.5 h-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : tab === "payments" ? (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Receipt #</th>
                  <th className="table-th">Invoice</th>
                  <th className="table-th">Customer</th>
                  <th className="table-th">Date</th>
                  <th className="table-th">Method & Ref</th>
                  <th className="table-th text-right">Amount</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="table-td font-mono text-xs font-semibold">{p.receipt_number}</td>
                    <td className="table-td font-mono text-xs text-indigo-700">{p.invoice_number}</td>
                    <td className="table-td font-medium text-slate-800">{p.customer_name}</td>
                    <td className="table-td text-xs">{formatDate(p.payment_date)}</td>
                    <td className="table-td text-xs">{humanize(p.method)} {p.reference_number ? `· ${p.reference_number}` : ""}</td>
                    <td className="table-td text-right font-semibold text-emerald-700 tabular-nums">{formatINR(p.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Title</th>
                  <th className="table-th">Vendor</th>
                  <th className="table-th">Category</th>
                  <th className="table-th">Date</th>
                  <th className="table-th text-right">Amount</th>
                  <th className="table-th text-right">Tax</th>
                </tr>
              </thead>
              <tbody>
                {expenses.map((ex) => (
                  <tr key={ex.id}>
                    <td className="table-td font-semibold text-slate-900">{ex.title}</td>
                    <td className="table-td text-xs text-slate-600">{ex.vendor || "—"}</td>
                    <td className="table-td"><Badge value={ex.category} /></td>
                    <td className="table-td text-xs">{formatDate(ex.expense_date)}</td>
                    <td className="table-td text-right font-semibold tabular-nums">{formatINR(ex.amount)}</td>
                    <td className="table-td text-right text-xs text-slate-500 tabular-nums">{formatINR(ex.tax_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Quotation / Invoice Modal */}
      <Modal open={createOpen} title="Create Quotation / GST Tax Invoice" onClose={() => setCreateOpen(false)} wide>
        <form onSubmit={handleCreateDoc} className="space-y-4">
          <div className="grid sm:grid-cols-3 gap-3">
            <div>
              <label className="label">Document Type</label>
              <select className="input" value={docForm.doc_type} onChange={(e) => setDocForm({ ...docForm, doc_type: e.target.value })}>
                <option value="invoice">Tax Invoice</option>
                <option value="quotation">Quotation</option>
                <option value="receipt">Receipt</option>
              </select>
            </div>
            <div>
              <label className="label">Customer *</label>
              <select required className="input" value={docForm.customer} onChange={(e) => setDocForm({ ...docForm, customer: e.target.value })}>
                <option value="">Select customer...</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.customer_code} — {c.display_name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Due Date</label>
              <input type="date" className="input" value={docForm.due_date} onChange={(e) => setDocForm({ ...docForm, due_date: e.target.value })} />
            </div>
          </div>

          <div className="border border-slate-200 rounded-xl p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase text-slate-500">Line Items</span>
              <button
                type="button"
                onClick={() => setDocForm({ ...docForm, items: [...docForm.items, { description: "", hsn_sac: "998314", quantity: "1", unit_price: "", tax_rate: "18" }] })}
                className="text-xs font-semibold text-indigo-600 hover:underline"
              >
                + Add Item
              </button>
            </div>
            {docForm.items.map((item, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                <input required className="input col-span-5" placeholder="Description" value={item.description} onChange={(e) => {
                  const next = [...docForm.items]; next[idx].description = e.target.value; setDocForm({ ...docForm, items: next });
                }} />
                <input className="input col-span-2" placeholder="HSN" value={item.hsn_sac} onChange={(e) => {
                  const next = [...docForm.items]; next[idx].hsn_sac = e.target.value; setDocForm({ ...docForm, items: next });
                }} />
                <input required type="number" step="0.01" className="input col-span-1" placeholder="Qty" value={item.quantity} onChange={(e) => {
                  const next = [...docForm.items]; next[idx].quantity = e.target.value; setDocForm({ ...docForm, items: next });
                }} />
                <input required type="number" step="0.01" className="input col-span-2" placeholder="Rate" value={item.unit_price} onChange={(e) => {
                  const next = [...docForm.items]; next[idx].unit_price = e.target.value; setDocForm({ ...docForm, items: next });
                }} />
                <input type="number" step="0.1" className="input col-span-1" placeholder="GST%" value={item.tax_rate} onChange={(e) => {
                  const next = [...docForm.items]; next[idx].tax_rate = e.target.value; setDocForm({ ...docForm, items: next });
                }} />
                <button type="button" onClick={() => {
                  if (docForm.items.length > 1) setDocForm({ ...docForm, items: docForm.items.filter((_, i) => i !== idx) });
                }} className="col-span-1 flex justify-center text-slate-400 hover:text-rose-600"><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>

          <div className="grid sm:grid-cols-2 gap-3 items-center">
            <div><label className="label">Discount Amount (INR)</label><input type="number" step="0.01" className="input" value={docForm.discount_amount} onChange={(e) => setDocForm({ ...docForm, discount_amount: e.target.value })} /></div>
            <label className="flex items-center gap-2 text-sm text-slate-700 mt-4">
              <input type="checkbox" checked={docForm.is_gst_applicable} onChange={(e) => setDocForm({ ...docForm, is_gst_applicable: e.target.checked })} />
              Apply GST (auto CGST/SGST or IGST by customer state)
            </label>
          </div>
          <div><label className="label">Notes</label><textarea className="input" rows={2} value={docForm.notes} onChange={(e) => setDocForm({ ...docForm, notes: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Generate Document</button></div>
        </form>
      </Modal>

      {/* Record Payment Modal */}
      <Modal open={!!payInvoice} title={`Record Payment — ${payInvoice?.document_number || ""}`} onClose={() => setPayInvoice(null)}>
        <form onSubmit={handleRecordPayment} className="space-y-4">
          <div className="text-xs text-slate-500">Customer: <b>{payInvoice?.customer_name}</b> · Balance Due: <b>{formatINR(payInvoice?.balance_due)}</b></div>
          <div><label className="label">Amount (INR) *</label><input type="number" step="0.01" required className="input" value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} /></div>
          <div>
            <label className="label">Payment Method</label>
            <select className="input" value={payForm.method} onChange={(e) => setPayForm({ ...payForm, method: e.target.value })}>
              <option value="bank_transfer">Bank Transfer / NEFT / RTGS</option>
              <option value="upi">UPI</option>
              <option value="card">Card</option>
              <option value="cheque">Cheque</option>
              <option value="cash">Cash</option>
            </select>
          </div>
          <div><label className="label">UTR / Reference Number</label><input className="input" value={payForm.reference_number} onChange={(e) => setPayForm({ ...payForm, reference_number: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setPayInvoice(null)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Save Payment</button></div>
        </form>
      </Modal>

      {/* Record Expense Modal */}
      <Modal open={expOpen} title="Record Operating Expense" onClose={() => setExpOpen(false)}>
        <form onSubmit={handleCreateExpense} className="space-y-4">
          <div><label className="label">Expense Title *</label><input required className="input" value={expForm.title} onChange={(e) => setExpForm({ ...expForm, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Vendor</label><input className="input" value={expForm.vendor} onChange={(e) => setExpForm({ ...expForm, vendor: e.target.value })} /></div>
            <div>
              <label className="label">Category</label>
              <select className="input" value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}>
                <option value="payroll">Payroll</option>
                <option value="software">Cloud & Software</option>
                <option value="marketing">Marketing</option>
                <option value="office">Office</option>
                <option value="travel">Travel</option>
                <option value="tax">Taxes</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Amount (INR) *</label><input type="number" step="0.01" required className="input" value={expForm.amount} onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })} /></div>
            <div><label className="label">GST / Tax (INR)</label><input type="number" step="0.01" className="input" value={expForm.tax_amount} onChange={(e) => setExpForm({ ...expForm, tax_amount: e.target.value })} /></div>
          </div>
          <div><label className="label">Reference</label><input className="input" value={expForm.reference} onChange={(e) => setExpForm({ ...expForm, reference: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setExpOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Save Expense</button></div>
        </form>
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
