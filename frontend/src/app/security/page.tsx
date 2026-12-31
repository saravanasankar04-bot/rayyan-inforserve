"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  DatabaseBackup,
  KeyRound,
  MonitorSmartphone,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { Badge, PageHeader, Spinner, Toast } from "@/components/UI";
import { apiFetch, extractResults, getStoredUser } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

export default function SecurityPage() {
  const [tab, setTab] = useState<"audit" | "sessions" | "mfa" | "events" | "backups">("audit");
  const [logs, setLogs] = useState<any[]>([]);
  const [verify, setVerify] = useState<any>(null);
  const [sessions, setSessions] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [backups, setBackups] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [mfaSetup, setMfaSetup] = useState<any>(null);
  const [otp, setOtp] = useState("");
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwSaving, setPwSaving] = useState(false);
  const [user, setUser] = useState<any>(getStoredUser());
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" }>({ msg: "", type: "success" });

  async function load() {
    setLoading(true);
    try {
      const [me, sRes] = await Promise.all([
        apiFetch("/auth/me/"),
        apiFetch("/auth/sessions/"),
      ]);
      setUser(me);
      setSessions(extractResults(sRes));

      const [lRes, eRes, bRes] = await Promise.all([
        apiFetch("/audit/logs/?page_size=50").catch(() => ({ results: [] })),
        apiFetch("/auth/security-events/?page_size=40").catch(() => ({ results: [] })),
        apiFetch("/audit/backups/").catch(() => ({ results: [] })),
      ]);
      setLogs(extractResults(lRes));
      setEvents(extractResults(eRes));
      setBackups(extractResults(bRes));
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleVerifyChain() {
    try {
      const res = await apiFetch("/audit/verify/");
      setVerify(res);
      setToast({ msg: res.valid ? `Hash chain intact (${res.checked} records verified)!` : `TAMPER DETECTED at #${res.broken_at_sequence}!`, type: res.valid ? "success" : "error" });
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    }
  }

  async function revokeSession(id: string) {
    try {
      await apiFetch(`/auth/sessions/${id}/revoke/`, { method: "POST" });
      setToast({ msg: "Session revoked.", type: "success" });
      load();
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    }
  }

  async function startMFA() {
    try {
      const res = await apiFetch("/auth/mfa/setup/", { method: "POST" });
      setMfaSetup(res);
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    }
  }

  async function enableMFA(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/auth/mfa/enable/", { method: "POST", body: JSON.stringify({ code: otp }) });
      setMfaSetup(null);
      setOtp("");
      setToast({ msg: "Two-factor authentication (TOTP MFA) enabled!", type: "success" });
      load();
    } catch (err: any) {
      setToast({ msg: err.message, type: "error" });
    }
  }

  async function triggerBackup() {
    try {
      await apiFetch("/audit/backups/", { method: "POST", body: JSON.stringify({ backup_type: "full" }) });
      setToast({ msg: "Full backup snapshot registered and checksummed.", type: "success" });
      load();
    } catch (e: any) {
      setToast({ msg: e.message, type: "error" });
    }
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      return setToast({ msg: "New passwords do not match.", type: "error" });
    }
    setPwSaving(true);
    try {
      await apiFetch("/auth/change-password/", {
        method: "POST",
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
      });
      setOldPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setToast({ msg: "Password changed successfully!", type: "success" });
    } catch (err: any) {
      setToast({ msg: err.message || "Failed to change password.", type: "error" });
    } finally {
      setPwSaving(false);
    }
  }

  return (
    <AppShell>
      <PageHeader
        title="Security, Audit Chain & Administration"
        subtitle="Tamper-resistant SHA-256 hash-chained audit logs, active session control, TOTP MFA, and backup monitoring."
        actions={
          <>
            <button onClick={handleVerifyChain} className="btn-secondary">
              <ShieldCheck className="w-4 h-4 text-emerald-600" /> Verify Hash Chain
            </button>
            {user?.role === "admin" && (
              <button onClick={triggerBackup} className="btn-primary">
                <DatabaseBackup className="w-4 h-4" /> Trigger Backup
              </button>
            )}
          </>
        }
      />

      {verify && (
        <div className={`mb-5 rounded-xl border p-4 flex items-center gap-3 text-sm ${verify.valid ? "bg-emerald-50 border-emerald-200 text-emerald-900" : "bg-rose-50 border-rose-200 text-rose-900"}`}>
          {verify.valid ? <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" /> : <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0" />}
          <div>
            <div className="font-semibold">{verify.valid ? "Integrity Verified" : "Integrity Violation Detected"} ({verify.checked} log entries checked)</div>
            <div className="text-xs opacity-80">{verify.reason} {verify.latest_hash ? `· Tip Hash: ${verify.latest_hash.slice(0, 20)}…` : ""}</div>
          </div>
        </div>
      )}

      <div className="inline-flex flex-wrap rounded-lg border border-slate-200 bg-white p-1 mb-5">
        {([
          ["audit", "Audit Logs"],
          ["sessions", "Active Sessions"],
          ["mfa", "Password & MFA"],
          ["events", "Security Events"],
          ["backups", "Backups"],
        ] as const).map(([id, label]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${
              tab === id ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {loading ? (
        <Spinner />
      ) : tab === "audit" ? (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-th">Seq</th>
                  <th className="table-th">Timestamp</th>
                  <th className="table-th">Actor</th>
                  <th className="table-th">Action / Entity</th>
                  <th className="table-th">Summary</th>
                  <th className="table-th">Hash Chain</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/70">
                    <td className="table-td font-mono text-xs font-semibold">#{l.sequence}</td>
                    <td className="table-td text-xs whitespace-nowrap">{formatDateTime(l.timestamp)}</td>
                    <td className="table-td text-xs">{l.actor_name}</td>
                    <td className="table-td text-xs whitespace-nowrap">
                      <Badge value={l.severity} className="mr-1.5" />
                      <span className="font-mono">{l.action}</span>
                    </td>
                    <td className="table-td text-xs text-slate-700">{l.summary}</td>
                    <td className="table-td font-mono text-[10px] text-slate-400 whitespace-nowrap">
                      {l.entry_hash?.slice(0, 14)}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === "sessions" ? (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">User</th>
                <th className="table-th">Device</th>
                <th className="table-th">IP Address</th>
                <th className="table-th">Last Seen</th>
                <th className="table-th">Status</th>
                <th className="table-th text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td className="table-td text-xs font-semibold">{s.user_name} ({s.user_email})</td>
                  <td className="table-td text-xs"><MonitorSmartphone className="w-3.5 h-3.5 inline mr-1.5 text-slate-400" />{s.device_label}</td>
                  <td className="table-td font-mono text-xs">{s.ip_address || "127.0.0.1"}</td>
                  <td className="table-td text-xs">{formatDateTime(s.last_seen_at)}</td>
                  <td className="table-td"><Badge value={s.revoked ? "cancelled" : "active"} /></td>
                  <td className="table-td text-right">
                    {!s.revoked && (
                      <button onClick={() => revokeSession(s.id)} className="btn-danger !text-xs !py-1">Revoke</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : tab === "mfa" ? (
        <div className="grid lg:grid-cols-2 gap-6 max-w-4xl">
          <div className="card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-indigo-600" />
              <h3 className="text-base font-bold text-slate-900">Change Account Password</h3>
            </div>
            <p className="text-sm text-slate-600">
              Update your login password (minimum 8 characters).
            </p>
            <form onSubmit={handleChangePassword} className="space-y-3">
              <div>
                <label className="label">Current Password</label>
                <input type="password" required className="input" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
              </div>
              <div>
                <label className="label">New Password</label>
                <input type="password" required minLength={8} className="input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
              </div>
              <div>
                <label className="label">Confirm New Password</label>
                <input type="password" required minLength={8} className="input" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
              </div>
              <button type="submit" disabled={pwSaving} className="btn-primary">
                {pwSaving ? "Updating..." : "Update Password"}
              </button>
            </form>
          </div>

          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-emerald-600" />
                <h3 className="text-base font-bold text-slate-900">Multi-Factor Authentication (TOTP)</h3>
              </div>
              <Badge value={user?.mfa_enabled ? "active" : "pending"} />
            </div>
            <p className="text-sm text-slate-600">
              Protect your account with Google Authenticator, Authy, or Microsoft Authenticator.
            </p>
            {!user?.mfa_enabled && !mfaSetup && (
              <button onClick={startMFA} className="btn-primary">Configure Authenticator App</button>
            )}
            {mfaSetup && (
              <div className="space-y-4 pt-2">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row items-center gap-4">
                  <img src={mfaSetup.qr_code_data_url} alt="MFA QR Code" className="w-36 h-36 rounded-lg border border-slate-200 bg-white p-1" />
                  <div className="text-xs space-y-2">
                    <div className="font-semibold text-slate-800">1. Scan this QR code in your authenticator app</div>
                    <div className="text-slate-500">Manual key:</div>
                    <code className="block px-2.5 py-1.5 rounded bg-white border border-slate-200 font-mono text-indigo-700 break-all">{mfaSetup.secret}</code>
                  </div>
                </div>
                <form onSubmit={enableMFA} className="flex gap-2">
                  <input required maxLength={6} className="input max-w-[180px] font-mono tracking-widest text-center" placeholder="123456" value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} />
                  <button type="submit" className="btn-primary">Verify & Enable MFA</button>
                </form>
              </div>
            )}
          </div>
        </div>
      ) : tab === "events" ? (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Time</th>
                <th className="table-th">Event</th>
                <th className="table-th">User / Email</th>
                <th className="table-th">IP</th>
                <th className="table-th">Details</th>
              </tr>
            </thead>
            <tbody>
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td className="table-td text-xs whitespace-nowrap">{formatDateTime(ev.created_at)}</td>
                  <td className="table-td"><Badge value={ev.event_type} /></td>
                  <td className="table-td text-xs">{ev.user_name}</td>
                  <td className="table-td font-mono text-xs">{ev.ip_address || "—"}</td>
                  <td className="table-td text-xs text-slate-600">{ev.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Date</th>
                <th className="table-th">Type</th>
                <th className="table-th">Status</th>
                <th className="table-th text-right">Size</th>
                <th className="table-th">Location & Checksum</th>
              </tr>
            </thead>
            <tbody>
              {backups.map((b) => (
                <tr key={b.id}>
                  <td className="table-td text-xs whitespace-nowrap">{formatDateTime(b.created_at)}</td>
                  <td className="table-td capitalize text-xs font-semibold">{b.backup_type}</td>
                  <td className="table-td"><Badge value={b.status} /></td>
                  <td className="table-td text-right text-xs tabular-nums">{Number(b.size_mb).toFixed(1)} MB</td>
                  <td className="table-td">
                    <div className="font-mono text-[11px] text-slate-700">{b.location}</div>
                    <div className="font-mono text-[10px] text-slate-400">SHA256: {b.checksum?.slice(0, 18)}…</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "success" })} />
    </AppShell>
  );
}
