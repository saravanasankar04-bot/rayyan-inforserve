"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Eye, Plus, Search, Users } from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, EmptyState, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, extractResults } from "@/lib/api";
import { formatINR } from "@/lib/format";

const CUSTOMER_TYPE_OPTIONS = [
  { value: "home", label: "Home" },
  { value: "smb", label: "SMB" },
  { value: "corporate", label: "Corporate" },
  { value: "shop", label: "Shop" },
];

const SERVICE_TYPE_OPTIONS = [
  { value: "amc", label: "AMC" },
  { value: "on_call", label: "On-Call" },
  { value: "product", label: "Product" },
];

const TYPE_LABEL: Record<string, string> = {
  home: "Home",
  smb: "SMB",
  corporate: "Corporate",
  shop: "Shop",
};

const SERVICE_LABEL: Record<string, string> = {
  amc: "AMC",
  on_call: "On-Call",
  product: "Product",
};

const DEFAULT_FORM = {
  display_name: "",
  phone: "",
  billing_address: "",
  customer_type: "home",
  service_type: "amc",
  primary_contact_name: "",
  email: "",
  gstin: "",
  pan: "",
  city: "Chennai",
  state: "Tamil Nadu",
  state_code: "33",
  category: "smb",
  status: "active",
  industry: "",
  credit_limit: "0",
  assigned_to: "",
  requirements: "",
};

export default function CustomersPage() {
  const [customers, setCustomers] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [totalCount, setTotalCount] = useState(0);
  const [open, setOpen] = useState(false);
  const [showMore, setShowMore] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });
  const [form, setForm] = useState(DEFAULT_FORM);

  async function load(targetPage = page) {
    setLoading(true);
    try {
      const q = new URLSearchParams();
      q.set("page", String(targetPage));
      q.set("page_size", String(pageSize));
      if (search) q.set("search", search);
      if (statusFilter) q.set("status", statusFilter);
      if (typeFilter) q.set("customer_type", typeFilter);
      if (serviceFilter) q.set("service_type", serviceFilter);
      const [cRes, eRes] = await Promise.all([
        apiFetch(`/customers/?${q.toString()}`),
        apiFetch("/auth/employees/").catch(() => ({ results: [] })),
      ]);
      const rows = extractResults(cRes);
      setCustomers(rows);
      setTotalCount(typeof cRes?.count === "number" ? cRes.count : rows.length);
      setEmployees(extractResults(eRes));
    } catch (e: any) {
      setToast({ msg: e.message || "Failed to load customers", type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setPage(1);
    const t = setTimeout(() => load(1), 200);
    return () => clearTimeout(t);
  }, [search, statusFilter, typeFilter, serviceFilter, pageSize]);

  useEffect(() => {
    load(page);
  }, [page]);

  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
  const startIdx = totalCount === 0 ? 0 : (page - 1) * pageSize + 1;
  const endIdx = Math.min(page * pageSize, totalCount);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      const categoryMap: Record<string, string> = {
        home: "smb",
        shop: "smb",
        smb: "mid_market",
        corporate: "enterprise",
      };
      const payload: any = {
        ...form,
        category: showMore ? form.category : categoryMap[form.customer_type] || "smb",
        credit_limit: Number(form.credit_limit || 0),
      };
      if (!payload.assigned_to) delete payload.assigned_to;
      if (!payload.email) delete payload.email;
      await apiFetch("/customers/", { method: "POST", body: JSON.stringify(payload) });
      setOpen(false);
      setShowMore(false);
      setForm(DEFAULT_FORM);
      setToast({ msg: "Customer added with unique ID.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message || "Failed to create customer", type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Customer Directory"
        subtitle={`${totalCount} total accounts (Active first, then Hold, Lead & Inactive) — all 156 Excel rows linked.`}
        actions={
          <button
            onClick={() => {
              setForm(DEFAULT_FORM);
              setShowMore(false);
              setOpen(true);
            }}
            className="btn-primary"
          >
            <Plus className="w-4 h-4" /> Add Customer
          </button>
        }
      />

      <div className="card p-4 mb-5 flex flex-col md:flex-row gap-3 items-stretch md:items-center">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            className="input pl-9"
            placeholder="Search by ID, name, contact number, address, or GSTIN..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input md:w-40" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Types</option>
          {CUSTOMER_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <select className="input md:w-40" value={serviceFilter} onChange={(e) => setServiceFilter(e.target.value)}>
          <option value="">All Services</option>
          {SERVICE_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <select className="input md:w-36" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="at_risk">Hold / At Risk</option>
          <option value="inactive">Inactive</option>
          <option value="lead">Lead</option>
          <option value="churned">Churned</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <Spinner />
        ) : customers.length === 0 ? (
          <EmptyState icon={Users} title="No customers found" description="Adjust filters or click Add Customer to create one." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">ID</th>
                  <th className="table-th">Name &amp; Contact</th>
                  <th className="table-th">Type &amp; Service</th>
                  <th className="table-th">Address</th>
                  <th className="table-th">Status</th>
                  <th className="table-th text-right">Billed</th>
                  <th className="table-th text-right">Outstanding</th>
                  <th className="table-th text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {customers.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70 transition">
                    <td className="table-td font-mono text-xs text-slate-500 whitespace-nowrap">{c.customer_code}</td>
                    <td className="table-td">
                      <Link href={`/customers/${c.id}`} className="font-semibold text-slate-900 hover:text-indigo-600 flex items-center gap-1.5">
                        <Building2 className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                        {c.display_name}
                      </Link>
                      <div className="text-xs text-slate-500 mt-0.5">{c.phone || c.email || "No contact"}</div>
                    </td>
                    <td className="table-td whitespace-nowrap space-x-1.5">
                      <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-500/15">
                        {TYPE_LABEL[c.customer_type] || c.customer_type}
                      </span>
                      <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
                        {SERVICE_LABEL[c.service_type] || c.service_type || "AMC"}
                      </span>
                    </td>
                    <td className="table-td text-xs text-slate-600 max-w-[260px]">
                      <div className="truncate">{c.billing_address || `${c.city || "Chennai"}, ${c.state}`}</div>
                    </td>
                    <td className="table-td"><Badge value={c.status} /></td>
                    <td className="table-td text-right font-semibold tabular-nums whitespace-nowrap">{formatINR(c.total_billed)}</td>
                    <td className="table-td text-right font-semibold tabular-nums whitespace-nowrap text-amber-700">{formatINR(c.total_outstanding)}</td>
                    <td className="table-td text-right">
                      <Link href={`/customers/${c.id}`} className="btn-secondary !px-2.5 !py-1.5 !text-xs">
                        <Eye className="w-3.5 h-3.5" /> 360°
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!loading && totalCount > 0 && (
          <div className="px-4 py-3 border-t border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-600">
            <div>
              Showing <span className="font-semibold text-slate-900">{startIdx}–{endIdx}</span> of{" "}
              <span className="font-semibold text-slate-900">{totalCount}</span> customers
            </div>
            <div className="flex items-center gap-2">
              <select
                className="input !w-auto !py-1.5 !text-xs"
                value={pageSize}
                onChange={(e) => setPageSize(Number(e.target.value))}
              >
                <option value={20}>20 / page</option>
                <option value={50}>50 / page</option>
                <option value={100}>100 / page</option>
                <option value={200}>All (200)</option>
              </select>
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="btn-secondary !px-2.5 !py-1.5 !text-xs"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Prev
              </button>
              <span className="px-2 font-medium tabular-nums">
                Page {page} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="btn-secondary !px-2.5 !py-1.5 !text-xs"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      <Modal open={open} title="Add Customer" onClose={() => setOpen(false)} wide>
        <form onSubmit={handleCreate} className="space-y-5">
          {/* Core Customer Details */}
          <div className="space-y-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Customer Details
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="label">Name *</label>
                <input
                  className="input"
                  required
                  placeholder="Enter customer or business name"
                  value={form.display_name}
                  onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                />
              </div>

              <div>
                <label className="label">Contact Number *</label>
                <input
                  className="input"
                  required
                  placeholder="e.g. 98401 23456"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
            </div>

            <div>
              <label className="label">Address</label>
              <textarea
                className="input"
                rows={2}
                placeholder="Street, area, city, pincode"
                value={form.billing_address}
                onChange={(e) => setForm({ ...form, billing_address: e.target.value })}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="label">Customer Type *</label>
                <div className="grid grid-cols-4 gap-1.5">
                  {CUSTOMER_TYPE_OPTIONS.map((opt) => {
                    const active = form.customer_type === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setForm({ ...form, customer_type: opt.value })}
                        className={`rounded-lg py-2 px-2 text-xs font-semibold border transition ${
                          active
                            ? "bg-slate-900 text-white border-slate-900"
                            : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="label">Service Type *</label>
                <div className="grid grid-cols-3 gap-1.5">
                  {SERVICE_TYPE_OPTIONS.map((opt) => {
                    const active = form.service_type === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setForm({ ...form, service_type: opt.value })}
                        className={`rounded-lg py-2 px-2 text-xs font-semibold border transition ${
                          active
                            ? "bg-emerald-600 text-white border-emerald-600"
                            : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>

          {/* Optional Advanced Fields */}
          <div className="border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={() => setShowMore((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              {showMore ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              {showMore ? "Hide additional details" : "Add optional details (Email, GSTIN, PAN, Status, Owner)"}
            </button>

            {showMore && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                <div>
                  <label className="label">Primary Contact Person</label>
                  <input className="input" value={form.primary_contact_name} onChange={(e) => setForm({ ...form, primary_contact_name: e.target.value })} />
                </div>
                <div>
                  <label className="label">Email</label>
                  <input type="email" className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                </div>
                <div>
                  <label className="label">GSTIN</label>
                  <input className="input font-mono uppercase" value={form.gstin} onChange={(e) => setForm({ ...form, gstin: e.target.value })} placeholder="33AABCA1234F1Z5" />
                </div>
                <div>
                  <label className="label">PAN (Encrypted at Rest)</label>
                  <input className="input font-mono uppercase" value={form.pan} onChange={(e) => setForm({ ...form, pan: e.target.value })} placeholder="AABCA1234F" />
                </div>
                <div>
                  <label className="label">Status</label>
                  <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                    <option value="active">Active</option>
                    <option value="lead">Lead</option>
                    <option value="at_risk">Hold / At Risk</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
                <div>
                  <label className="label">City</label>
                  <input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="col-span-2">
                    <label className="label">State</label>
                    <input className="input" value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} />
                  </div>
                  <div>
                    <label className="label">Code</label>
                    <input className="input font-mono" value={form.state_code} onChange={(e) => setForm({ ...form, state_code: e.target.value })} />
                  </div>
                </div>
                <div>
                  <label className="label">Assign Owner</label>
                  <select className="input" value={form.assigned_to} onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}>
                    <option value="">Auto-assign to me</option>
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>{emp.full_name} ({emp.role})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="label">Credit Limit (INR)</label>
                  <input type="number" className="input" value={form.credit_limit} onChange={(e) => setForm({ ...form, credit_limit: e.target.value })} />
                </div>
                <div className="sm:col-span-2">
                  <label className="label">Requirements / Notes</label>
                  <textarea className="input" rows={2} value={form.requirements} onChange={(e) => setForm({ ...form, requirements: e.target.value })} />
                </div>
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Customer</button>
          </div>
        </form>
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
