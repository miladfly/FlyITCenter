import React from "react";
import {
  Globe2,
  Network,
  Server,
  Monitor,
  ShieldCheck,
  ArrowLeft,
} from "lucide-react";
import { api, setCSRF } from "../api";
type Props = {
  logo: React.ReactNode;
  t: (fa: string, en: string) => string;
  fa: boolean;
  setLang: (lang: string) => void;
  setup: boolean;
  setSetup: (value: boolean) => void;
  setUser: (user: any) => void;
  run: (fn: () => Promise<void>) => Promise<void>;
  busy: boolean;
  error: string;
};
export function AuthScreen({
  logo,
  t,
  fa,
  setLang,
  setup,
  setSetup,
  setUser,
  run,
  busy,
  error,
}: Props) {
  return (
    <div className="auth-page">
      <section className="auth-art">
        {logo}
        <div className="orbit">
          <Network size={70} />
          <span className="orbit-node one">
            <Server />
          </span>
          <span className="orbit-node two">
            <Monitor />
          </span>
          <span className="orbit-node three">
            <ShieldCheck />
          </span>
        </div>
        <h1>
          {t("تمام زیرساخت شما،", "Your infrastructure,")}
          <br />
          <em>{t("در یک فضای منظم.", "beautifully connected.")}</em>
        </h1>
        <p>
          {t(
            "از اولین پورت تا آخرین رمز عبور؛ یک خانه برای اطلاعات IT شرکت‌های شما.",
            "From the first port to the last password. One home for your clients’ IT knowledge.",
          )}
        </p>
        <small>{t("سازمان‌دهی · اتصال · محافظت", "Organize. Connect. Protect.")}</small>
      </section>
      <section className="auth-form">
        <button
          className="btn language"
          onClick={() => setLang(fa ? "en" : "fa")}
        >
          <Globe2 size={16} />
          {fa ? "English" : "فارسی"}
        </button>
        <div className="auth-box">
          <span className="eyebrow">YOUR IT, ALL TOGETHER</span>
          <h2>
            {setup
              ? t("فضای کاری خود را بسازید", "Create your workspace")
              : t("به Fly IT Center خوش آمدید", "Welcome to Fly IT Center")}
          </h2>
          <p>
            {setup
              ? t(
                  "حساب مدیر اصلی را با کلید راه‌اندازی محلی ایجاد کنید.",
                  "Create the administrator account using your local setup key.",
                )
              : t(
                  "برای دسترسی به اطلاعات شرکت‌ها وارد شوید.",
                  "Sign in to your company workspace.",
                )}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const b = Object.fromEntries(new FormData(e.currentTarget));
              run(async () => {
                if (setup) await api("/setup", "POST", b);
                await api("/login", "POST", b);
                const u = await api("/me");
                setCSRF(u.csrf);
                setUser(u);
                setSetup(false);
              });
            }}
          >
            {setup && (
              <>
                <label>
                  {t("کلید راه‌اندازی", "Setup key")}
                  <input
                    name="token"
                    type="password"
                    required
                    autoComplete="off"
                  />
                  <small>
                    {t(
                      "فایل .local/bootstrap.txt در پوشه پروژه",
                      "Project file: .local/bootstrap.txt",
                    )}
                  </small>
                </label>
                <label>
                  {t("نام شما", "Your name")}
                  <input name="name" required />
                </label>
              </>
            )}
            <label>
              {t("نام کاربری", "Username")}
              <input
                name="username"
                autoComplete="username"
                required
                placeholder="admin"
              />
            </label>
            <label>
              {t("رمز عبور", "Password")}
              <input
                name="password"
                type="password"
                autoComplete={setup ? "new-password" : "current-password"}
                minLength={setup ? 12 : 1}
                maxLength={256}
                required
                placeholder={
                  setup
                    ? t("حداقل ۱۲ کاراکتر", "At least 12 characters")
                    : "••••••••••••"
                }
              />
            </label>
            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}
            <button disabled={busy} className="btn primary full">
              {busy
                ? t("در حال بررسی…", "Working…")
                : setup
                  ? t("ایجاد حساب و ورود", "Create account & sign in")
                  : t("ورود به فضای کاری", "Sign in to workspace")}
              <ArrowLeft size={17} />
            </button>
          </form>
          <div className="auth-foot">
            <ShieldCheck size={16} />
            {t(
              "رمزنگاری AES-256-GCM • دسترسی کنترل‌شده",
              "AES-256-GCM encryption · Scoped access",
            )}
          </div>
        </div>
        <small className="auth-bottom">Fly IT Center · Built for clarity</small>
      </section>
    </div>
  );
}
