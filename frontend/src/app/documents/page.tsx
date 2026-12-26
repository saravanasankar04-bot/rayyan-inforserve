"use client";

import React, { useEffect, useState } from "react";
import { Download, FileText, History, Lock, Search, UploadCloud } from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, EmptyState, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, downloadFile, extractResults } from "@/lib/api";
import { formatBytes, formatDate, formatDateTime } from "@/lib/format";

export default function DocumentsPage() {
  const [docs, setDocs] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [verDoc, setVerDoc] = useState<any>(null);
  const [file, setFile] = useState<File | null>(null);
  const [verFile, setVerFile] = useState<File | null>(null);
  const [verNote, setVerNote] = useState("");
  const [form, setForm] = useState({ customer: "", title: "", category: "agreement", document_date: "", notes: "", is_confidential: false });
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function load() {
    setLoading(true);
    try {
      const q = new URLSearchParams();
      if (search) q.set("search", search);
      if (category) q.set("category", category);
      const [dRes, cRes] = await Promise.all([
        apiFetch(`/documents/?${q.toString()}`),
        apiFetch("/customers/?page_size=100"),
      ]);
      setDocs(extractResults(dRes));
      setCustomers(extractResults(cRes));
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [search, category]);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return setToast({ msg: "Please select a file.", type: "error" });
    try {
      const fd = new FormData();
      fd.append("customer", form.customer);
      fd.append("title", form.title);
      fd.append("category", form.category);
      if (form.document_date) fd.append("document_date", form.document_date);
      fd.append("notes", form.notes);
      fd.append("is_confidential", String(form.is_confidential));
      fd.append("file", file);
      await apiFetch("/documents/", { method: "POST", body: fd });
      setUploadOpen(false);
      setFile(null);
      setToast({ msg: "Document securely uploaded & SHA-256 verified.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function handleNewVersion(e: React.FormEvent) {
    e.preventDefault();
    if (!verFile || !verDoc) return;
    try {
      const fd = new FormData();
      fd.append("file", verFile);
      fd.append("change_note", verNote || "Uploaded revised version");
      await apiFetch(`/documents/${verDoc.id}/upload-version/`, { method: "POST", body: fd });
      setVerFile(null);
      setVerNote("");
      setVerDoc(null);
      setToast({ msg: "New document version stored.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Secure Document Vault"
        subtitle="Encrypted customer agreements, KYC, invoices & receipts with SHA-256 checksums and full version history."
        actions={
          <button onClick={() => setUploadOpen(true)} className="btn-primary">
            <UploadCloud className="w-4 h-4" /> Upload Document
          </button>
        }
      />

      <div className="card p-4 mb-5 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input className="input pl-9" placeholder="Search document title, customer, or notes..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input sm:w-52" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All Categories</option>
          <option value="agreement">Agreement / Contract</option>
          <option value="kyc">KYC / Tax</option>
          <option value="invoice">Invoice</option>
          <option value="receipt">Receipt</option>
          <option value="quotation">Quotation</option>
          <option value="report">Report</option>
          <option value="image">Image</option>
          <option value="other">Other</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <Spinner />
        ) : docs.length === 0 ? (
          <EmptyState icon={FileText} title="No documents found" description="Upload PDFs, agreements, KYC docs, or receipts." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Document</th>
                  <th className="table-th">Customer</th>
                  <th className="table-th">Category</th>
                  <th className="table-th">Date</th>
                  <th className="table-th">Version & Size</th>
                  <th className="table-th">Uploaded By</th>
                  <th className="table-th text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50/70 transition">
                    <td className="table-td">
                      <div className="flex items-center gap-2 font-semibold text-slate-900">
                        <FileText className="w-4 h-4 text-indigo-500 shrink-0" />
                        <span>{d.title}</span>
                        {d.is_confidential && <span title="Confidential"><Lock className="w-3.5 h-3.5 text-amber-600" /></span>}
                      </div>
                      <div className="text-[11px] font-mono text-slate-400 mt-0.5">
                        SHA256: {d.latest_version?.sha256_checksum?.slice(0, 14) || "—"}…
                      </div>
                    </td>
                    <td className="table-td text-xs">
                      <div className="font-medium text-slate-800">{d.customer_name}</div>
                      <div className="text-slate-400 font-mono">{d.customer_code}</div>
                    </td>
                    <td className="table-td"><Badge value={d.category} /></td>
                    <td className="table-td text-xs whitespace-nowrap">{formatDate(d.document_date)}</td>
                    <td className="table-td text-xs whitespace-nowrap">
                      <span className="font-mono font-semibold text-indigo-700">v{d.current_version}</span> · {formatBytes(d.latest_version?.file_size || 0)}
                    </td>
                    <td className="table-td text-xs text-slate-600">{d.created_by_name}</td>
                    <td className="table-td text-right whitespace-nowrap space-x-1.5">
                      <button onClick={() => setVerDoc(d)} className="btn-secondary !px-2.5 !py-1.5 !text-xs">
                        <History className="w-3.5 h-3.5" /> Versions
                      </button>
                      <button
                        onClick={() => downloadFile(`/documents/${d.id}/download/`, d.latest_version?.original_filename || d.title)}
                        className="btn-secondary !px-2.5 !py-1.5 !text-xs"
                      >
                        <Download className="w-3.5 h-3.5" /> Download
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={uploadOpen} title="Upload Customer Document" onClose={() => setUploadOpen(false)}>
        <form onSubmit={handleUpload} className="space-y-4">
          <div>
            <label className="label">Customer *</label>
            <select required className="input" value={form.customer} onChange={(e) => setForm({ ...form, customer: e.target.value })}>
              <option value="">Select customer...</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.customer_code} — {c.display_name}</option>)}
            </select>
          </div>
          <div><label className="label">Document Title *</label><input required className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g., Signed MSA 2026" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Category</label>
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="agreement">Agreement / Contract</option>
                <option value="kyc">KYC / Tax</option>
                <option value="invoice">Invoice</option>
                <option value="receipt">Receipt</option>
                <option value="quotation">Quotation</option>
                <option value="report">Report</option>
                <option value="image">Image</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div><label className="label">Document Date</label><input type="date" className="input" value={form.document_date} onChange={(e) => setForm({ ...form, document_date: e.target.value })} /></div>
          </div>
          <div>
            <label className="label">File * (PDF, PNG, JPG, DOCX, XLSX, TXT, ZIP)</label>
            <input type="file" required className="input" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </div>
          <div><label className="label">Notes</label><textarea className="input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
          <label className="flex items-center gap-2 text-xs text-slate-700 font-medium">
            <input type="checkbox" checked={form.is_confidential} onChange={(e) => setForm({ ...form, is_confidential: e.target.checked })} />
            Mark as Confidential Document
          </label>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setUploadOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Upload Securely</button></div>
        </form>
      </Modal>

      <Modal open={!!verDoc} title={`Version History — ${verDoc?.title || ""}`} onClose={() => setVerDoc(null)} wide>
        {verDoc && (
          <div className="space-y-5">
            <form onSubmit={handleNewVersion} className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 space-y-3">
              <div className="text-xs font-semibold text-indigo-900">Upload New Version (v{verDoc.current_version + 1})</div>
              <div className="grid sm:grid-cols-2 gap-3">
                <input type="file" required className="input bg-white" onChange={(e) => setVerFile(e.target.files?.[0] || null)} />
                <input className="input bg-white" placeholder="Change note (e.g., Countersigned copy)" value={verNote} onChange={(e) => setVerNote(e.target.value)} />
              </div>
              <button type="submit" className="btn-primary !py-1.5 !text-xs">Commit Version</button>
            </form>
            <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
              {(verDoc.versions || []).map((v: any) => (
                <div key={v.id} className="p-3.5 flex items-center justify-between gap-3 bg-white">
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded bg-slate-900 text-white text-[11px] font-mono">v{v.version_number}</span>
                      <span className="truncate">{v.original_filename}</span>
                    </div>
                    <div className="text-xs text-slate-500 mt-1">{v.change_note} · {v.uploaded_by_name} · {formatDateTime(v.uploaded_at)} · {formatBytes(v.file_size)}</div>
                    <div className="text-[10px] font-mono text-slate-400">SHA-256: {v.sha256_checksum}</div>
                  </div>
                  <button
                    onClick={() => downloadFile(`/documents/${verDoc.id}/download/?version=${v.version_number}`, v.original_filename)}
                    className="btn-secondary !px-2.5 !py-1.5 !text-xs shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" /> Get
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
