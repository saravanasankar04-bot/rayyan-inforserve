"use client";

import React, { useEffect, useState } from "react";
import { Plus, Shield, UserCheck } from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, extractResults } from "@/lib/api";

export default function EmployeesPage() {
  const [workload, setWorkload] = useState<any[]>([]);
  const [matrix, setMatrix] = useState<Record<string, string[]>>({});
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ first_name: "", last_name: "", email: "", password: "", role: "sales", job_title: "", phone: "" });
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function load() {
    setLoading(true);
    try {
      const [w, m] = await Promise.all([
        apiFetch("/auth/employees/workload/"),
        apiFetch("/auth/employees/role_matrix/"),
      ]);
      setWorkload(extractResults(w));
      setMatrix(m || {});
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/auth/employees/", { method: "POST", body: JSON.stringify(form) });
      setOpen(false);
      setForm({ first_name: "", last_name: "", email: "", password: "", role: "sales", job_title: "", phone: "" });
      setToast({ msg: "Employee account created with RBAC permissions.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Employees, Workload & RBAC Matrix"
        subtitle="Role-based access controls, customer ownership, activity tracking, and task completion metrics."
        actions={
          <button onClick={() => setOpen(true)} className="btn-primary">
            <Plus className="w-4 h-4" /> Add Employee
          </button>
        }
      />

      {loading ? (
        <Spinner />
      ) : (
        <div className="space-y-6">
          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-indigo-600" />
              <h2 className="text-sm font-semibold text-slate-900">Team Workload & Performance</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="table-th">Employee</th>
                    <th className="table-th">Role & Dept</th>
                    <th className="table-th text-center">MFA</th>
                    <th className="table-th text-right">Customers</th>
                    <th className="table-th text-right">Active Tasks</th>
                    <th className="table-th text-right">Overdue</th>
                    <th className="table-th text-right">Interactions</th>
                    <th className="table-th text-right">Completion %</th>
                  </tr>
                </thead>
                <tbody>
                  {workload.map((e) => (
                    <tr key={e.id} className="hover:bg-slate-50/70 transition">
                      <td className="table-td">
                        <div className="font-semibold text-slate-900">{e.full_name}</div>
                        <div className="text-xs text-slate-500">{e.employee_code} · {e.email}</div>
                      </td>
                      <td className="table-td">
                        <Badge value={e.role} />
                        <div className="text-[11px] text-slate-500 mt-1">{e.job_title || e.department_name || "—"}</div>
                      </td>
                      <td className="table-td text-center">
                        <Badge value={e.mfa_enabled ? "active" : "inactive"} className="!text-[10px]" />
                      </td>
                      <td className="table-td text-right font-semibold tabular-nums">{e.assigned_customers}</td>
                      <td className="table-td text-right tabular-nums">{e.active_tasks}</td>
                      <td className="table-td text-right font-semibold tabular-nums">
                        <span className={e.overdue_tasks > 0 ? "text-rose-600" : "text-slate-400"}>{e.overdue_tasks}</span>
                      </td>
                      <td className="table-td text-right tabular-nums">{e.interactions_logged}</td>
                      <td className="table-td text-right tabular-nums font-semibold text-emerald-700">{e.completion_rate}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card p-5">
            <div className="flex items-center gap-2 mb-4">
              <Shield className="w-4 h-4 text-indigo-600" />
              <h2 className="text-sm font-semibold text-slate-900">Role-Based Access Control (RBAC) Matrix</h2>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {Object.entries(matrix).map(([role, perms]) => (
                <div key={role} className="rounded-xl border border-slate-200 p-4 bg-slate-50/50">
                  <div className="mb-2.5"><Badge value={role} /></div>
                  <div className="flex flex-wrap gap-1.5">
                    {perms.map((p) => (
                      <span key={p} className="px-2 py-0.5 rounded bg-white border border-slate-200 text-[11px] font-mono text-slate-600">
                        {p === "*" ? "Full Admin Access" : p}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <Modal open={open} title="Create Employee Account" onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">First Name *</label><input required className="input" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></div>
            <div><label className="label">Last Name</label><input className="input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></div>
          </div>
          <div><label className="label">Work Email *</label><input type="email" required className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Temporary Password * (min 8 chars)</label><input type="password" minLength={8} required className="input" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Role</label>
              <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="manager">Manager</option>
                <option value="sales">Sales Executive</option>
                <option value="finance">Finance Officer</option>
                <option value="support">Support Specialist</option>
                <option value="auditor">Auditor (Read-Only)</option>
                <option value="admin">Administrator</option>
              </select>
            </div>
            <div><label className="label">Job Title</label><input className="input" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Create Account</button></div>
        </form>
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
