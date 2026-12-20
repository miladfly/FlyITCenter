import { HealthAlerts } from "./HostHealth";
import React from "react";
import {
  Building2,
  Network,
  Server,
  Monitor,
  ShieldCheck,
  ArrowUpRight,
  LockKeyhole,
  Command,
  Search,
} from "lucide-react";
import type { Company, Row } from "../api";
type Props = {
  t: (fa: string, en: string) => string;
  fa: boolean;
  companies: Company[];
  company: string;
  active: Company | undefined;
  devices: Row[];
  group: (kind: string) => Row[];
  setPage: (page: string) => void;
  setCompany: (id: string) => void;
  setQuery: (q: string) => void;
  empty: () => React.ReactNode;
};
export function Dashboard({
  t,
  fa,
  companies,
  company,
  active,
  devices,
  group,
  setPage,
  setCompany,
  setQuery,
  empty,
}: Props) {
  return (
    <>
      <div className="stats-grid">
        {[
          [
            Building2,
            companies.length,
            t("شرکت تحت مدیریت", "Managed companies"),
            t("فضاهای کاری مستقل", "Separate company workspaces"),
            "companies",
          ],
          [
            Network,
            group("vlans").length,
            t("شبکه و VLAN", "Networks & VLANs"),
            t("ساختار شبکه مستندشده", "Your documented networks"),
            "vlans",
          ],
          [
            Server,
            group("servers").length + devices.length,
            t("تجهیزات و سرورها", "Devices & servers"),
            t("دارایی‌های شرکت انتخاب‌شده", "Assets in the selected company"),
            "devices",
          ],
          [
            Monitor,
            group("clients").length,
            t("کلاینت ثبت‌شده", "Registered clients"),
            t("آماده برای جست‌وجوی سریع", "Ready for a quick lookup"),
            "clients",
          ],
        ].map(([Icon, count, label, sub, dest]: any, i) => (
          <button
            className="stat-card"
            key={dest}
            onClick={() => setPage(dest)}
          >
            <div className="stat-top">
              <span>{label}</span>
              <span className={"stat-icon c" + i}>
                <Icon size={20} />
              </span>
            </div>
            <div className="stat-value">
              {Number(count).toLocaleString(fa ? "fa-IR" : "en-US")}
              <ArrowUpRight size={19} />
            </div>
            <div className="stat-caption">{sub}</div>
          </button>
        ))}
      </div>
      <HealthAlerts
        hosts={group("hosts")}
        vms={group("servers")}
        t={t}
        open={() => setPage("hosts")}
      />
      <div className="dashboard-grid">
        <section className="panel companies-panel">
          <div className="panel-head">
            <div>
              <h2>
                {t("شرکت‌های شما", "Your companies")}
                <span className="count-badge">{companies.length}</span>
              </h2>
              <p>
                {t(
                  "هر شرکت، یک فضای منظم و مستقل",
                  "One organized space for every company",
                )}
              </p>
            </div>
            <button className="text-btn" onClick={() => setPage("companies")}>
              {t("مشاهده همه", "View all")}
              <ArrowUpRight size={15} />
            </button>
          </div>
          {companies.slice(0, 4).map((c, i) => (
            <button
              key={c.id}
              className={"company-row " + (c.id === company ? "selected" : "")}
              onClick={() => setCompany(c.id)}
            >
              <span className={"company-mark mark" + (i % 4)}>
                {c.name.slice(0, 1)}
              </span>
              <div className="company-details">
                <b>{c.name}</b>
                <small>
                  {c.industry ||
                    t(
                      "زیرساخت و خدمات فناوری اطلاعات",
                      "IT infrastructure & services",
                    )}
                </small>
                <div className="company-metrics">
                  <span>
                    <Server size={13} />
                    {c.counts.servers || 0} {t("سرور", "servers")}
                  </span>
                  <span>
                    <Monitor size={13} />
                    {c.counts.clients || 0} {t("کلاینت", "clients")}
                  </span>
                  <span>
                    <Network size={13} />
                    {c.counts.vlans || 0} VLAN
                  </span>
                </div>
              </div>
              <span className="status-tag">
                {c.id === company
                  ? t("انتخاب‌شده", "Selected")
                  : t("مشاهده", "Explore")}
              </span>
              <ArrowUpRight size={18} />
            </button>
          ))}
          {companies.length === 0 && empty()}
          <div className="company-bottom">
            <span>
              <ShieldCheck size={15} />
              {t(
                "دسترسی هر شرکت به‌صورت مستقل مدیریت می‌شود",
                "Company access is managed independently",
              )}
            </span>
            <LockKeyhole size={14} />
          </div>
        </section>
        <section className="quick-panel">
          <div className="quick-glow" />
          <span className="quick-icon">
            <Command size={24} />
          </span>
          <span className="eyebrow">{t("جست‌وجوی کمتر، حل سریع‌تر", "Less searching. More solving.")}</span>
          <h2>
            {t("کاربر را پیدا کنید.", "Find the person.")}
            <br />
            {t("مشکل را حل کنید.", "Solve the problem.")}
          </h2>
          <p>
            {t(
              "با نام، نام کامپیوتر یا IP جست‌وجو کنید و سریع‌تر به کلاینت موردنظر برسید.",
              "Find any client by name, hostname or IP address. Get to the right device, faster.",
            )}
          </p>
          <button onClick={() => setPage("clients")} className="quick-search">
            <Search size={17} />
            <span>{t("جست‌وجوی کلاینت…", "Find a client…")}</span>
            <ArrowUpRight size={18} />
          </button>
          <div className="quick-foot">
            <span className="mini-avatar">FG</span>
            <span className="mini-avatar">NH</span>
            <span className="mini-avatar">+</span>
            <small>
              {t(
                "اطلاعات موردنیاز، همیشه در دسترس",
                "The details you need, always at hand",
              )}
            </small>
          </div>
        </section>
        <section className="panel network-panel">
          <div className="panel-head">
            <div>
              <h2>{t("شبکه در یک نگاه", "Network at a glance")}</h2>
              <p>
                {active?.name} ·{" "}
                {t("نقشه مستند اتصال‌ها", "Documented connections")}
              </p>
            </div>
            <button className="text-btn" onClick={() => setPage("topology")}>
              {t("نقشه کامل", "Explore topology")}
              <ArrowUpRight size={15} />
            </button>
          </div>
          <div className="map-dashboard-entry">
            <Network size={44} />
            <h3>
              {t(
                "تجهیزات، آپلینک‌ها و ارتباط شعب",
                "Devices, uplinks & site connections",
              )}
            </h3>
            <p>
              {t(
                "نقشه بر اساس پورت‌ها، ارتباط شعب و VMهای ثبت‌شده ساخته می‌شود.",
                "Explore a map generated from your documented ports, site links and VMs.",
              )}
            </p>
            <button className="btn primary" onClick={() => setPage("topology")}>
              {t("بازکردن نقشه گرافیکی", "Open network map")}
              <ArrowUpRight size={17} />
            </button>
          </div>
          <div className="panel-footer">
            <span>
              <i className="legend-dot" />
              {group("links").length}{" "}
              {t("اتصال ثبت‌شده", "documented connections")}
            </span>
            <small>
              {t(
                "نمای شماتیک • بدون پایش زنده",
                "Schematic view · No live monitoring",
              )}
            </small>
          </div>
        </section>
        <section className="panel vlan-panel">
          <div className="panel-head">
            <div>
              <h2>{t("بخش‌های شبکه", "Network segments")}</h2>
              <p>
                {t(
                  "شبکه‌های شرکت انتخاب‌شده",
                  "Networks in your selected company",
                )}
              </p>
            </div>
            <button className="icon-btn" onClick={() => setPage("vlans")}>
              <ArrowUpRight size={18} />
            </button>
          </div>
          <div className="segment-list">
            {group("vlans")
              .slice(0, 5)
              .map((v, i) => (
                <button
                  key={v.id}
                  onClick={() => {
                    setPage("vlans");
                    setTimeout(() => setQuery(v.name), 0);
                  }}
                >
                  <span className={"segment-icon c" + (i % 4)}>
                    <Network size={17} />
                  </span>
                  <div>
                    <b>{v.name}</b>
                    <small className="mono">
                      {v.subnet || t("بازه تعریف نشده", "No subnet defined")}
                    </small>
                  </div>
                  <span className="tag">VLAN {v.vid}</span>
                </button>
              ))}
          </div>
          <button className="panel-link" onClick={() => setPage("vlans")}>
            {t("مشاهده تمام VLANها", "View all VLANs")}
            <ArrowUpRight size={15} />
          </button>
        </section>
      </div>
    </>
  );
}
