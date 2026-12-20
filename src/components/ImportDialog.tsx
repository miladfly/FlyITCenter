import { useEffect, useState } from "react";
import { Upload } from "lucide-react";
import { api, Company, Row } from "../api";
import { Translate, sitePath } from "../inventory";
import { ImportReport } from "./ImportReport";
type Props = {
  companies: Company[];
  initialCompany: string;
  initialSite: string;
  t: Translate;
  fa: boolean;
  done: () => Promise<void>;
};
export function ImportDialog({
  companies,
  initialCompany,
  initialSite,
  t,
  fa,
  done,
}: Props) {
  const [sheetTypes,setSheetTypes]=useState<Record<string,string>>({});
  const [sheets,setSheets]=useState<string[]>([]);
  const [history,setHistory]=useState<any[]>([]);
  const [showHistory,setShowHistory]=useState(false);
  const [company, setCompany] = useState(initialCompany),
    [site, setSite] = useState(initialSite === "unassigned" ? "" : initialSite),
    [rows, setRows] = useState<Row[]>([]),
    [file, setFile] = useState<File | null>(null),
    [preview, setPreview] = useState<any>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    setRows([]);
    setHistory([]);
    setPreview(null);
    if(company) api(`/companies/${company}/imports`).then(data=>{if(active)setHistory(data)}).catch(()=>{});
    if (company)
      api(`/companies/${company}/records`)
        .then((r) => {
          if (active) setRows(r);
        })
        .catch((e) => {
          if (active) setError(e.message);
        });
    return () => {
      active = false;
    };
  }, [company]);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        if(preview?.committed){await done();return}
        if (!file) return;
        setBusy(true);
        setError("");
        try {
          const form = new FormData();
          form.set("file", file);
          form.set("sheetTypes",JSON.stringify(sheetTypes));
          form.set("siteId", site);
          form.set("commit", preview ? "true" : "false");
          const result = await api(
            `/companies/${company}/import`,
            "POST",
            form,
          );
          setPreview(result);
          setSheets((result.sheets||[]).map((s:any)=>s.sheet));
          if(result.committed)setHistory(await api(`/companies/${company}/imports`));
        } catch (e: any) {
          setError(e.message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <button type="button" className="btn full" onClick={()=>setShowHistory(!showHistory)}>{t("گزارش ورودهای قبلی", "Previous import reports")}</button>
      {showHistory&&<div className="import-history">{history.length?history.map(h=><button type="button" key={h.id} className="btn full" onClick={async()=>{try{const report=await api(`/companies/${company}/imports/${h.id}`);setSite(report.siteId);setPreview(report);setShowHistory(false)}catch(e:any){setError(e.message)}}}>{h.filename} · {new Date(h.created).toLocaleString(fa?"fa-IR":"en-US")}</button>):<p className="muted">{t("گزارشی موجود نیست","No previous reports")}</p>}</div>}
      <label>
        {t("شرکت مقصد", "Destination company")}
        <select
          name="importCompany"
          disabled={busy || !!preview?.committed}
          value={company}
          required
          onChange={(e) => {
            setCompany(e.target.value);
            setSite("");
            setPreview(null);
          }}
        >
          {companies.map((c) => (
            <option value={c.id} key={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("شعبه / سالن مقصد", "Destination branch / hall")}
        <select
          name="importSite"
          disabled={busy || !!preview?.committed}
          value={site}
          required
          onChange={(e) => {
            setSite(e.target.value);
            setPreview(null);
          }}
        >
          <option value="">
            {t(
              "محل ورود اطلاعات را انتخاب کنید",
              "Select where these records belong",
            )}
          </option>
          {rows
            .filter((r) => r.kind === "sites")
            .map((r) => (
              <option value={r.id} key={r.id}>
                {sitePath(rows, r.id)}
              </option>
            ))}
        </select>
      </label>
      {!rows.some((r) => r.kind === "sites") && (
        <p className="info-banner">
          {t(
            "ابتدا از بخش «شعب و سالن‌ها» یک موقعیت برای این شرکت بسازید.",
            "First create a location for this company under Branches & halls.",
          )}
        </p>
      )}
      <label className="dropzone">
        <Upload size={27} />
        <b>{t("انتخاب فایل اکسل", "Choose Excel workbook")}</b>
        <small>.xlsx · max 8 MB</small>
        <input
          type="file"
          disabled={busy || !!preview?.committed}
          name="file"
          accept=".xlsx"
          required={!preview?.committed}
          onChange={(e) => {
            setFile(e.target.files?.[0] || null);
            setSheetTypes({});setSheets([]);
            setPreview(null);
          }}
        />
      </label>
      {sheets.length>0&&!preview?.committed&&<details className="sheet-classification"><summary>{t('اصلاح تشخیص کلاینت، سرور یا سوئیچ در شیت‌های عمومی','Correct client, server or switch classification for generic sheets')}</summary><p>{t('فقط جدول‌های عمومی نام دستگاه/IP تغییر می‌کنند؛ VLAN و قالب‌های تخصصی دست‌نخورده‌اند. پس از تغییر، دوباره پیش‌نمایش بگیرید.','Applies to generic device name/IP tables; VLAN and specialized tables keep their schema. Review again after a change.')}</p>{sheets.map(s=><label key={s}>{s}<select value={sheetTypes[s]||'auto'} onChange={e=>{setSheetTypes({...sheetTypes,[s]:e.target.value});setPreview(null)}}>{[['auto',t('تشخیص خودکار','Automatic')],['clients',t('کلاینت','Clients')],['servers',t('سرور / سرویس','Servers / services')],['devices',t('تجهیزات شبکه','Network devices')]].map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label>)}</details>}
      {preview && <ImportReport key={String(preview.id||'preview')} report={preview} {...{t,fa}}/>}
      {error && (
        <div role="alert" className="error">
          {error}
        </div>
      )}
      <button disabled={busy || (!preview?.committed && (!site || !file))} className="btn primary full">
        {preview?.committed ? t("بستن گزارش", "Close report") : preview
          ? t(
              "ورود موارد قابل‌قبول و ثبت گزارش",
              "Import accepted records & save report",
            )
          : t("بررسی و پیش‌نمایش", "Review workbook")}
      </button>
    </form>
  );
}
