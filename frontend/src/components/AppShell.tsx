"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  BrainCircuit,
  CalendarClock,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  ReceiptIndianRupee,
  ShieldCheck,
  UserCog,
  Users,
  X,
} from "lucide-react";
import {
  AuthUser,
  BRAND_NAME,
  apiFetch,
  clearAuth,
  getAccessToken,
  getRefreshToken,
  getStoredUser,
} from "@/lib/api";

const ALL_ROLES = ["admin", "manager", "finance", "sales", "support", "auditor"];

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, roles: ALL_ROLES },
  { href: "/customers", label: "Customers", icon: Users, roles: ALL_ROLES },
  { href: "/documents", label: "Document Vault", icon: FileText, roles: ALL_ROLES },
  { href: "/billing", label: "Billing & GST", icon: ReceiptIndianRupee, roles: ["admin", "manager", "finance", "sales", "auditor"] },
  { href: "/employees", label: "Employees & RBAC", icon: UserCog, roles: ["admin", "manager", "auditor"] },
  { href: "/tasks", label: "Tasks & Dates", icon: CalendarClock, badgeKey: "overdue", roles: ALL_ROLES },
  { href: "/analytics", label: "Analytics & BI", icon: BarChart3, roles: ["admin", "manager", "finance", "auditor"] },
  { href: "/ai-intelligence", label: "AI Auditing & BI", icon: BrainCircuit, badgeKey: "ai", roles: ["admin", "manager", "finance", "auditor"] },
  { href: "/security", label: "Security & Audit", icon: ShieldCheck, roles: ALL_ROLES },
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [badges, setBadges] = useState({ overdue: 0, ai: 0 });
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    const stored = getStoredUser();
    if (stored) setUser(stored);
    setReady(true);

    apiFetch<AuthUser>("/auth/me/")
      .then((me) => setUser(me))
      .catch(() => {});

    apiFetch("/analytics/dashboard/?period=monthly")
      .then((d) => {
        setBadges({
          overdue: d?.kpis?.overdue_tasks || 0,
          ai: d?.kpis?.open_ai_findings || 0,
        });
      })
      .catch(() => {});
  }, [pathname, router]);

  async function handleLogout() {
    try {
      await apiFetch("/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh: getRefreshToken() }),
      });
    } catch {}
    clearAuth();
    router.replace("/login");
  }

  if (!ready) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f4f6fa]">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-200 border-t-indigo-600" />
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#0b1220] text-slate-300">
      <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-3 min-w-0">
          <img
            src="/logo-mark.png"
            alt={BRAND_NAME}
            className="w-9 h-9 object-contain shrink-0 drop-shadow-sm"
          />
          <div className="min-w-0">
            <div className="font-display text-sm font-normal text-white truncate tracking-wide">
              {BRAND_NAME}
            </div>
            <div className="text-[10px] uppercase tracking-widest text-emerald-300/80 font-normal">
              Enterprise CRM &amp; BI
            </div>
          </div>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden text-slate-400 hover:text-white"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.filter((item) => !user || item.roles.includes(user.role)).map((item) => {
          const active =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);
          const Icon = item.icon;
          const badgeVal =
            item.badgeKey === "overdue"
              ? badges.overdue
              : item.badgeKey === "ai"
              ? badges.ai
              : 0;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`group flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                active
                  ? "bg-indigo-600 text-white shadow-sm shadow-indigo-950/50"
                  : "text-slate-300/85 hover:bg-white/5 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-3 truncate">
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    active ? "text-white" : "text-slate-400 group-hover:text-white"
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </span>
              {badgeVal > 0 && (
                <span
                  className={`ml-2 inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-bold tabular-nums ${
                    item.badgeKey === "ai"
                      ? active
                        ? "bg-white/25 text-white"
                        : "bg-rose-500/20 text-rose-300"
                      : active
                      ? "bg-white/25 text-white"
                      : "bg-amber-500/20 text-amber-300"
                  }`}
                >
                  {badgeVal}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-white/10">
        {user && (
          <div className="flex items-center gap-3 mb-3 px-1">
            <div className="w-9 h-9 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-200 flex items-center justify-center text-xs font-bold shrink-0">
              {(user.first_name?.[0] || "U") + (user.last_name?.[0] || "")}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold text-white truncate">
                {user.full_name}
              </div>
              <div className="text-[11px] text-slate-400 uppercase tracking-wide truncate">
                {user.role} · {user.employee_code}
              </div>
            </div>
          </div>
        )}
        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-rose-500/20 hover:border-rose-400/30 hover:text-rose-200 transition"
        >
          <LogOut className="w-3.5 h-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#f4f6fa]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-64 lg:shrink-0 fixed inset-y-0 left-0 z-30">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-64 h-full shadow-2xl">{sidebarContent}</div>
          <div
            className="flex-1 bg-slate-950/50"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
        <header className="sticky top-0 z-20 h-14 bg-white/85 backdrop-blur-md border-b border-slate-200/80 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500">
              <span className="inline-block w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>Centralized Real-Time Sync Active</span>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {user && ["admin", "manager", "finance", "auditor"].includes(user.role) && (
              <Link
                href="/ai-intelligence"
                className="hidden sm:inline-flex items-center gap-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 px-3 py-1.5 text-xs font-semibold transition"
              >
                <BrainCircuit className="w-3.5 h-3.5" />
                AI Auditor ({badges.ai} Open)
              </Link>
            )}
            {user && (
              <div className="flex items-center gap-2 text-xs">
                <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-semibold capitalize">
                  {user.role}
                </span>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
