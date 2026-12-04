"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Eye,
  EyeOff,
  FileText,
  Loader2,
  LockKeyhole,
  Mail,
  ShieldCheck,
} from "lucide-react";

import { ApiError } from "@/lib/api";
import { loginUser } from "@/lib/auth";
import { useAuth } from "@/components/auth-provider";

export default function LoginPage() {
  const router = useRouter();
  const { refreshUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (!email.trim() || !password) {
      setError("Please enter your email and password.");
      return;
    }

    setLoading(true);

    try {
      await loginUser({
        email: email.trim(),
        password,
      });

      const user = await refreshUser();

      if (!user) {
        setError(
          "Login succeeded, but your session could not be verified. Please try again.",
        );
        return;
      }

      router.replace("/dashboard");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Unable to connect to DocuMind AI. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#080B14] px-5 py-12 text-white">
      <div className="pointer-events-none absolute -left-40 -top-40 h-96 w-96 rounded-full bg-violet-600/20 blur-[120px]" />
      <div className="pointer-events-none absolute -bottom-40 -right-32 h-96 w-96 rounded-full bg-cyan-500/10 blur-[120px]" />

      <div className="relative grid w-full max-w-5xl overflow-hidden rounded-3xl border border-white/10 bg-[#101522]/90 shadow-2xl shadow-black/40 lg:grid-cols-2">
        <section className="hidden flex-col justify-between bg-gradient-to-br from-violet-700 via-indigo-800 to-[#111827] p-12 lg:flex">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15">
              <FileText size={23} />
            </div>
            <span className="text-xl font-semibold tracking-tight">
              DocuMind <span className="text-violet-200">AI</span>
            </span>
          </Link>

          <div className="max-w-sm">
            <div className="mb-6 inline-flex rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs text-violet-100">
              Intelligent document workspace
            </div>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight">
              Your documents.
              <br />
              Your knowledge.
              <br />
              <span className="text-violet-200">One conversation.</span>
            </h1>
            <p className="mt-5 leading-7 text-indigo-100/75">
              Upload your documents, discover meaningful information, and get
              answers grounded in your own knowledge base.
            </p>
          </div>

          <div className="flex items-center gap-2 text-sm text-indigo-100/60">
            <ShieldCheck size={17} />
            Your workspace is private and protected.
          </div>
        </section>

        <section className="flex items-center justify-center px-6 py-12 sm:px-12">
          <div className="w-full max-w-md">
            <Link
              href="/"
              className="mb-10 inline-flex items-center gap-3 lg:hidden"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-600">
                <FileText size={21} />
              </div>
              <span className="text-lg font-semibold">
                DocuMind <span className="text-violet-400">AI</span>
              </span>
            </Link>

            <div className="mb-8">
              <p className="mb-3 text-sm font-medium text-violet-400">
                WELCOME BACK
              </p>
              <h2 className="text-3xl font-semibold tracking-tight">
                Sign in to your account
              </h2>
              <p className="mt-3 text-sm leading-6 text-slate-400">
                Continue exploring your documents with AI.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label
                  htmlFor="email"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Email address
                </label>
                <div className="flex items-center rounded-xl border border-white/10 bg-[#0B101B] px-4 transition focus-within:border-violet-500">
                  <Mail size={18} className="shrink-0 text-slate-500" />
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    placeholder="you@example.com"
                    className="h-12 w-full bg-transparent px-3 text-sm outline-none placeholder:text-slate-600"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Password
                </label>
                <div className="flex items-center rounded-xl border border-white/10 bg-[#0B101B] px-4 transition focus-within:border-violet-500">
                  <LockKeyhole size={18} className="shrink-0 text-slate-500" />
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="Enter your password"
                    className="h-12 w-full bg-transparent px-3 text-sm outline-none placeholder:text-slate-600"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((value) => !value)}
                    className="text-slate-500 transition hover:text-white"
                    aria-label={
                      showPassword ? "Hide password" : "Show password"
                    }
                  >
                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                  </button>
                </div>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300"
                >
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-violet-600 font-medium transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <Loader2 size={18} className="animate-spin" />
                    Signing in...
                  </>
                ) : (
                  <>
                    Sign in
                    <ArrowRight size={18} />
                  </>
                )}
              </button>
            </form>

            <p className="mt-8 text-center text-sm text-slate-400">
              Don't have an account?{" "}
              <Link
                href="/register"
                className="font-semibold text-violet-400 hover:text-violet-300"
              >
                Create account
              </Link>
            </p>

            <p className="mt-10 text-center text-xs text-slate-600">
              Protected access to your personal document workspace.
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
