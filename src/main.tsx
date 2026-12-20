import {ReclassifyDialog} from "./components/ReclassifyDialog";
import {BackupPanel} from "./components/BackupPanel";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Building2,
  Network,
  Server,
  Monitor,
  ShieldCheck,
  Users,
  History,
  Search,
  Plus,
  ChevronDown,
  ArrowUpRight,
  ArrowLeft,
  ArrowRight,
  Globe2,
  LogOut,
  Upload,
  LockKeyhole,
  Eye,
  Copy,
  X,
  Check,
  SwitchCamera,
  MoreHorizontal,
  Activity,
  Layers,
  Command,
  Settings2,
  FileSpreadsheet,
  CheckCircle2,
  Trash2,
  Pencil,
  Link2,
  Download,
  PanelLeftClose,
} from "lucide-react";
import "@fontsource/vazirmatn/400.css";
import "@fontsource/vazirmatn/500.css";
import "@fontsource/vazirmatn/600.css";
import "@fontsource/vazirmatn/700.css";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import { api, setCSRF, Row, Company } from "./api";
import "./style.css";
import { navs, fields, labels } from "./config";
import { Dashboard } from "./components/Dashboard";
import { AuthScreen } from "./components/AuthScreen";
import { Devices } from "./components/Devices";
import { Moon, Sun } from "lucide-react";
import { RecordEditor } from "./components/RecordEditor";
import { ImportDialog } from "./components/ImportDialog";
import { Topology } from "./components/Topology";
import {
  SitesView,
  HostsView,
  CircuitsView,
  RenewalBanner,
} from "./components/InventoryViews";
import { sitePath, inScope, connectedPorts, fmtDate, fmtNum, fmtTime } from "./inventory";
import { pageIntro, auditLabel, IMPORT_PAGES } from "./config";
function App() {
  const [lang, setLang] = useState(localStorage.getItem("rooja-lang") || "fa");
  const fa = lang === "fa";
  const [scope, setScope] = useState("");
  const [alerts, setAlerts] = useState<any[]>([]);
  const [theme, setTheme] = useState(
    localStorage.getItem("fly-theme") || "light",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("fly-theme", theme);
  }, [theme]);

  const t = (a: string, b: string) => (fa ? a : b);
  const [user, setUser] = useState<any>(null),
    [loaded, setLoaded] = useState(false),
    [setup, setSetup] = useState(false),
    [page, changePage] = useState("dashboard"),
    [companies, setCompanies] = useState<Company[]>([]),
    [company, setCompany] = useState(""),
    [rows, setRows] = useState<Row[]>([]),
    [query, setQuery] = useState(""),
    [modal, setModal] = useState<any>(null),
    [notice, setNotice] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [audit, setAudit] = useState<any[]>([]),
    [access, setAccess] = useState<any>({ users: [], roles: [] }),
    [selectedDevice, setSelectedDevice] = useState(""),
    [selectedPort, setSelectedPort] = useState<number | null>(null),
    [revealed, setRevealed] = useState<any>(null),
    [mobile, setMobile] = useState(false);
  useEffect(() => {
    document.documentElement.dir = fa ? "rtl" : "ltr";
    document.documentElement.lang = lang;
    localStorage.setItem("rooja-lang", lang);
  }, [lang]);
  useEffect(() => {
    api("/status").then((d) => setSetup(d.setup));
    api("/me")
      .then((u) => {
        setCSRF(u.csrf);
        setUser(u);
      })
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);
  useEffect(() => {
    if (user) refresh();
  }, [user]);
  useEffect(() => {
    setRows([]);
    setScope("");
    setSelectedDevice("");
    setSelectedPort(null);
    setQuery("");
    let active = true;
    if (user && company)
      api(`/companies/${company}/records`)
        .then((data) => {
          if (active) setRows(data);
        })
        .catch((e) => {
          if (active) setError(e.message);
        });
    return () => {
      active = false;
    };
  }, [company, user]);
  useEffect(() => {
    if (user && page === "audit")
      api("/audit")
        .then(setAudit)
        .catch((e) => setError(e.message));
    if (user && page === "access")
      api("/access")
        .then(setAccess)
        .catch((e) => setError(e.message));
  }, [page, user]);
  function setPage(next:string){ setQuery(""); changePage(next); }
  // Escape closes the open dialog, like the close button.
  useEffect(() => {
    if (!modal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) {
        setModal(null);
        setRevealed(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modal, busy]);
  useEffect(() => {
    if (notice) {
      const id = setTimeout(() => setNotice(""), 3500);
      return () => clearTimeout(id);
    }
  }, [notice]);
  useEffect(() => {
    if (revealed) {
      const id = setTimeout(() => setRevealed(null), 20000);
      return () => clearTimeout(id);
    }
  }, [revealed]);
  useEffect(() => {
    if (!user) return;
    const load = () =>
      api("/renewal-alerts")
        .then(setAlerts)
        .catch(() => {});
    load();
    const timer = setInterval(load, 60000);
    return () => clearInterval(timer);
  }, [user]);
  async function refresh() {
    setAlerts(await api("/renewal-alerts"));
    const c = await api("/companies");
    setCompanies(c);
    if (!c.some((item:Company)=>item.id===company)) {setCompany(c[0]?.id || ""); return;}
    if (company) setRows(await api(`/companies/${company}/records`));
  }
  function open(m: any) {
    setError("");
    if (m.type === "edit")
      m = {
        ...m,
        values: {
          ...(["companies", "sites", "circuits"].includes(m.kind)
            ? {}
            : { siteId: scope === "unassigned" ? "" : scope }),
          ...m.values,
        },
      };
    setModal(m);
  }
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const can = (p: string) => user?.permissions?.includes(p);
  const active = companies.find((c) => c.id === company);
  const group = (kind: string) =>
    rows
      .filter((r) => r.kind === kind && inScope(rows, r, scope))
      .sort((a, b) =>
        kind === "vlans"
          ? Number(a.vid) - Number(b.vid)
          : kind === "devices"
            ? Number(/core/i.test(b.name)) - Number(/core/i.test(a.name)) ||
              a.name.localeCompare(b.name)
            : a.name.localeCompare(b.name),
      );
  const filtered = (kind: string) =>
    group(kind).filter((r) =>
      Object.entries(r).some(([field,value]) =>
        field !== "id" && field !== "kind" && !field.endsWith("Id") &&
        !field.startsWith("_") && String(value ?? "").toLowerCase().includes(query.trim().toLowerCase()),
      ),
    );
  const title = navs.find((n) => n[0] === page);
  const devices = group("devices");
  const device = devices.find((d) => d.id === selectedDevice) || devices[0];
  const linkFor = (port: number) =>
    rows.filter(
      (r) =>
        r.kind === "links" &&
        device &&
        connectedPorts(r, device).includes(port),
    );
  const cell = (r: Row, key: string) =>
    ["siteId", "parentId", "fromSiteId", "toSiteId"].includes(key)
      ? sitePath(rows, r[key]) || t("بدون تخصیص", "Unassigned")
      : key === "hostId"
        ? rows.find((h) => h.id === r.hostId)?.name || "—"
        : key === "vlanId"
          ? rows.find((h) => h.id === r.vlanId)?.vid || "—"
          : key === "expiresOn"
            ? <span title={r[key]}>{fmtDate(r[key], fa)}</span>
            : key === "warningDays"
              ? t(`${fmtNum(r[key] ?? 14, true)} روز`, `${r[key] ?? 14} days`)
              : r[key] || "—";
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setNotice(t("کپی شد", "Copied to clipboard"));
    } catch {
      setError(
        t(
          "دسترسی به کلیپ‌بورد فراهم نیست؛ مقدار را دستی کپی کنید.",
          "Clipboard unavailable. Please copy the value manually.",
        ),
      );
    }
  }
  const addButton = (kind: string) =>
    can("write") && (kind !== "vault" || can("vault")) && (
      <button
        className="btn primary"
        onClick={() => open({ type: "edit", kind, values: {} })}
      >
        <Plus size={17} />
        {t(
          "افزودن " + (kind === "vlans" ? "VLAN" : "مورد جدید"),
          "Add " + (kind === "vlans" ? "VLAN" : "new"),
        )}
      </button>
    );
  const empty = (text?: string) => (
    <div className="empty">
      <Layers size={32} />
      <h3>{text || t("هنوز اطلاعاتی ثبت نشده", "Nothing here yet")}</h3>
      <p>
        {t(
          "از دکمهٔ افزودن یا ورود اکسل استفاده کنید.",
          "Add your first record or import an Excel workbook.",
        )}
      </p>
    </div>
  );
  function exportClients() {
    const csv =
      "\uFEFF" +
      [
        "Name,Username,Hostname,IP,VoIP,Email,Extension",
        ...filtered("clients").map((r) =>
          [r.name, r.username, r.hostname, r.ip, r.voip, r.email, r.extension]
            .map(
              (v) =>
                '"' +
                String(v || "")
                  .replace(/^[\s]*[=+@-]|^[\t\r\n]/, "'")
                  .replaceAll('"', '""') +
                '"',
            )
            .join(","),
        ),
      ].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([csv], { type: "text/csv;charset=utf-8" }),
    );
    a.download = "clients.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  }
  function table(kind: string, columns: string[]) {
    return (
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((k) => (
                <th key={k}>{labels[k]?.[fa ? 0 : 1] || k}</th>
              ))}
              <th>{t("عملیات", "Actions")}</th>
            </tr>
          </thead>
          <tbody>
            {filtered(kind).map((r, i) => (
              <tr key={r.id}>
                {columns.map((k, j) => (
                  <td
                    key={k}
                    className={
                      [
                        "ip",
                        "subnet",
                        "gateway",
                        "voip",
                        "vid",
                        "hostname",
                      ].includes(k)
                        ? "mono"
                        : ""
                    }
                  >
                    {j === 0 ? (
                      <span className="table-name">
                        <span className={"row-icon c" + (i % 4)}>
                          {kind === "vlans" ? (
                            <Network size={16} />
                          ) : kind === "clients" ? (
                            <Monitor size={16} />
                          ) : kind === "vault" ? (
                            <LockKeyhole size={16} />
                          ) : (
                            <Server size={16} />
                          )}
                        </span>
                        {cell(r, k)}
                      </span>
                    ) : k === "vid" ? (
                      <span className="tag">{r[k]}</span>
                    ) : (
                      cell(r, k)
                    )}
                  </td>
                ))}
                <td>
                  <div className="row-actions">
                    {['clients','servers','devices'].includes(kind)&&can('write')&&can('vault')&&<button className="btn compact" title={t('اصلاح نوع دارایی','Correct asset type')} onClick={()=>open({type:'reclassify',row:r})}>{t('تغییر نوع','Change type')}</button>}
                    {kind === "clients" && r.emailVaultId && can("vault") && (
                      <button
                        className="icon-btn"
                        title={t("مشاهده رمز ایمیل", "Reveal email password")}
                        onClick={() =>
                          open({
                            type: "reveal",
                            row: rows.find((v) => v.id === r.emailVaultId) || {
                              id: r.emailVaultId,
                              name: r.email,
                            },
                          })
                        }
                      >
                        <LockKeyhole size={16} />
                      </button>
                    )}
                    {kind === "clients" && r.ip && (
                      <button
                        className="icon-btn"
                        title={t(
                          "کپی IP برای Dameware",
                          "Copy IP for Dameware",
                        )}
                        onClick={() => copy(r.ip)}
                      >
                        <Copy size={15} />
                      </button>
                    )}
                    {kind === "vault" && (
                      <button
                        className="icon-btn"
                        title={t("مشاهدهٔ امن", "Secure reveal")}
                        onClick={() => open({ type: "reveal", row: r })}
                      >
                        <Eye size={16} />
                      </button>
                    )}
                    {can("write") && (kind !== "vault" || can("vault")) && (
                      <>
                        <button
                          className="icon-btn"
                          title={t("ویرایش", "Edit")}
                          onClick={() =>
                            open({ type: "edit", kind, values: r })
                          }
                        >
                          <Pencil size={15} />
                        </button>
                      </>
                    )}
                    {can("delete") && (kind!=="vault" || can("vault")) && (
                      <>
                        <button
                          className="icon-btn danger"
                          title={t("حذف", "Delete")}
                          onClick={() => open({ type: "delete", row: r })}
                        >
                          <Trash2 size={15} />
                        </button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!filtered(kind).length &&
          empty(query ? t("نتیجه‌ای پیدا نشد", "No results found") : undefined)}
      </div>
    );
  }
  const logo = (
    <div className="logo">
      <span className="logo-symbol">
        <Layers size={25} />
      </span>
      <div>
        Fly<span>IT CENTER</span>
      </div>
    </div>
  );
  if (!loaded)
    return (
      <div className="loading">
        {logo}
        <p>Loading workspace…</p>
      </div>
    );
  if (!user)
    return (
      <AuthScreen
        {...{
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
        }}
      />
    );

  return (
    <div className={"app " + (mobile ? "mobile-open" : "")}>
      <aside className="sidebar">
        {logo}
        <button
          className="workspace-chip"
          title={t("انتخاب شرکت", "Choose company")}
          onClick={() => {
            setPage("companies");
            setMobile(false);
          }}
        >
          <span className="workspace-avatar">
            {(active?.name || "F").trim().slice(0, 1).toUpperCase()}
          </span>
          <div>
            <b>{active?.name || t("هنوز شرکتی انتخاب نشده", "No company yet")}</b>
            <small>
              {active?.industry ||
                t(
                  `${fmtNum(companies.length, fa)} شرکت در دسترس`,
                  `${companies.length} companies available`,
                )}
            </small>
          </div>
          <ChevronDown size={16} />
        </button>
        <p className="nav-caption">{t("فضای کاری", "WORKSPACE")}</p>
        <nav>
          {navs
            .filter((n) => n[0] !== "vault" || can("vault"))
            .filter((n) => n[0] !== "access" || can("users"))
            .filter((n) => n[0] !== "backup" || user.admin)
            .map(([id, Icon, faLabel, enLabel], i) => (
              <React.Fragment key={id}>
                {id === "vault" && (
                  <p className="nav-caption security-caption">
                    {t("امنیت و مدیریت", "SECURITY & MANAGEMENT")}
                  </p>
                )}
                <button
                  className={page === id ? "active" : ""}
                  onClick={() => {
                    setPage(id);
                    setMobile(false);
                  }}
                >
                  <Icon size={19} />
                  <span>{t(faLabel, enLabel)}</span>
                  {id === "companies" && <small>{companies.length}</small>}
                  {id === "vault" && <span className="tiny-dot" />}
                </button>
              </React.Fragment>
            ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="secure-card">
            <span>
              <ShieldCheck size={19} />
              {t("اطلاعات شما، محافظت‌شده", "Your data, protected")}
            </span>
            <p>
              {t(
                "خزانه رمزنگاری‌شده و دسترسی متناسب با نقش هر کاربر",
                "Encrypted vault. The right access for every team member.",
              )}
            </p>
            <div>
              <i />
              {t("رمزنگاری فعال", "Encryption enabled")}
            </div>
          </div>
          <button className="profile" onClick={() => open({ type: "account" })}>
            <span className="avatar">{user.name.slice(0, 1)}</span>
            <div>
              <b>{user.name}</b>
              <small>
                {user.admin
                  ? t("مدیر فضای کاری", "Workspace administrator")
                  : user.role_id}
              </small>
            </div>
            <Settings2 size={17} />
          </button>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-btn mobile-toggle"
              onClick={() => setMobile(!mobile)}
            >
              <PanelLeftClose size={20} />
            </button>
            <span>{t("فضای کاری", "Workspace")}</span>
            <span className="slash">/</span>
            <b>{title?.[fa ? 2 : 3]}</b>
          </div>
          <div className="top-actions">
            <button
              className="icon-btn"
              aria-label="Toggle dark mode"
              title={t("حالت تاریک / روشن", "Dark / light mode")}
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            >
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <span className="private-pill">
              <span />
              {t("فضای خصوصی", "Private workspace")}
            </span>
            <button
              className="btn language"
              onClick={() => setLang(fa ? "en" : "fa")}
            >
              <Globe2 size={16} />
              {fa ? "EN" : "فارسی"}
            </button>
            <span className="top-avatar">{user.name.slice(0, 1)}</span>
          </div>
        </header>
        <main>
          <div className="page-header">
            <div>
              <div className="eyebrow page-eyebrow">
                {page === "dashboard"
                  ? t("نمای کلی فضای کاری", "Workspace overview")
                  : active && !["companies", "access", "backup", "audit"].includes(page)
                    ? active.name
                    : t("فضای کاری شما", "Your workspace")}
              </div>
              <h1>
                {page === "dashboard"
                  ? t("همه‌چیز، زیر نظر شما.", "Everything, under control.")
                  : title?.[fa ? 2 : 3]}
              </h1>
              <p>
                {page === "dashboard"
                  ? t(
                      "یک نمای روشن از زیرساخت، شبکه و اطلاعات شرکت‌های شما.",
                      "A clear picture of your companies, infrastructure and IT knowledge.",
                    )
                  : t(...(pageIntro[page] || [
                      "اطلاعات منظم، دسترسی سریع و مدیریت آسان.",
                      "Organized information. Quick access. Effortless management.",
                    ]))}
              </p>
            </div>
            <div className="header-buttons">
              {can("write") && can("vault") && company && IMPORT_PAGES.includes(page) && (
                <button
                  className="btn"
                  onClick={() => open({ type: "import" })}
                >
                  <Upload size={17} />
                  {t("ورود از اکسل", "Import Excel")}
                </button>
              )}
              {page === "companies" || page === "dashboard"
                ? user.admin && (
                    <button
                      className="btn primary"
                      onClick={() =>
                        open({ type: "edit", kind: "companies", values: {} })
                      }
                    >
                      <Plus size={17} />
                      {t("افزودن شرکت", "Add company")}
                    </button>
                  )
                : fields[page] && company && addButton(page)}
            </div>
          </div>
          {page !== "backup" && <div className="scope-bar">
            <div className="scope-select">
              <Building2 size={18} />
              <select
                aria-label="Company"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
              >
                {!companies.length && (
                  <option>
                    {t("ابتدا یک شرکت بسازید", "Create a company first")}
                  </option>
                )}
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <ChevronDown size={14} />
            </div>
            <div className="scope-select">
              <select
                aria-label="Location scope"
                value={scope}
                onChange={(e) => {
                  setScope(e.target.value);
                  setSelectedDevice("");
                  setSelectedPort(null);
                }}
              >
                <option value="">
                  {t("همه شعب و سالن‌ها", "All branches & halls")}
                </option>
                <option value="unassigned">
                  {t("بدون تخصیص شعبه", "Unassigned location")}
                </option>
                {rows
                  .filter((r) => r.kind === "sites")
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {sitePath(rows, r.id)}
                    </option>
                  ))}
              </select>
            </div>
            <div className="scope-info">
              <span className="tiny-dot" />
              {t("اطلاعات ثبت‌شده", "Documented inventory")}
              <span className="divider" />
              {t("همگام با فضای کاری", "Saved in your workspace")}
            </div>
          </div>
          }
          {error && !modal && (
            <div className="error" role="alert">
              {error}
              <button onClick={() => setError("")}>×</button>
            </div>
          )}
          {page === "dashboard" && (
            <RenewalBanner
              alerts={alerts}
              t={t}
              onOpen={(a) => {
                setCompany(a.companyId);
                setScope("");
                setPage("renewals");
              }}
            />
          )}
          {page === "sites" && (
            <SitesView
              {...{ rows, t, fa, open }}
              items={group("sites")}
              write={can("write")} canDelete={can("delete")}
            />
          )}
          {page === "hosts" && (
            <HostsView company={company} refresh={refresh} canSync={can("write")&&can("vault")}
              {...{ rows, t, fa, open }}
              items={group("hosts")}
              write={can("write")} canDelete={can("delete")}
            />
          )}
          {page === "circuits" && (
            <CircuitsView
              {...{ rows, t, fa, open }}
              items={group("circuits")}
              write={can("write")} canDelete={can("delete")}
            />
          )}
          {page === "topology" && (
            <Topology
              key={company}
              {...{ rows, scope, company, t, fa, open }}
              canWrite={can("write")} canDelete={can("delete")}
              inspect={(id) => {
                setPage("devices");
                setScope("");
                setSelectedDevice(id);
              }}
            />
          )}
          {page === "dashboard" && (
            <Dashboard
              {...{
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
              }}
            />
          )}
          {page === "companies" && (
            <>
              <div className="section-tools">
                <div className="search-box">
                  <Search size={17} />
                  <input
                    aria-label="Search companies"
                    placeholder={t("جست‌وجوی شرکت…", "Search companies…")}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </div>
                <span className="muted">
                  {companies.length} {t("شرکت", "companies")}
                </span>
              </div>
              <div className="company-grid">
                {companies
                  .filter((c) =>
                    c.name.toLowerCase().includes(query.toLowerCase()),
                  )
                  .map((c, i) => (
                    <section className="panel company-card" key={c.id}>
                      <div className={"company-mark mark" + (i % 4)}>
                        {c.name[0]}
                      </div>
                      <h2>{c.name}</h2>
                      <p>
                        {c.industry || t("خدمات فناوری اطلاعات", "IT services")}
                      </p>
                      <div className="company-card-stats">
                        <span>
                          <b>{c.counts.vlans || 0}</b> VLAN
                        </span>
                        <span>
                          <b>{c.counts.servers || 0}</b>
                          {t("سرور", "servers")}
                        </span>
                        <span>
                          <b>{c.counts.clients || 0}</b>
                          {t("کلاینت", "clients")}
                        </span>
                      </div>
                      <button
                        className="btn full"
                        onClick={() => {
                          setCompany(c.id);
                          setPage("dashboard");
                        }}
                      >
                        {t("ورود به شرکت", "Open company")}
                        <ArrowUpRight size={17} />
                      </button>
                      {user.admin && can("delete") && <button className="btn full danger" onClick={()=>open({type:"remove-company",row:c})}>{t("حذف شرکت خالی","Delete empty company")}</button>}
                    </section>
                  ))}
              </div>
            </>
          )}
          {["vlans", "servers", "clients", "vault", "renewals"].includes(
            page,
          ) && (
            <section className="panel inventory-panel">
              {page === "vault" && (
                <div className="vault-banner">
                  <ShieldCheck size={26} />
                  <div>
                    <b>
                      {t(
                        "خزانه امن اطلاعات دسترسی",
                        "Your secure credential vault",
                      )}
                    </b>
                    <p>
                      {t(
                        "مشاهده رمز با تأیید هویت مجدد • ثبت تمام مشاهده‌ها • مخفی‌شدن خودکار پس از ۲۰ ثانیه",
                        "Re-authentication to reveal · Every reveal is logged · Auto-hide after 20 seconds",
                      )}
                    </p>
                  </div>
                  <span className="tag">AES-256-GCM</span>
                </div>
              )}
              {page === "clients" && (
                <div className="info-banner">
                  <Monitor size={19} />
                  {t(
                    "IP کلاینت را کپی کرده و در Dameware وارد کنید. اتصال مستقیم نیاز به نصب و تنظیم عامل محلی دارد.",
                    "Copy the client IP into Dameware. Direct launch requires a configured local integration.",
                  )}
                </div>
              )}
              <div className="section-tools">
                <div className="search-box">
                  <Search size={18} />
                  <input
                    aria-label="Search records"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={
                      page === "clients"
                        ? t(
                            "نام و نام خانوادگی، کامپیوتر یا IP…",
                            "Name, hostname or IP address…",
                          )
                        : t("جست‌وجو در اطلاعات…", "Search records…")
                    }
                  />
                </div>
                <div className="inline">
                  <span className="muted">
                    {fmtNum(filtered(page).length, fa)} {t("مورد", "records")}
                  </span>
                  {page === "clients" && (
                    <button className="btn" onClick={exportClients}>
                      <Download size={15} />
                      CSV
                    </button>
                  )}
                </div>
              </div>
              {table(
                page,
                page === "vlans"
                  ? ["name", "siteId", "vid", "subnet", "gateway", "interface"]
                  : page === "clients"
                    ? [
                        "name",
                        "siteId",
                        "username",
                        "hostname",
                        "ip",
                        "email",
                        "extension",
                        "voip",
                      ]
                    : page === "servers"
                      ? [
                          "name",
                          "siteId",
                          "hostId",
                          "vlanId",
                          "ip",
                          "network",
                          "type",
                        ]
                      : page === "renewals"
                        ? [
                            "name",
                            "siteId",
                            "category",
                            "provider",
                            "expiresOn",
                            "warningDays",
                          ]
                        : ["name", "siteId", "username", "category"],
              )}
            </section>
          )}
          {page === "devices" && (
            <Devices refresh={refresh}
              company={company}
              {...{
                t,
                devices,
                device,
                setSelectedDevice,
                setSelectedPort,
                selectedPort,
                can,
                open,
                linkFor,
                group,
                empty,
                addButton,
              }}
            />
          )}
          {page === "access" && (
            <>
              <div className="section-tools">
                <h2>{t("اعضای تیم و سطح دسترسی", "Team members & access")}</h2>
                <div className="inline">
                  {user.admin && (
                    <button
                      className="btn"
                      onClick={() => open({ type: "role" })}
                    >
                      <ShieldCheck size={17} />
                      {t("تعریف نقش", "Create role")}
                    </button>
                  )}
                  <button
                    className="btn primary"
                    onClick={() => open({ type: "user" })}
                  >
                    <Plus size={17} />
                    {t("افزودن کاربر", "Add user")}
                  </button>
                </div>
              </div>
              <section className="panel table-wrap">
                <table>
                  <thead>
                    <tr>
                      {[
                        t("کاربر", "User"),
                        t("نقش", "Role"),
                        t("شرکت‌های مجاز", "Company scope"),
                        t("عملیات", "Actions"),
                      ].map((v) => (
                        <th key={v}>{v}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {access.users.map((u: any) => (
                      <tr key={u.id}>
                        <td>
                          <b>{u.name}</b>
                          <small className="block muted">{u.username}</small>
                        </td>
                        <td>
                          <span className="tag">
                            {
                              access.roles.find((r: any) => r.id === u.role_id)
                                ?.name
                            }
                          </span>
                        </td>
                        <td>
                          {u.admin
                            ? t("همه شرکت‌ها", "All companies")
                            : u.companies
                                .map(
                                  (id: string) =>
                                    companies.find((c) => c.id === id)?.name,
                                )
                                .join("، ")}
                        </td>
                        <td>
                          {!u.admin && u.id !== user.id && (user.admin || (u.role_id!=="admin" && access.roles.find((r:any)=>r.id===u.role_id)?.permissions.every((p:string)=>can(p)))) && (
                            <button
                              className="icon-btn"
                              title={t("تعیین رمز جدید", "Set a new password")}
                              aria-label={t("تعیین رمز جدید", "Set a new password")}
                              onClick={() =>
                                open({ type: "reset-password", row: u })
                              }
                            >
                              <LockKeyhole size={16} />
                            </button>
                          )}
                          {!u.admin && u.id !== user.id && can("delete") && (user.admin || (u.role_id!=="admin" && access.roles.find((r:any)=>r.id===u.role_id)?.permissions.every((p:string)=>can(p)))) && (
                            <button
                              className="icon-btn danger"
                              onClick={() =>
                                open({ type: "remove-user", row: u })
                              }
                            >
                              <Trash2 size={16} />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
              <div className="roles-grid">
                {access.roles.map((r: any) => (
                  <div className="panel role-card" key={r.id}>
                    <ShieldCheck size={23} />
                    <h3>{r.name}</h3>
                    {user.admin && !["admin","viewer"].includes(r.id) && <div className="inline">
                      <button className="btn compact" onClick={()=>open({type:"role",row:r})}>{t("ویرایش نقش","Edit role")}</button>
                      {r.id!=="engineer" && can("delete") && <button className="icon-btn danger" title={t("حذف نقش","Delete role")} onClick={()=>open({type:"remove-role",row:r})}><Trash2 size={16}/></button>}
                    </div>}
                    {r.permissions.map((p: string) => (
                      <span className="tag" key={p}>
                        {
                          (
                            {
                              read: t("مشاهده", "Read"),
                              write: t("ویرایش", "Write"), delete:t("حذف","Delete"),
                              vault: t("خزانه", "Vault"),
                              users: t("مدیریت کاربران", "Manage users"),
                            } as any
                          )[p]
                        }
                      </span>
                    ))}
                  </div>
                ))}
              </div>
            </>
          )}
          {page === "audit" && (
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>{t("ردپای فعالیت‌ها", "Activity trail")}</h2>
                  <p>
                    {t(
                      "آخرین ۱۰۰ رویداد مجاز برای حساب شما",
                      "The latest 100 events accessible to your account",
                    )}
                  </p>
                </div>
                <History size={22} />
              </div>
              <div className="section-tools">
                <div className="search-box">
                  <Search size={18} />
                  <input
                    aria-label={t("جست‌وجو در رویدادها", "Search events")}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={t("کاربر، عملیات یا مورد…", "User, action or item…")}
                  />
                </div>
              </div>
              <div className="audit-list">
                {audit
                  .filter((a) =>
                    [a.actor, a.target, a.action, ...auditLabel(a.action)]
                      .join(" ")
                      .toLowerCase()
                      .includes(query.trim().toLowerCase()),
                  )
                  .map((a) => {
                    const [faLabel, enLabel, tone] = auditLabel(a.action);
                    return (
                      <div key={a.id} className={"audit-row " + tone}>
                        <span className="row-icon">
                          {a.action.startsWith("vault") || a.action.includes("secret") ? (
                            <Eye size={16} />
                          ) : (
                            <Activity size={16} />
                          )}
                        </span>
                        <div>
                          <b>{t(faLabel, enLabel)}</b>
                          <p>
                            <bdi>{a.target}</bdi> · {a.actor}
                          </p>
                        </div>
                        <time dateTime={a.created} title={a.action}>
                          {fmtTime(a.created, fa)}
                        </time>
                      </div>
                    );
                  })}
                {!audit.length && empty()}
              </div>
            </section>
          )}
          {page === "backup" && !!user.admin && <BackupPanel t={t}/>}
          <footer className="main-footer">
            <span>
              Fly <b>IT CENTER</b>
            </span>
            <span>
              {t(
                "نظم در اطلاعات. اطمینان در مدیریت.",
                "Clarity in your data. Confidence in your work.",
              )}
            </span>
            <span>v2.6.0</span>
          </footer>
        </main>
      </div>
      {notice && (
        <div className="toast" role="status">
          <CheckCircle2 size={19} />
          {notice}
        </div>
      )}
      {modal && (
        <div
          className="modal-backdrop"
          onClick={() => {
            setModal(null);
            setRevealed(null);
          }}
        >
          <section
            className={"modal "+(modal.type === "import" ? "import-modal" : "")}
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              className="modal-close icon-btn"
              aria-label="Close"
              onClick={() => {
                setModal(null);
                setRevealed(null);
              }}
            >
              <X size={21} />
            </button>
            {modal.type === "reclassify" && <ReclassifyDialog company={company} row={modal.row} t={t} done={async()=>{await refresh();setModal(null)}}/>}
            {modal.type === "edit" && (
              <>
                <span className="modal-icon">
                  {modal.values.id ? <Pencil size={22} /> : <Plus size={24} />}
                </span>
                <h2>
                  {modal.values.id
                    ? t("ویرایش اطلاعات", "Edit record")
                    : t("افزودن اطلاعات جدید", "Add a new record")}
                </h2>
                <p className="muted">
                  {modal.kind === "companies"
                    ? t(
                        "یک فضای مستقل برای شرکت جدید",
                        "A separate workspace for your company",
                      )
                    : active?.name}
                </p>
                <RecordEditor
                  key={modal.kind + String(modal.values.id || "new")}
                  kind={modal.kind}
                  initial={modal.values}
                  {...{ rows, company, t, fa, busy, run }}
                  canVault={can("vault")}
                  saved={async () => {
                    await refresh();
                    setModal(null);
                    setNotice(t("اطلاعات ذخیره شد", "Record saved"));
                  }}
                  rotate={(row) => open({ type: "rotate", row })}
                />
                {modal.values.id && can("delete") && <button className="btn full danger" disabled={busy} onClick={()=>open({type:"delete",row:{...modal.values,kind:modal.kind}})}><Trash2 size={16}/>{t("حذف رکورد","Delete record")}</button>}
              </>
            )}
            {modal.type === "import" && (
              <>
                <span className="modal-icon">
                  <FileSpreadsheet size={26} />
                </span>
                <h2>
                  {t("ورود اطلاعات از اکسل", "Import your Excel workbook")}
                </h2>
                <p className="muted">
                  {t(
                    "ستون‌های قابل‌شناسایی وارد می‌شوند؛ سایر اطلاعات در یادداشت امن حفظ و نتیجهٔ هر مورد گزارش می‌شود.",
                    "Recognized records are imported; other content is preserved in secure notes, with a report for every outcome.",
                  )}
                </p>
                <ImportDialog
                  {...{ companies, t, fa }}
                  initialCompany={company}
                  initialSite={scope}
                  done={async () => {
                    await refresh();
                    setModal(null);
                    setNotice(t("ورود اطلاعات انجام شد", "Workbook imported"));
                  }}
                />
              </>
            )}
            {modal.type === "rotate" && (
              <>
                <span className="modal-icon">
                  <LockKeyhole size={24} />
                </span>
                <h2>{t("تغییر رمز ذخیره‌شده", "Rotate stored secret")}</h2>
                <p className="muted">
                  {modal.row.name} ·{" "}
                  {t(
                    "یادداشت قبلی حفظ می‌شود. این تغییر در سیستم مقصد اعمال نمی‌شود.",
                    "Existing notes are preserved. This does not change the password on the remote system.",
                  )}
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const b = Object.fromEntries(new FormData(e.currentTarget));
                    run(async () => {
                      await api(
                        `/companies/${company}/vault/${modal.row.id}/rotate`,
                        "POST",
                        b,
                      );
                      setModal(null);
                      setNotice(t("رمز جدید ذخیره شد", "New secret saved"));
                    });
                  }}
                >
                  <label>
                    {t("رمز حساب خودتان", "Your account password")}
                    <input
                      name="accountPassword"
                      type="password"
                      required
                      autoComplete="current-password"
                    />
                  </label>
                  <label>
                    {t(
                      "رمز جدید برای ذخیره در خزانه",
                      "New secret to store in vault",
                    )}
                    <input
                      name="password"
                      type="password"
                      required
                      autoComplete="new-password"
                    />
                  </label>
                  <button className="btn primary full" disabled={busy}>
                    {t("ذخیره رمز جدید", "Save new secret")}
                  </button>
                </form>
              </>
            )}
            {modal.type === "reveal" && (
              <>
                <span className="modal-icon">
                  <LockKeyhole size={24} />
                </span>
                <h2>{modal.row.name}</h2>
                <p className="muted">
                  {t(
                    "برای مشاهده، رمز حساب خودتان را وارد کنید. این عملیات ثبت می‌شود.",
                    "Confirm your account password to reveal this secret. This action is logged.",
                  )}
                </p>
                {!revealed ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const b = Object.fromEntries(
                        new FormData(e.currentTarget),
                      );
                      run(async () =>
                        setRevealed(
                          await api(
                            `/companies/${company}/vault/${modal.row.id}/reveal`,
                            "POST",
                            b,
                          ),
                        ),
                      );
                    }}
                  >
                    <label>
                      {t("رمز حساب شما", "Your account password")}
                      <input
                        name="password"
                        type="password"
                        required
                        autoComplete="current-password"
                      />
                    </label>
                    <button className="btn primary full" disabled={busy}>
                      <Eye size={17} />
                      {t("مشاهده برای ۲۰ ثانیه", "Reveal for 20 seconds")}
                    </button>
                  </form>
                ) : (
                  <div className="secret-content">
                    <label>
                      {t("رمز عبور", "Password")}
                      <div>
                        <code>{revealed.password || "—"}</code>
                        <button
                          className="icon-btn"
                          onClick={() => copy(revealed.password)}
                        >
                          <Copy size={16} />
                        </button>
                      </div>
                    </label>
                    <label>
                      {t("یادداشت محرمانه", "Secret notes")}
                      <pre>{revealed.notes || "—"}</pre>
                    </label>
                    <button
                      className="btn full"
                      onClick={() => setRevealed(null)}
                    >
                      {t("مخفی کردن", "Hide now")}
                    </button>
                  </div>
                )}
              </>
            )}
            {["delete", "remove-user","remove-role","remove-company"].includes(modal.type) && (
              <>
                <span className="modal-icon">
                  <Trash2 size={23} />
                </span>
                <h2>{t("حذف این مورد؟", "Delete this entry?")}</h2>
                <p>{modal.row.name}</p>
                {modal.row.kind==="devices" && <p className="muted">{t("سابقهٔ دریافت‌ها و کلید تأییدشدهٔ این تجهیز هم حذف می‌شود. اتصال‌های وابسته را ابتدا جابه‌جا یا حذف کنید.","This also removes snapshots and the trusted key. Reassign or remove dependent links first.")}</p>}
                <p className="muted">
                  {t(
                    "این عملیات قابل بازگشت نیست.",
                    "This action cannot be undone.",
                  )}
                </p>
                <button
                  className="btn destructive full"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api(
                        modal.type === "delete"
                          ? `/companies/${company}/records/${modal.row.id}`
                          : modal.type==="remove-role" ? `/roles/${modal.row.id}` : modal.type==="remove-company" ? `/companies/${modal.row.id}` : `/users/${modal.row.id}`,
                        "DELETE",
                      );
                      await refresh();
                      if (page === "access") setAccess(await api("/access"));
                      setModal(null);
                      setNotice(t("حذف شد", "Deleted"));
                    })
                  }
                >
                  {t("تأیید حذف", "Confirm deletion")}
                </button>
              </>
            )}
            {modal.type === "user" && (
              <>
                <span className="modal-icon">
                  <Users size={24} />
                </span>
                <h2>{t("کاربر جدید", "New team member")}</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    run(async () => {
                      await api("/users", "POST", {
                        ...Object.fromEntries(f),
                        companies: f.getAll("companies"),
                      });
                      setAccess(await api("/access"));
                      setModal(null);
                    });
                  }}
                >
                  <div className="form-grid">
                    {["name", "username", "password"].map((k) => (
                      <label key={k}>
                        {labels[k][fa ? 0 : 1]}
                        <input
                          name={k}
                          required
                          type={k === "password" ? "password" : "text"}
                          minLength={k === "password" ? 12 : 1}
                        />
                      </label>
                    ))}
                    <label>
                      {t("نقش", "Role")}
                      <select name="role_id">
                        {access.roles
                          .filter(
                            (r: any) =>
                              user.admin ||
                              r.permissions.every((p: string) => can(p)),
                          )
                          .map((r: any) => (
                            <option value={r.id} key={r.id}>
                              {r.name}
                            </option>
                          ))}
                      </select>
                    </label>
                  </div>
                  <h4>{t("شرکت‌های مجاز", "Allowed companies")}</h4>
                  <div className="checkboxes">
                    {companies.map((c) => (
                      <label key={c.id}>
                        <input type="checkbox" name="companies" value={c.id} />
                        {c.name}
                      </label>
                    ))}
                  </div>
                  <button className="btn primary full" disabled={busy}>
                    {t("ایجاد کاربر", "Create user")}
                  </button>
                </form>
              </>
            )}
            {modal.type === "role" && (
              <>
                <span className="modal-icon">
                  <ShieldCheck size={24} />
                </span>
                <h2>{modal.row?t("ویرایش نقش","Edit role"):t("تعریف نقش جدید", "Create a custom role")}</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    run(async () => {
                      await api("/roles", "POST", {id:modal.row?.id,
                        name: f.get("name"),
                        permissions: ["read", ...f.getAll("permissions")],
                      });
                      setAccess(await api("/access"));
                      setModal(null);
                    });
                  }}
                >
                  <label>
                    {t("نام نقش", "Role name")}
                    <input name="name" required defaultValue={modal.row?.name} />
                  </label>
                  <div className="checkboxes">
                    {[
                      [
                        "write",
                        t("ثبت و ویرایش اطلاعات", "Create and edit records"),
                      ],
                      ["delete",t("حذف رکوردها","Delete records")],
                      [
                        "vault",
                        t("دسترسی خزانه رمزها", "Access password vault"),
                      ],
                      [
                        "users",
                        t(
                          "تعریف کاربران در شرکت‌های مجاز",
                          "Manage users within company scope",
                        ),
                      ],
                    ].map(([p, l]) => (
                      <label key={p}>
                        <input name="permissions" type="checkbox" value={p} defaultChecked={modal.row?.permissions.includes(p)} />
                        {l}
                      </label>
                    ))}
                  </div>
                  <p className="muted">
                    {t(
                      "برای فقط‌نمایش، گزینه‌ها را خالی بگذارید. ویرایش نقش، کاربران آن را از سیستم خارج می‌کند.",
                      "Leave unchecked for view only. Editing a role signs its users out.",
                    )}
                  </p>
                  <button className="btn primary full" disabled={busy}>
                    {t("ذخیره نقش", "Save role")}
                  </button>
                </form>
              </>
            )}
            {modal.type === "reset-password" && (
              <>
                <span className="modal-icon">
                  <LockKeyhole size={24} />
                </span>
                <h2>{t("تعیین رمز جدید", "Set a new password")}</h2>
                <p className="muted">
                  {modal.row.name} · {modal.row.username} ·{" "}
                  {t(
                    "کاربر از همهٔ نشست‌هایش خارج می‌شود.",
                    "The user is signed out of all sessions.",
                  )}
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    if (f.get("password") !== f.get("repeat")) {
                      setError(t("تکرار رمز یکسان نیست", "Passwords do not match"));
                      return;
                    }
                    run(async () => {
                      await api(`/users/${modal.row.id}/password`, "POST", {
                        password: f.get("password"),
                      });
                      setModal(null);
                      setNotice(t("رمز کاربر تغییر کرد", "Password updated"));
                    });
                  }}
                >
                  <label>
                    {t("رمز جدید", "New password")}
                    <input name="password" type="password" required minLength={12} maxLength={256} autoComplete="new-password" />
                  </label>
                  <label>
                    {t("تکرار رمز جدید", "Repeat new password")}
                    <input name="repeat" type="password" required minLength={12} maxLength={256} autoComplete="new-password" />
                  </label>
                  <button className="btn primary full" disabled={busy}>
                    {t("ذخیره رمز", "Save password")}
                  </button>
                </form>
              </>
            )}
            {modal.type === "account" && (
              <>
                <span className="avatar large">{user.name[0]}</span>
                <h2>{user.name}</h2>
                <p className="muted">
                  {user.username} · {user.role_id}
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = e.currentTarget;
                    const f = new FormData(form);
                    if (f.get("newPassword") !== f.get("repeat")) {
                      setError(t("تکرار رمز یکسان نیست", "Passwords do not match"));
                      return;
                    }
                    run(async () => {
                      await api("/me/password", "POST", {
                        currentPassword: f.get("currentPassword"),
                        newPassword: f.get("newPassword"),
                      });
                      form.reset();
                      setNotice(t("رمز حساب تغییر کرد؛ نشست‌های دیگر بسته شدند", "Password changed; other sessions were signed out"));
                    });
                  }}
                >
                  <h4>{t("تغییر رمز حساب", "Change your password")}</h4>
                  <label>
                    {t("رمز فعلی", "Current password")}
                    <input name="currentPassword" type="password" required autoComplete="current-password" />
                  </label>
                  <label>
                    {t("رمز جدید", "New password")}
                    <input name="newPassword" type="password" required minLength={12} maxLength={256} autoComplete="new-password" />
                  </label>
                  <label>
                    {t("تکرار رمز جدید", "Repeat new password")}
                    <input name="repeat" type="password" required minLength={12} maxLength={256} autoComplete="new-password" />
                  </label>
                  <button className="btn primary full" disabled={busy}>
                    {t("ذخیره رمز جدید", "Save new password")}
                  </button>
                </form>
                <button
                  className="btn full"
                  onClick={() =>
                    run(async () => {
                      await api("/logout", "POST");
                      setCSRF("");
                      setUser(null);
                      setRows([]);
                      setCompany("");
                      setCompanies([]);
                      setModal(null);
                    })
                  }
                >
                  <LogOut size={17} />
                  {t("خروج از حساب", "Sign out")}
                </button>
              </>
            )}
            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
