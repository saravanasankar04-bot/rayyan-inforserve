"use client";

import React, { useEffect, useState } from "react";
import { CalendarClock, CheckCircle2, Plus } from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, EmptyState, KpiCard, Modal, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, extractResults } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

export default function TasksPage() {
  const [tasks, setTasks] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [customers, setCustomers] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | "overdue" | "pending" | "completed">("all");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", description: "", task_type: "follow_up", priority: "medium", customer: "", assigned_to: "", due_at: "" });
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function load() {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filter === "overdue") params.set("overdue", "true");
      else if (filter === "pending") params.set("status", "pending");
      else if (filter === "completed") params.set("status", "completed");
      if (priorityFilter) params.set("priority", priorityFilter);
      const query = params.toString() ? `?${params.toString()}` : "";
      const [tRes, sRes, cRes, eRes] = await Promise.all([
        apiFetch(`/tasks/${query}`),
        apiFetch("/tasks/stats/"),
        apiFetch("/customers/?page_size=100"),
        apiFetch("/auth/employees/").catch(() => ({ results: [] })),
      ]);
      setTasks(extractResults(tRes));
      setStats(sRes);
      setCustomers(extractResults(cRes));
      setEmployees(extractResults(eRes));
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [filter, priorityFilter]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      const payload: any = { ...form };
      if (!payload.customer) delete payload.customer;
      if (!payload.assigned_to) delete payload.assigned_to;
      payload.due_at = new Date(form.due_at).toISOString();
      await apiFetch("/tasks/", { method: "POST", body: JSON.stringify(payload) });
      setOpen(false);
      setForm({ title: "", description: "", task_type: "follow_up", priority: "medium", customer: "", assigned_to: "", due_at: "" });
      setToast({ msg: "Task scheduled with reminder tracking.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function markComplete(id: string) {
    try {
      await apiFetch(`/tasks/${id}/complete/`, { method: "POST" });
      setToast({ msg: "Task marked completed.", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Tasks, Appointments & Key Dates"
        subtitle="Priority-based scheduling: Urgent & High-priority tasks appear first, ordered by earliest due date."
        actions={
          <button onClick={() => setOpen(true)} className="btn-primary">
            <Plus className="w-4 h-4" /> Schedule Task
          </button>
        }
      />

      {stats && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <KpiCard label="Overdue" value={stats.overdue} accent="rose" />
          <KpiCard label="Pending / Active" value={stats.pending + stats.in_progress} accent="indigo" />
          <KpiCard label="Upcoming Renewals" value={stats.upcoming_renewals} accent="amber" />
          <KpiCard label="Completed" value={stats.completed} accent="emerald" />
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          {(["all", "overdue", "pending", "completed"] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3.5 py-1.5 rounded-md text-xs font-semibold capitalize transition ${
                filter === f ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {f}
            </button>
          ))}
        </div>

        <select
          className="input w-44"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
        >
          <option value="">All Priorities</option>
          <option value="urgent">Urgent Only</option>
          <option value="high">High Only</option>
          <option value="medium">Medium Only</option>
          <option value="low">Low Only</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <Spinner />
        ) : tasks.length === 0 ? (
          <EmptyState icon={CalendarClock} title="No tasks in this view" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Task</th>
                  <th className="table-th">Type & Priority</th>
                  <th className="table-th">Customer</th>
                  <th className="table-th">Assigned To</th>
                  <th className="table-th">Due Date</th>
                  <th className="table-th">Status</th>
                  <th className="table-th text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-50/70 transition">
                    <td className="table-td">
                      <div className="font-semibold text-slate-900">{t.title}</div>
                      <div className="text-xs text-slate-500">{t.description}</div>
                    </td>
                    <td className="table-td space-x-1 whitespace-nowrap">
                      <Badge value={t.task_type} />
                      <Badge value={t.priority} />
                    </td>
                    <td className="table-td text-xs">{t.customer_name || "Internal"}</td>
                    <td className="table-td text-xs text-slate-600">{t.assigned_to_name}</td>
                    <td className="table-td text-xs whitespace-nowrap">
                      <span className={t.is_overdue ? "text-rose-600 font-semibold" : "text-slate-700"}>
                        {formatDateTime(t.due_at)}
                      </span>
                    </td>
                    <td className="table-td"><Badge value={t.is_overdue ? "overdue" : t.status} /></td>
                    <td className="table-td text-right">
                      {t.status !== "completed" && (
                        <button onClick={() => markComplete(t.id)} className="btn-secondary !px-2.5 !py-1.5 !text-xs text-emerald-700">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Done
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={open} title="Schedule Task / Reminder" onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div><label className="label">Title *</label><input required className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Type</label>
              <select className="input" value={form.task_type} onChange={(e) => setForm({ ...form, task_type: e.target.value })}>
                <option value="follow_up">Follow-up</option>
                <option value="appointment">Appointment</option>
                <option value="deadline">Deadline</option>
                <option value="renewal">Renewal</option>
                <option value="review">Internal Review</option>
              </select>
            </div>
            <div>
              <label className="label">Priority</label>
              <select className="input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Customer (optional)</label>
              <select className="input" value={form.customer} onChange={(e) => setForm({ ...form, customer: e.target.value })}>
                <option value="">Internal / None</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.display_name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Assign To</label>
              <select className="input" value={form.assigned_to} onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}>
                <option value="">Me</option>
                {employees.map((emp) => <option key={emp.id} value={emp.id}>{emp.full_name}</option>)}
              </select>
            </div>
          </div>
          <div><label className="label">Due Date & Time *</label><input type="datetime-local" required className="input" value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} /></div>
          <div><label className="label">Notes</label><textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Schedule</button></div>
        </form>
      </Modal>

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
