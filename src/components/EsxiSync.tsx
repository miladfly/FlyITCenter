import { useEffect, useRef, useState } from "react";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { api, Row } from "../api";
import type { Translate } from "../inventory";

type Report = {
  created: number;
  updated: number;
  skipped: string[];
  unseen: string[];
};
export function EsxiSync({
  company,
  host,
  t,
  refresh,
}: {
  company: string;
  host: Row;
  t: Translate;
  refresh: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [report, setReport] = useState<Report | null>(null);
  const active = useRef(false);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  const base = "/companies/" + company + "/hosts/" + host.id + "/esxi/";
  async function sync(form: HTMLFormElement) {
    if (busy) return;
    setReport(null);
    setError("");
    setBusy(t("بررسی گواهی هاست…", "Checking host certificate…"));
    const credentials = new FormData(form);
    form.reset();
    try {
      const cert = await api(base + "certificate", "POST", {});
      if (!active.current) return;
      if (cert.changed)
        throw new Error(
          t(
            "گواهی هاست تغییر کرده است. رمز ارسال نشد.",
            "Certificate changed. Password withheld.",
          ),
        );
      if (
        !cert.trusted &&
        !window.confirm(
          [
            host.name,
            cert.ip + " · SHA-256",
            cert.fingerprint.match(/../g).join(":"),
            t(
              "فقط در صورت تطابق با اثرانگشت معتبر هاست تأیید کنید.",
              "Confirm only if this matches your trusted certificate fingerprint.",
            ),
          ].join("\n\n"),
        )
      )
        return;
      setBusy(
        t(
          "دریافت مشخصات و به‌روزرسانی ماشین‌ها…",
          "Reading the host and updating VMs…",
        ),
      );
      const result = await api(base + "sync", "POST", {
        username: credentials.get("esxiUser"),
        password: credentials.get("esxiPassword"),
        fingerprint: cert.fingerprint,
      });
      if (!active.current) return;
      setReport(result);
      setOpen(false);
      await refresh();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  return (
    <div className="esxi-sync">
      <button
        className="btn"
        disabled={!!busy || !host.ip}
        onClick={() => {
          setOpen(!open);
          setError("");
          setReport(null);
        }}
      >
        <RefreshCw size={16} />
        {open ? t("بستن", "Close") : t("همگام‌سازی ESXi", "Sync ESXi")}
      </button>
      {!host.ip && (
        <small>
          {t("ابتدا IP مدیریت را ثبت کنید.", "Add the management IP first.")}
        </small>
      )}
      {open && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            sync(event.currentTarget);
          }}
        >
          <div className="info-banner">
            <ShieldCheck size={17} />
            {t(
              "حساب فقط‌خواندنی هاست · HTTPS روی ۴۴۳ · رمز ذخیره نمی‌شود.",
              "Read-only host account · HTTPS 443 · Password not saved.",
            )}
          </div>
          <label>
            {t("نام کاربری ESXi", "ESXi username")}
            <input
              dir="ltr"
              name="esxiUser"
              autoComplete="off"
              required
              disabled={!!busy}
            />
          </label>
          <label>
            {t("رمز هاست", "Host password")}
            <input
              dir="ltr"
              name="esxiPassword"
              type="password"
              autoComplete="off"
              required
              disabled={!!busy}
            />
          </label>
          <button className="btn primary" disabled={!!busy}>
            {busy || t("دریافت و به‌روزرسانی", "Fetch and update")}
          </button>
        </form>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {report && (
        <div role="status" className="info-banner">
          <div>
            <b>
              {t("جدید", "New")} {report.created} · {t("به‌روزشده", "Updated")}{" "}
              {report.updated}
            </b>
            {report.skipped.length > 0 && (
              <p>
                {t("نیازمند بررسی تطبیق", "Review identity")} ·{" "}
                {report.skipped.join("، ")}
              </p>
            )}
            {report.unseen.length > 0 && (
              <p>
                {t("بدون تغییر در این دریافت", "Unchanged in this run")} ·{" "}
                {report.unseen.join("، ")}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
