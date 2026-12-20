import { AlertTriangle, HardDrive } from "lucide-react";
import type { Row } from "../api";
import type { Translate } from "../inventory";

type Store = {
  name: string;
  free: number | null;
  capacity: number | null;
  freePct: number | null;
  accessible: boolean | null;
};
const gib = (size: number | null) =>
  size == null ? "—" : (size / 2 ** 30).toFixed(1) + " GiB";
const pressure = (value?: number | null) => value != null && value >= 90;
const low = (store: Store) => store.freePct != null && store.freePct <= 15;
export function aged(vm: Row) {
  const oldest = vm._sync?.snapshots?.oldest;
  return (
    !!oldest && Date.parse(vm._sync.at) - Date.parse(oldest) >= 7 * 86400000
  );
}
function Gauge({
  label,
  percent,
  warning,
}: {
  label: string;
  percent: number | null;
  warning: boolean;
}) {
  return (
    <div className={"fit-gauge" + (warning ? " warn" : "")}>
      <div>
        <b>{label}</b>
        <span dir="ltr">{percent == null ? "—" : percent + "%"}</span>
      </div>
      {percent != null && (
        <progress max={100} value={percent} aria-label={label} />
      )}
    </div>
  );
}
export function HostHealth({ host, t }: { host: Row; t: Translate }) {
  const data = host._sync;
  if (!data?.datastores) return null;
  return (
    <section className="fit-health">
      <div className="fit-pair">
        {["cpu", "ram"].map((resource) => {
          const pct = data[resource + "Pct"];
          return (
            <Gauge
              key={resource}
              label={resource.toUpperCase()}
              percent={pct}
              warning={pressure(pct)}
            />
          );
        })}
      </div>
      {data.datastores.map((store: Store, index: number) => (
        <div key={index} className="fit-store">
          <HardDrive size={17} />
          <div>
            <Gauge
              label={store.name}
              percent={
                store.freePct == null
                  ? null
                  : Math.round((100 - store.freePct) * 10) / 10
              }
              warning={low(store)}
            />
            <small>
              {store.accessible === false
                ? t("در دسترس نیست", "Inaccessible")
                : t("فضای آزاد", "Free space") +
                  " · " +
                  gib(store.free) +
                  " / " +
                  gib(store.capacity)}
            </small>
          </div>
        </div>
      ))}
      <small>{t("درصد مصرف در زمان آخرین دریافت", "Usage at last sync")}</small>
    </section>
  );
}
export function HealthAlerts({
  hosts,
  vms,
  t,
  open,
}: {
  hosts: Row[];
  vms: Row[];
  t: Translate;
  open: () => void;
}) {
  const alerts: string[] = [];
  for (const host of hosts) {
    const data = host._sync;
    if (!data) continue;
    const date = new Date(data.at).toLocaleString();
    const add = (issue: string) =>
      alerts.push([host.name, issue, date].join(" · "));
    for (const field of ["cpu", "ram"])
      if (pressure(data[field + "Pct"]))
        add(field.toUpperCase() + " " + data[field + "Pct"] + "%");
    for (const store of data.datastores || []) {
      if (store.accessible === false)
        add(store.name + " · " + t("قطع دسترسی", "Inaccessible"));
      else if (low(store))
        add(
          store.name +
            " · " +
            t("فضای آزاد", "Free") +
            " " +
            store.freePct +
            "%",
        );
    }
    for (const vm of vms)
      if (vm.hostId === host.id && vm._sync?.at === data.at && aged(vm))
        add(vm.name + " · " + t("اسنپ‌شات حداقل ۷ روزه", "Snapshot ≥ 7 days"));
  }
  if (!alerts.length) return null;
  return (
    <section className="panel fit-alerts">
      <button className="text-btn" onClick={open}>
        <AlertTriangle size={17} />
        {t("هشدارهای آخرین دریافت ESXi", "Last ESXi sync alerts")} (
        {alerts.length})
      </button>
      {alerts.slice(0, 4).map((text, index) => (
        <p key={index}>{text}</p>
      ))}
      {alerts.length > 4 && (
        <details>
          <summary>{t("مشاهدهٔ همه", "Show all")}</summary>
          {alerts.slice(4).map((text, index) => (
            <p key={index}>{text}</p>
          ))}
        </details>
      )}
    </section>
  );
}
