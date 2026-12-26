"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Building2,
  Camera,
  Check,
  Crown,
  Eye,
  EyeOff,
  Headphones,
  Laptop,
  LogIn,
  ReceiptIndianRupee,
  ShieldCheck,
  UserCog,
} from "lucide-react";
import { BRAND_NAME, DEMO_MODE, apiFetch, saveAuth } from "@/lib/api";

interface RoleNode {
  id: string;
  role: string;
  tier: string;
  scope: string;
  email: string;
  pw: string;
  icon: any;
  accent: string;
  selected: string;
}

const COMPANY_PILLARS = [
  {
    icon: Laptop,
    title: "Laptop & System Care",
    description:
      "Sales, diagnostics, servicing, and genuine spare parts for everyday business continuity.",
    iconStyle: "bg-emerald-500/12 text-emerald-300",
  },
  {
    icon: Camera,
    title: "CCTV & Biometrics",
    description:
      "Security cameras and biometric access systems built for offices and commercial sites.",
    iconStyle: "bg-sky-500/12 text-sky-300",
  },
  {
    icon: Building2,
    title: "Business & Logistics",
    description:
      "Unified accounts, billing, dispatches, and team workflows managed from one calm hub.",
    iconStyle: "bg-lime-500/12 text-lime-300",
  },
];

const TIER_1: RoleNode[] = [
  {
    id: "admin",
    role: "Administrator",
    tier: "Executive",
    scope: "Full platform, security & approvals",
    email: "admin@rayyaninforserve.com",
    pw: "Admin@12345",
    icon: Crown,
    accent: "text-emerald-300 bg-emerald-500/15",
    selected: "bg-emerald-500/15 ring-1 ring-emerald-400/50",
  },
];

const TIER_2: RoleNode[] = [
  {
    id: "manager",
    role: "Manager",
    tier: "Operations",
    scope: "Team operations, reports & reviews",
    email: "priya@rayyaninforserve.com",
    pw: "Manager@12345",
    icon: UserCog,
    accent: "text-sky-300 bg-sky-500/15",
    selected: "bg-sky-500/15 ring-1 ring-sky-400/50",
  },
  {
    id: "auditor",
    role: "Auditor",
    tier: "Governance",
    scope: "Read-only compliance & audit logs",
    email: "meera@rayyaninforserve.com",
    pw: "Auditor@12345",
    icon: ShieldCheck,
    accent: "text-violet-300 bg-violet-500/15",
    selected: "bg-violet-500/15 ring-1 ring-violet-400/50",
  },
];

const TIER_3: RoleNode[] = [
  {
    id: "finance",
    role: "Finance",
    tier: "Billing",
    scope: "GST invoicing, payments & expenses",
    email: "arjun@rayyaninforserve.com",
    pw: "Finance@12345",
    icon: ReceiptIndianRupee,
    accent: "text-teal-300 bg-teal-500/15",
    selected: "bg-teal-500/15 ring-1 ring-teal-400/50",
  },
  {
    id: "sales",
    role: "Sales",
    tier: "Accounts",
    scope: "Assigned clients & quotations",
    email: "kavya@rayyaninforserve.com",
    pw: "Sales@12345",
    icon: Briefcase,
    accent: "text-amber-300 bg-amber-500/15",
    selected: "bg-amber-500/15 ring-1 ring-amber-400/50",
  },
  {
    id: "support",
    role: "Support",
    tier: "Service",
    scope: "Customer tickets & interactions",
    email: "rohan@rayyaninforserve.com",
    pw: "Support@12345",
    icon: Headphones,
    accent: "text-rose-300 bg-rose-500/15",
    selected: "bg-rose-500/15 ring-1 ring-rose-400/50",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [stage, setStage] = useState<"entry" | "hierarchy">("entry");
  const [selectedRole, setSelectedRole] = useState<RoleNode>(TIER_1[0]);
  const [email, setEmail] = useState(DEMO_MODE ? TIER_1[0].email : "");
  const [password, setPassword] = useState(DEMO_MODE ? TIER_1[0].pw : "");
  const [showPw, setShowPw] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const [mfaStep, setMfaStep] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function pickRole(node: RoleNode) {
    setSelectedRole(node);
    if (DEMO_MODE) {
      setEmail(node.email);
      setPassword(node.pw);
    }
    setMfaStep(false);
    setOtpCode("");
    setError("");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch("/auth/login/", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          ...(mfaStep ? { otp_code: otpCode } : {}),
        }),
      });
      if (data.mfa_required) {
        setMfaStep(true);
        setLoading(false);
        return;
      }
      saveAuth(data.access, data.refresh, data.user);
      router.replace("/");
    } catch (err: any) {
      setError(err.message || "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  function renderRoleCard(node: RoleNode) {
    const Icon = node.icon;
    const isSelected = selectedRole.id === node.id;
    return (
      <button
        key={node.id}
        type="button"
        onClick={() => pickRole(node)}
        className={`w-full text-left rounded-2xl p-4 transition-all duration-200 ${
          isSelected
            ? node.selected
            : "bg-white/[0.035] hover:bg-white/[0.07]"
        }`}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <div
              className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${node.accent}`}
            >
              <Icon className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="font-display text-sm font-normal text-white truncate">
                {node.role}
              </div>
              <div className="text-[11px] font-light text-slate-400 truncate">
                {node.tier}
              </div>
            </div>
          </div>
          {isSelected && (
            <span className="w-5 h-5 rounded-full bg-white text-slate-950 flex items-center justify-center shrink-0 mt-0.5">
              <Check className="w-3 h-3 stroke-[2.5]" />
            </span>
          )}
        </div>
        <p className="text-xs font-light text-slate-400 mt-2.5 leading-relaxed">
          {node.scope}
        </p>
      </button>
    );
  }

  return (
    <div className="min-h-screen relative overflow-hidden bg-[#0a0f12] text-white flex flex-col">
      {/* Subtle Logo-Harmonized Ambient Glow — Zero Grid Lines */}
      <div className="pointer-events-none fixed -top-48 left-1/2 -translate-x-1/2 w-[760px] h-[440px] rounded-full bg-emerald-600/15 blur-[150px]" />
      <div className="pointer-events-none fixed -bottom-48 right-1/4 w-[520px] h-[360px] rounded-full bg-lime-500/8 blur-[150px]" />

      {/* STAGE 1 — Clean Logo, Light Typography, Sign In Symbol & Company Blocks */}
      {stage === "entry" && (
        <main className="relative z-10 flex-1 flex flex-col justify-between px-6 sm:px-10 py-8 max-w-6xl w-full mx-auto">
          <header className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <img
                src="/logo-mark.png"
                alt={BRAND_NAME}
                className="w-8 h-8 object-contain"
              />
              <span className="font-display text-sm font-normal tracking-wide text-slate-200">
                {BRAND_NAME}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setStage("hierarchy")}
              className="inline-flex items-center gap-2 rounded-full bg-white/10 hover:bg-white hover:text-slate-950 px-4 py-2 text-xs font-normal tracking-wide text-white transition-all duration-200"
            >
              Sign In
              <LogIn className="w-3.5 h-3.5" />
            </button>
          </header>

          <div className="animate-fade-up my-auto py-12 flex flex-col items-center text-center">
            <img
              src="/logo-mark.png"
              alt={BRAND_NAME}
              className="w-24 h-24 sm:w-28 sm:h-28 object-contain mb-6 drop-shadow-[0_14px_34px_rgba(22,163,74,0.28)]"
            />

            <h1 className="font-display text-4xl sm:text-6xl font-light tracking-[-0.015em] text-white leading-[1.1]">
              {BRAND_NAME}
            </h1>

            <p className="mt-4 text-sm sm:text-base font-light text-slate-400 max-w-lg leading-relaxed">
              Laptop care, security systems, and connected business operations —
              organized simply in one workspace.
            </p>

            {/* Primary Sign-In Symbol */}
            <button
              type="button"
              onClick={() => setStage("hierarchy")}
              className="group mt-9 inline-flex items-center gap-3.5 rounded-full bg-white hover:bg-emerald-50 text-slate-950 pl-6 pr-2 py-2 font-normal text-sm tracking-wide shadow-[0_18px_50px_rgba(0,0,0,0.45)] transition-all duration-200 hover:scale-[1.02] active:scale-[0.99]"
            >
              <span>Sign In</span>
              <span className="w-9 h-9 rounded-full bg-[#15803d] text-white flex items-center justify-center transition-transform duration-200 group-hover:translate-x-0.5">
                <LogIn className="w-4 h-4" />
              </span>
            </button>

            {/* 3 Subtle Company Blocks */}
            <div className="mt-14 grid grid-cols-1 md:grid-cols-3 gap-4 sm:gap-5 w-full max-w-4xl text-left">
              {COMPANY_PILLARS.map((pillar) => {
                const Icon = pillar.icon;
                return (
                  <div
                    key={pillar.title}
                    className="rounded-2xl bg-white/[0.035] hover:bg-white/[0.06] p-6 transition-colors duration-200"
                  >
                    <div
                      className={`w-10 h-10 rounded-xl flex items-center justify-center mb-4 ${pillar.iconStyle}`}
                    >
                      <Icon className="w-5 h-5 stroke-[1.6]" />
                    </div>
                    <h3 className="font-display text-base font-normal text-white tracking-wide">
                      {pillar.title}
                    </h3>
                    <p className="mt-1.5 text-sm font-light text-slate-400 leading-relaxed">
                      {pillar.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>

          <footer className="text-center text-xs font-light text-slate-600">
            © {new Date().getFullYear()} {BRAND_NAME} · Laptop Care Center
          </footer>
        </main>
      )}

      {/* STAGE 2 — Clean Tiered Hierarchy + Minimalist Sign-In */}
      {stage === "hierarchy" && (
        <main className="relative z-10 flex-1 flex flex-col px-6 sm:px-10 py-8 max-w-6xl w-full mx-auto">
          <header className="flex items-center justify-between mb-10">
            <button
              type="button"
              onClick={() => {
                setStage("entry");
                setMfaStep(false);
                setError("");
              }}
              className="inline-flex items-center gap-2 text-xs font-normal text-slate-400 hover:text-white transition"
            >
              <ArrowLeft className="w-4 h-4" />
              Back
            </button>
            <div className="flex items-center gap-2.5">
              <img
                src="/logo-mark.png"
                alt={BRAND_NAME}
                className="w-7 h-7 object-contain"
              />
              <span className="font-display text-sm font-normal tracking-wide text-slate-200">
                {BRAND_NAME}
              </span>
            </div>
            <span className="w-12" />
          </header>

          <div className="animate-fade-up flex-1 grid lg:grid-cols-12 gap-10 items-center">
            <section className="lg:col-span-7 space-y-6">
              <div>
                <h2 className="font-display text-3xl sm:text-4xl font-light tracking-tight text-white">
                  Choose your role
                </h2>
                <p className="text-sm font-light text-slate-400 mt-1.5">
                  Access is organized by team responsibility.
                </p>
              </div>

              <div className="space-y-4">
                <div>
                  <div className="text-[11px] font-normal uppercase tracking-[0.18em] text-slate-500 mb-2">
                    Tier 1 · Leadership
                  </div>
                  <div className="sm:max-w-xs">{renderRoleCard(TIER_1[0])}</div>
                </div>

                <div>
                  <div className="text-[11px] font-normal uppercase tracking-[0.18em] text-slate-500 mb-2">
                    Tier 2 · Management &amp; Audit
                  </div>
                  <div className="grid sm:grid-cols-2 gap-3 max-w-xl">
                    {TIER_2.map((node) => renderRoleCard(node))}
                  </div>
                </div>

                <div>
                  <div className="text-[11px] font-normal uppercase tracking-[0.18em] text-slate-500 mb-2">
                    Tier 3 · Teams
                  </div>
                  <div className="grid sm:grid-cols-3 gap-3">
                    {TIER_3.map((node) => renderRoleCard(node))}
                  </div>
                </div>
              </div>
            </section>

            <section className="lg:col-span-5">
              <div className="rounded-3xl bg-white/[0.045] backdrop-blur-xl p-7 sm:p-8 shadow-[0_24px_80px_rgba(0,0,0,0.4)]">
                <div className="flex items-center gap-3.5 mb-6">
                  <div
                    className={`w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 ${selectedRole.accent}`}
                  >
                    <selectedRole.icon className="w-5 h-5 stroke-[1.6]" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[11px] font-light text-slate-400">
                      {selectedRole.tier}
                    </div>
                    <h3 className="font-display text-lg font-normal text-white truncate">
                      {mfaStep ? "Verification" : `${selectedRole.role} Sign In`}
                    </h3>
                  </div>
                </div>

                {error && (
                  <div className="mb-4 rounded-xl bg-rose-500/15 px-4 py-2.5 text-xs font-normal text-rose-200">
                    {error}
                  </div>
                )}

                <form onSubmit={handleSubmit} className="space-y-4">
                  {!mfaStep ? (
                    <>
                      <div>
                        <label className="block text-xs font-normal text-slate-400 mb-1.5">
                          Work Email
                        </label>
                        <input
                          type="email"
                          required
                          value={email}
                          onChange={(e) => setEmail(e.target.value)}
                          placeholder="name@rayyaninforserve.com"
                          className="w-full rounded-xl bg-[#0a0f12]/75 px-4 py-3 text-sm font-light text-white placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-400/40 transition"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-normal text-slate-400 mb-1.5">
                          Password
                        </label>
                        <div className="relative">
                          <input
                            type={showPw ? "text" : "password"}
                            required
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="••••••••"
                            className="w-full rounded-xl bg-[#0a0f12]/75 pl-4 pr-11 py-3 text-sm font-light text-white placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-400/40 transition"
                          />
                          <button
                            type="button"
                            onClick={() => setShowPw((v) => !v)}
                            className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition"
                            aria-label={showPw ? "Hide password" : "Show password"}
                          >
                            {showPw ? (
                              <EyeOff className="w-4 h-4" />
                            ) : (
                              <Eye className="w-4 h-4" />
                            )}
                          </button>
                        </div>
                      </div>
                    </>
                  ) : (
                    <div>
                      <label className="block text-xs font-normal text-slate-400 mb-1.5">
                        6-Digit Code
                      </label>
                      <input
                        type="text"
                        required
                        maxLength={6}
                        autoFocus
                        value={otpCode}
                        onChange={(e) =>
                          setOtpCode(e.target.value.replace(/\D/g, ""))
                        }
                        placeholder="000000"
                        className="w-full rounded-xl bg-[#0a0f12]/75 px-4 py-3 text-center text-xl font-normal tracking-[0.45em] tabular-nums text-white placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-400/40 transition"
                      />
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={loading}
                    className="group w-full mt-2 inline-flex items-center justify-center gap-2 rounded-xl bg-white hover:bg-emerald-50 text-slate-950 font-normal text-sm tracking-wide py-3.5 px-4 transition-all duration-200 disabled:opacity-50"
                  >
                    {loading
                      ? "Signing in..."
                      : mfaStep
                      ? "Verify & Continue"
                      : `Continue as ${selectedRole.role}`}
                    {!loading && (
                      <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
                    )}
                  </button>
                </form>
              </div>
            </section>
          </div>
        </main>
      )}
    </div>
  );
}
