import { useState } from "react";
import { Check, LockKeyhole } from "lucide-react";
import { fields, labels } from "../config";
import { Row, api } from "../api";
import { Translate, sitePath, media, fmtDate } from "../inventory";
const refs: Record<string, string> = {
  siteId: "sites",
  parentId: "sites",
  hostId: "hosts",
  vlanId: "vlans",
  sourceId: "devices",
  targetId: "devices",
  fromSiteId: "sites",
  toSiteId: "sites",
  sourceDeviceId: "devices",
  targetDeviceId: "devices",
  localVlanId: "vlans",
  remoteVlanId: "vlans",
};
const choices: Record<string, string[]> = {
  platform: ["ESXi", "Hyper-V", "Proxmox", "Other"],
  siteType: [
    "head-office",
    "factory",
    "branch",
    "building",
    "hall",
    "server-room",
  ],
  medium: Object.keys(media),
  purpose: ["uplink", "access", "trunk", "management"],
  vendor: ["Cisco", "MikroTik", "HPE", "Aruba", "Ubiquiti", "Sophos", "Other"],
};
const profiles = [
  ["Cisco Catalyst 2960S-48", "Cisco", 48],
  ["Cisco Catalyst 2960S-24", "Cisco", 24],
  ["Cisco Catalyst 3750G-48", "Cisco", 48],
  ["Cisco Catalyst 3750G-24", "Cisco", 24],
] as const;
type Props = {
  kind: string;
  initial: Partial<Row>;
  rows: Row[];
  company: string;
  t: Translate;
  fa: boolean;
  canVault: boolean;
  busy: boolean;
  run: (fn: () => Promise<void>) => Promise<void>;
  saved: () => Promise<void>;
  rotate: (row: Partial<Row>) => void;
};
export function RecordEditor({
  kind,
  initial,
  rows,
  company,
  t,
  fa,
  canVault,
  busy,
  run,
  saved,
  rotate,
}: Props) {
  const [values, setValues] = useState<any>({
    ports: 24,
    warningDays: 14,
    medium: "ethernet",
    platform: "ESXi",
    siteType: "branch",
    ...initial,
  });
  function update(key: string, value: string) {
    setValues((old: any) => {
      const n = { ...old, [key]: value };
      if (key === "hostId" && value) {
        n.siteId = rows.find((r) => r.id === value)?.siteId || "";
        n.vlanId = "";
      }
      if (key === "siteId") {
        n.hostId = "";
        n.vlanId = "";
      }
      if (key === "fromSiteId") {
        n.sourceDeviceId = "";
        n.localVlanId = "";
      }
      if (key === "toSiteId") {
        n.targetDeviceId = "";
        n.remoteVlanId = "";
      }
      return n;
    });
  }
  function options(key: string) {
    return rows
      .filter(
        (r) =>
          (r.kind === refs[key] ||
            (key === "targetId" && r.kind === "hosts")) &&
          !(key === "parentId" && r.id === initial.id),
      )
      .filter((r) => {
        if (["hostId", "vlanId"].includes(key))
          return (r.siteId || "") === (values.siteId || "");
        return true;
      });
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        run(async () => {
          const body = { ...values };
          if (!body.emailPassword) delete body.emailPassword;
          await api(
            kind === "companies"
              ? "/companies"
              : `/companies/${company}/records/${kind}`,
            "POST",
            body,
          );
          await saved();
        });
      }}
    >
      {kind === "devices" && (
        <label>
          {t("الگوی سریع سوئیچ", "Switch template")}
          <select
            aria-label="Switch template"
            defaultValue=""
            onChange={(e) => {
              const profile = profiles[Number(e.target.value)];
              if (profile)
                setValues({
                  ...values,
                  model: profile[0],
                  vendor: profile[1],
                  ports: profile[2],
                  type: "switch",
                });
            }}
          >
            <option value="">
              {t("انتخاب مدل یا ورود دستی", "Choose a model or enter manually")}
            </option>
            {profiles.map((p, i) => (
              <option value={i} key={p[0]}>
                {p[0]} · {p[2]} ports
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="form-grid">
        {fields[kind]
          .filter(
            (k) =>
              !(
                kind === "vault" &&
                initial.id &&
                ["password", "notes"].includes(k)
              ) &&
              (k !== "emailPassword" || canVault),
          )
          .map((key) => (
            <label
              key={key}
              className={["description", "notes"].includes(key) ? "span-2" : ""}
            >
              {labels[key]?.[fa ? 0 : 1] || key}
              {refs[key] ? (
                <select
                  name={key}
                  value={values[key] || ""}
                  required={["fromSiteId", "toSiteId", "sourceId"].includes(
                    key,
                  )}
                  onChange={(e) => update(key, e.target.value)}
                >
                  <option value="">
                    {key === "siteId"
                      ? t("بدون تخصیص شعبه", "Unassigned")
                      : t(
                          "انتخاب کنید / بدون ارتباط",
                          "Select / no association",
                        )}
                  </option>
                  {options(key).map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.kind === "sites"
                        ? sitePath(rows, r.id)
                        : `${r.name}${r.kind === "vlans" ? " · VLAN " + r.vid : ""}${r.siteId ? " — " + sitePath(rows, r.siteId) : ""}`}
                    </option>
                  ))}
                </select>
              ) : choices[key] ? (
                <select
                  name={key}
                  value={values[key] || ""}
                  onChange={(e) => update(key, e.target.value)}
                >
                  <option value="">—</option>
                  {choices[key].map((v) => (
                    <option value={v} key={v}>
                      {key === "medium" ? media[v][fa ? 0 : 1] : v}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  name={key}
                  type={
                    ["password", "emailPassword"].includes(key)
                      ? "password"
                      : key === "expiresOn"
                        ? "date"
                        : key === "email"
                          ? "email"
                          : ["vid", "ports", "warningDays"].includes(key)
                            ? "number"
                            : "text"
                  }
                  required={["name", "vid", "expiresOn"].includes(key)}
                  value={values[key] ?? ""}
                  onChange={(e) => update(key, e.target.value)}
                  dir={
                    ["ip", "email", "voip", "subnet", "gateway"].includes(key)
                      ? "ltr"
                      : undefined
                  }
                  autoComplete={
                    ["password", "emailPassword"].includes(key)
                      ? "new-password"
                      : undefined
                  }
                />
              )}
              {key === "expiresOn" && values[key] && (
                <small className="field-hint">
                  {t("تقویم میلادی · معادل شمسی: ", "Gregorian calendar · Solar Hijri: ")}
                  {fmtDate(values[key], true)}
                </small>
              )}
            </label>
          ))}
      </div>
      {kind === "clients" && (
        <p className="muted">
          {t(
            "رمز ایمیل فقط در خزانهٔ رمزنگاری‌شده ذخیره می‌شود؛ از دکمهٔ قفل کنار کلاینت می‌توانید آن را با تأیید هویت ببینید.",
            "Email passwords are stored only in the encrypted vault. Use the client lock button to reveal after re-authentication.",
          )}
        </p>
      )}
      {kind === "circuits" && (
        <p className="muted">
          {t(
            "VLAN مبدأ و مقصد می‌توانند متفاوت باشند. این اطلاعات مستندسازی است و تنظیمات تجهیزات را تغییر نمی‌دهد.",
            "Source and destination VLANs may differ. This documents the connection; it does not configure equipment.",
          )}
        </p>
      )}
      {kind === "links" && (
        <p className="muted">
          {t(
            "برای مقصد ثبت‌نشده، نام مقصد را دستی بنویسید. هر ارتباط را با پورت دقیق مبدأ و مقصد ثبت کنید.",
            "For an undocumented endpoint, enter its name manually. Use exact source and destination ports.",
          )}
        </p>
      )}
      {kind === "vault" && initial.id && (
        <button
          type="button"
          className="btn full"
          onClick={() => rotate(initial)}
        >
          <LockKeyhole size={16} />
          {t("تغییر امن رمز ذخیره‌شده", "Rotate stored secret")}
        </button>
      )}
      <button className="btn primary full" disabled={busy}>
        {t("ذخیره اطلاعات", "Save record")}
        <Check size={17} />
      </button>
    </form>
  );
}
