import { useEffect, useState, useRef } from "react";
import {
  Radio,
  Download,
  ShieldCheck,
  RefreshCw,
  Check,
  Network,
} from "lucide-react";
import { api, Row } from "../api";
import { Translate } from "../inventory";
const commands = [
  "show version",
  "show interfaces status",
  "show interfaces switchport",
  "show interfaces trunk",
  "show vlan brief",
  "show cdp neighbors detail",
];
function download(name: string, data: string, type: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function SwitchDiscovery({
  company,
  device,
  t,
  canWrite,
  refresh,
  vault,
}: {
  refresh: () => Promise<void>;
  vault: Row[];
  company: string;
  device: Row;
  t: Translate;
  canWrite: boolean;
}) {
  const [history, setHistory] = useState<any[]>([]),
    [snapshot, setSnapshot] = useState<any>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [username, setUsername] = useState(""),
    [password, setPassword] = useState(""),
    [enable, setEnable] = useState(""),
    [vaultId, setVaultId] = useState(""),
    [stage, setStage] = useState(""),
    [message, setMessage] = useState(""),
    [port, setPort] = useState(22),
    [form, setForm] = useState(false),
    [outputs, setOutputs] = useState<Record<string, string>>({}),
    [filter, setFilter] = useState("all"),
    [selected, setSelected] = useState("");
  const base = `/companies/${company}/devices/${device.id}`;
  useEffect(() => {
    let active = true;
    api(base + "/discovery")
      .then((h) => {
        if (active) {
          setHistory(h);
          setSnapshot(
            h.find((r: any) => r.state === "accepted") || h[0] || null,
          );
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [base]);
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await fn();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
      setPassword("");
      setEnable("");
      setStage("");
    }
  };
  const receive = async (path: string, body: any) => {
    const r = await api(base + path, "POST", body);
    setSnapshot(r);
    if (r.sync && mounted.current) await refresh();
    setHistory(await api(base + "/discovery"));
    setForm(false);
    setFilter("all");
    setSelected("");
  };
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const reason = !device.ip
    ? t("آدرس مدیریت تجهیز را وارد کنید", "Set a management IP")
    : !username.trim() || !password
      ? t("نام کاربری و رمز را وارد کنید", "Enter username and password")
      : !Number.isInteger(port) || port < 1 || port > 65535
        ? t("پورت نامعتبر است", "Invalid port")
        : "";
  const connect = (testOnly: boolean) =>
    run(async () => {
      setStage(t("بررسی هویت سوئیچ…", "Checking switch identity…"));
      const key = await api(base + "/ssh-key", "POST", { port });
      if (!mounted.current) return;
      if (key.changed)
        throw new Error(
          t(
            "کلید SSH این تجهیز تغییر کرده است. ارسال رمز متوقف شد. هویت دستگاه را بررسی کنید.",
            "SSH host key changed. Credentials were withheld. Verify this device.",
          ),
        );
      if (
        !key.trusted &&
        !window.confirm(
          [
            device.name,
            device.ip + ":" + port,
            key.fingerprint,
            t(
              "این اثرانگشت را با کلید معتبر سوئیچ مقایسه کنید. فقط در صورت تطابق، اتصال و ثبت کلید را تأیید کنید.",
              "Compare with a trusted host key. Only confirm to connect and remember this key if it matches.",
            ),
          ].join("\n\n"),
        )
      )
        return;
      const body = {
        port,
        username: username.trim(),
        enable,
        testOnly,
        fingerprint: key.fingerprint,
        ...(vaultId ? { vaultId, accountPassword: password } : { password }),
      };
      setStage(
        testOnly
          ? t("آزمون ورود و دسترسی…", "Testing sign-in and prompt…")
          : t(
              "ورود و دریافت اطلاعات پورت‌ها و VLANها…",
              "Signing in and collecting ports and VLANs…",
            ),
      );
      if (testOnly) {
        await api(base + "/discovery", "POST", body);
        setMessage(
          t(
            "ورود موفق بود. برای دریافت، رمز را دوباره وارد کنید.",
            "Login succeeded. Re-enter your password to collect.",
          ),
        );
      } else await receive("/discovery", body);
    });
  const ports = (snapshot?.ports || []).filter(
    (p: any) =>
      filter === "all" ||
      (filter === "up" ? p.state === "connected" : p.mode === filter),
  );
  const current = snapshot?.ports.find((p: any) => p.name === selected);
  const csv = () => {
    const cols = [
      "name",
      "description",
      "state",
      "mode",
      "adminMode",
      "operMode",
      "accessVlan",
      "nativeVlan",
      "allowedVlans",
      "speed",
      "duplex",
    ];
    const cell = (v: any) => {
      let s = String(v ?? "");
      if (/^[\s]*[=+@-]/.test(s)) s = "'" + s;
      return '"' + s.replaceAll('"', '""') + '"';
    };
    download(
      "switch-ports.csv",
      "\uFEFF" +
        [
          cols.join(","),
          ...snapshot.ports.map((p: any) =>
            cols.map((c) => cell(p[c])).join(","),
          ),
        ].join("\r\n"),
      "text/csv;charset=utf-8",
    );
  };
  return (
    <section className="panel discovery-panel">
      <div className="panel-head">
        <div>
          <span className="discovery-eyebrow">
            <Radio size={14} />
            {t("دریافت مقطعی • Cisco IOS", "ON-DEMAND • CISCO IOS")}
          </span>
          <h2>{t("وضعیت دریافتی سوئیچ", "Switch observations")}</h2>
          <p>
            {t(
              "اطلاعات آخرین دریافت؛ مانیتورینگ زنده نیست.",
              "A point-in-time snapshot, not live monitoring.",
            )}{" "}
            {device.ip ? (
              <code>{device.ip}</code>
            ) : (
              <b className="error-text">
                {t("ابتدا IP مدیریت را ثبت کنید", "Set the management IP first")}
              </b>
            )}
          </p>
        </div>
        {canWrite && (
          <button
            className="btn primary"
            disabled={busy}
            onClick={() => {
              setForm(!form);
              setPassword("");
              setEnable("");
              setError("");
              setMessage("");
            }}
          >
            <RefreshCw size={16} />
            {t("دریافت اطلاعات", "Collect information")}
          </button>
        )}
      </div>
      {form && (
        <div className="discovery-form">
          <div className="info-banner">
            <ShieldCheck size={18} />
            {t(
              "فقط بار اول، اثرانگشت سوئیچ را بررسی و تأیید کنید. رمز اتصال ذخیره نمی‌شود.",
              "Verify the switch fingerprint once. Connection passwords are not saved.",
            )}
          </div>
          <fieldset disabled={busy}>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                if (!busy && !reason) connect(false);
              }}
            >
              <div className="discovery-inputs">
                <label>
                  {t("نام کاربری SSH", "SSH username")}
                  <input
                    name="sshUsername"
                    dir="ltr"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    autoComplete="off"
                  />
                </label>
                <label>
                  {vaultId
                    ? t("رمز حساب Fly IT Center", "Fly IT Center password")
                    : t("رمز SSH", "SSH password")}
                  <input
                    name="sshPassword"
                    dir="ltr"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    autoComplete="off"
                  />
                </label>
                <label>
                  {t("پورت SSH", "SSH port")}
                  <input
                    type="number"
                    min="1"
                    max="65535"
                    value={port || ""}
                    onChange={(e) => setPort(Number(e.target.value))}
                  />
                </label>
              </div>
              <details>
                <summary>
                  {t(
                    "تنظیمات پیشرفته • Enable و خزانه",
                    "Advanced • Enable and vault",
                  )}
                </summary>
                <label>
                  {t("رمز Enable (اختیاری)", "Enable password (optional)")}
                  <input
                    type="password"
                    autoComplete="off"
                    value={enable}
                    onChange={(e) => setEnable(e.target.value)}
                  />
                </label>
                <label>
                  {t("منبع رمز SSH", "SSH password source")}
                  <select
                    value={vaultId}
                    onChange={(e) => {
                      setVaultId(e.target.value);
                      setPassword("");
                      setUsername(
                        vault.find((row) => row.id === e.target.value)
                          ?.username || "",
                      );
                    }}
                  >
                    <option value="">{t("ورود دستی", "Manual entry")}</option>
                    {vault.map((row) => (
                      <option key={row.id} value={row.id}>
                        {row.name} · {row.username}
                      </option>
                    ))}
                  </select>
                </label>
              </details>
              <div className="inline">
                <button className="btn primary" disabled={!!reason}>
                  <RefreshCw size={16} />
                  {t("دریافت و به‌روزرسانی", "Fetch and update")}
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={!!reason}
                  onClick={() => connect(true)}
                >
                  {t("تست اتصال", "Test connection")}
                </button>
              </div>
            </form>
          </fieldset>
          {busy ? (
            <p role="status" className="info-banner">
              {stage}{" "}
              {t(
                "ممکن است تا ۹۰ ثانیه طول بکشد.",
                "This may take up to 90 seconds.",
              )}
            </p>
          ) : (
            <p className="muted" role="status">
              {message || reason}
            </p>
          )}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <fieldset disabled={busy}>
            <details>
              <summary>
                {t(
                  "ورود خروجی فرمان‌ها بدون اتصال مستقیم",
                  "Import command output without a direct connection",
                )}
              </summary>
              <p>
                {t(
                  "خروجی فرمان‌های زیر را از ترمینال کپی کنید؛ running-config وارد نکنید.",
                  "Paste these show-command outputs from your terminal; do not paste running-config.",
                )}
              </p>
              {commands.map((c) => (
                <label key={c}>
                  <code>{c}</code>
                  <textarea
                    dir="ltr"
                    rows={3}
                    value={outputs[c] || ""}
                    onChange={(e) =>
                      setOutputs({ ...outputs, [c]: e.target.value })
                    }
                  />
                </label>
              ))}
              <button
                className="btn"
                disabled={!Object.values(outputs).some(Boolean)}
                onClick={() =>
                  run(() => receive("/discovery/text", { outputs }))
                }
              >
                {t("بررسی خروجی فرمان‌ها", "Review command output")}
              </button>
            </details>
          </fieldset>
        </div>
      )}
      {!form && busy && (
        <p className="info-banner" role="status">
          {t(
            "در حال دریافت و بررسی؛ ممکن است تا ۹۰ ثانیه طول بکشد…",
            "Collecting and checking; this may take up to 90 seconds…",
          )}
        </p>
      )}
      {!form && error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!snapshot ? (
        <div className="discovery-empty">
          <Network size={36} />
          <h3>{t("هنوز دریافتی ثبت نشده", "No observations yet")}</h3>
          <p>
            {t(
              "یک بار متصل شوید تا نمای پورت‌ها، VLANها و همسایه‌ها ساخته شود.",
              "Connect once to build a view of ports, VLANs and neighbors.",
            )}
          </p>
        </div>
      ) : (
        <>
          <div className="discovery-toolbar">
            <select
              aria-label="Discovery history"
              value={snapshot.id}
              onChange={(e) => {
                setSnapshot(history.find((h) => h.id === e.target.value));
                setSelected("");
              }}
            >
              {history.map((h) => (
                <option key={h.id} value={h.id}>
                  {new Date(h.created).toLocaleString(t("fa-IR", "en-US"), {
                    timeZone: "Asia/Tehran",
                  })}{" "}
                  ·{" "}
                  {h.source === "ssh" ? "SSH" : t("خروجی متنی", "Text output")}{" "}
                  ·{" "}
                  {h.state === "accepted"
                    ? t("تأییدشده", "Accepted")
                    : t("پیش‌نمایش", "Preview")}
                </option>
              ))}
            </select>
            <div className="inline">
              <button className="btn" onClick={csv}>
                <Download size={15} />
                CSV
              </button>
              <button
                className="btn"
                onClick={() =>
                  download(
                    "switch-snapshot.json",
                    JSON.stringify(snapshot, null, 2),
                    "application/json",
                  )
                }
              >
                JSON
              </button>
              {canWrite &&
                !snapshot.sync &&
                (snapshot.state === "pending" ||
                  snapshot.id ===
                    history.find((item) => item.state === "accepted")?.id) && (
                  <button
                    className="btn primary"
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        await api(
                          base + "/discovery/" + snapshot.id + "/accept",
                          "POST",
                          {},
                        );
                        if (mounted.current) await refresh();
                        const h = await api(base + "/discovery");
                        setHistory(h);
                        setSnapshot(h.find((r: any) => r.id === snapshot.id));
                      })
                    }
                  >
                    <Check size={16} />
                    {t("تأیید و به‌روزرسانی", "Apply to inventory")}
                  </button>
                )}
            </div>
          </div>
          <div className="observation-meta">
            <span className="tag">
              {snapshot.state === "pending"
                ? t("پیش‌نمایش؛ هنوز تأیید نشده", "Preview; not yet accepted")
                : t("نتیجهٔ تأییدشده", "Accepted snapshot")}
            </span>
            <span>{snapshot.identity.model || "—"}</span>
            <code>
              {snapshot.identity.serial || t("سریال نامشخص", "Serial unknown")}
            </code>
            <span>{snapshot.identity.version}</span>
          </div>
          {snapshot.sync && (
            <div className="info-banner">
              <Check size={16} />
              {t("به‌روزرسانی موجودی", "Inventory updated")} ·{" "}
              {new Date(snapshot.sync.at).toLocaleString()} ·{" "}
              {snapshot.sync.vlans} VLAN · {snapshot.sync.links}{" "}
              {t("اتصال", "links")} · {snapshot.sync.skipped}{" "}
              {t("نیازمند بررسی", "to review")}
            </div>
          )}
          <div className="discovery-stats">
            {[
              [snapshot.ports.length, t("پورت شناسایی‌شده", "Observed ports")],
              [
                snapshot.ports.filter((p: any) => p.state === "connected")
                  .length,
                t("لینک فعال هنگام دریافت", "Links up at collection"),
              ],
              [
                snapshot.ports.filter((p: any) => p.mode === "trunk").length,
                t("ترانک", "Trunks"),
              ],
              [snapshot.vlans.length, "VLAN"],
            ].map(([n, label]) => (
              <div key={String(label)}>
                <b>{n}</b>
                <span>{label}</span>
              </div>
            ))}
          </div>
          {snapshot.warnings.length > 0 && (
            <div className="info-banner">
              {t(
                "دریافت ناقص یا نیازمند بررسی؛ مقدار نامعلوم به معنی صفر یا قطع بودن نیست.",
                "Partial observations need review; unknown does not mean zero or down.",
              )}
              <ul>
                {snapshot.warnings.map((w: string) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="discovery-filters">
            {[
              ["all", t("همه پورت‌ها", "All ports")],
              ["up", t("لینک فعال", "Link up")],
              ["trunk", "Trunk"],
              ["access", "Access"],
            ].map(([key, label]) => (
              <button
                key={key}
                className={"btn " + (filter === key ? "primary" : "")}
                onClick={() => setFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="observed-rack" dir="ltr">
            {ports.map((p: any) => (
              <button
                key={p.name}
                className={
                  "observed-port " +
                  (p.state === "connected" ? "up " : "") +
                  (p.mode === "trunk" ? "trunk " : "") +
                  (selected === p.name ? "selected" : "")
                }
                onClick={() => setSelected(p.name)}
                title={`${p.name} · ${p.mode || "?"} · VLAN ${p.accessVlan ?? "?"}`}
              >
                <span className="port-led" />
                <span className="jack" />
                <b>{p.name}</b>
                <small>
                  {p.mode === "trunk"
                    ? "TRUNK"
                    : p.accessVlan !== undefined
                      ? "VLAN " + p.accessVlan
                      : "—"}
                </small>
              </button>
            ))}
          </div>
          {current && (
            <div className="observed-detail">
              <h3 dir="ltr">
                {current.name} · {current.description}
              </h3>
              <div className="observation-meta">
                {[
                  "state",
                  "mode",
                  "adminMode",
                  "operMode",
                  "accessVlan",
                  "nativeVlan",
                  "allowedVlans",
                  "speed",
                  "duplex",
                ].map((k) => (
                  <span key={k}>
                    <small>
                      {
                        (
                          {
                            state: t("وضعیت", "State"),
                            mode: t("حالت", "Mode"),
                            adminMode: t(
                              "حالت تنظیم‌شده",
                              "Administrative mode",
                            ),
                            operMode: t("حالت عملیاتی", "Operational mode"),
                            accessVlan: "Access VLAN",
                            nativeVlan: "Native VLAN",
                            allowedVlans: "Allowed VLANs",
                            speed: t("سرعت", "Speed"),
                            duplex: "Duplex",
                          } as any
                        )[k]
                      }
                    </small>
                    <b dir="ltr">{current[k] ?? "—"}</b>
                  </span>
                ))}
              </div>
              {snapshot.neighbors
                .filter((n: any) => n.localPort === current.name)
                .map((n: any, i: number) => (
                  <p key={i} dir="ltr">
                    CDP: {n.name} → {n.remotePort}
                  </p>
                ))}
            </div>
          )}
          <details className="discovery-diff">
            <summary>
              {t(
                "تغییرات نسبت به آخرین نتیجهٔ تأییدشده",
                "Changes since the last accepted snapshot",
              )}
            </summary>
            <p>
              {t("پورت جدید", "New ports")}:{" "}
              {snapshot.changes.new.join(", ") || "—"}
            </p>
            <p>
              {t("مشاهده‌نشده؛ حذف نمی‌شود", "Not observed; not deleted")}:{" "}
              {snapshot.changes.notObserved.join(", ") || "—"}
            </p>
            {snapshot.changes.changed.map((c: any) => (
              <p key={c.port}>
                {c.port}: {c.fields.join(", ")}
              </p>
            ))}
            <p>
              {t(
                "دریافت SSH یا تأیید خروجی متنی، مشخصات تجهیز و VLANهای پورت‌ها و شعبه را به‌روز می‌کند.",
                "SSH sync or applying text output updates device, port and site VLAN data.",
              )}
            </p>
          </details>
        </>
      )}
    </section>
  );
}
