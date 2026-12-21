import React from "react";
import { HostHealth, aged } from "./HostHealth";
import { EsxiSync } from "./EsxiSync";
import {
  MapPin,
  Plus,
  Pencil,
  Server,
  Monitor,
  CalendarClock,
  ArrowRight,
  Trash2,
} from "lucide-react";
import { Row } from "../api";
import { Translate, sitePath, media, fmtDate, fmtNum } from "../inventory";
type Props = {
  rows: Row[];
  items: Row[];
  t: Translate;
  fa: boolean;
  write: boolean;
  canDelete: boolean;
  open: (m: any) => void;
};
function Actions({
  row,
  open,
  write,
  canDelete,
}: {
  row: Row;
  open: Props["open"];
  write: boolean;
  canDelete: boolean;
}) {
  return write || canDelete ? (
    <div className="inline">
      {write && (
        <button
          className="icon-btn"
          title="Edit"
          onClick={() => open({ type: "edit", kind: row.kind, values: row })}
        >
          <Pencil size={16} />
        </button>
      )}
      {canDelete && (
        <button
          className="icon-btn danger"
          title="Delete"
          onClick={() => open({ type: "delete", row })}
        >
          <Trash2 size={16} />
        </button>
      )}
    </div>
  ) : null;
}
export function SitesView({ rows, items, t, write, canDelete, open }: Props) {
  return (
    <div className="location-grid">
      {items.map((site) => (
        <section className="panel location-card" key={site.id}>
          <MapPin size={25} />
          <div>
            <h2>{site.name}</h2>
            <p>{sitePath(rows, site.id)}</p>
            <span className="tag">{site.siteType || "branch"}</span>
            <p>{site.address || site.description}</p>
            <small>
              {rows.filter((r) => r.siteId === site.id).length}{" "}
              {t("رکورد در این موقعیت", "records at this location")}
            </small>
          </div>
          <Actions row={site} open={open} write={write} canDelete={canDelete} />
          {write && (
            <button
              className="btn"
              onClick={() =>
                open({
                  type: "edit",
                  kind: "sites",
                  values: { parentId: site.id, siteType: "hall" },
                })
              }
            >
              <Plus size={15} />
              {t("افزودن سالن / زیرمجموعه", "Add hall / child location")}
            </button>
          )}
        </section>
      ))}
      {!items.length && (
        <div className="empty">
          <MapPin />
          <h3>
            {t(
              "دفتر مرکزی، کارخانه و سالن‌ها را تعریف کنید",
              "Add your headquarters, factories and halls",
            )}
          </h3>
        </div>
      )}
    </div>
  );
}
export function HostsView({
  rows,
  items,
  t,
  write,
  canDelete,
  open,
  company,
  canSync,
  refresh,
}: Props & {
  company: string;
  canSync: boolean;
  refresh: () => Promise<void>;
}) {
  return (
    <div className="host-grid">
      {items.map((host) => (
        <section className="panel host-card" key={host.id}>
          <div className="panel-head">
            <div>
              <h2>
                <Server size={22} />
                {host.name}
              </h2>
              <p>
                {[sitePath(rows, host.siteId), host.platform, host.ip]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
            <Actions
              row={host}
              write={write}
              canDelete={canDelete}
              open={open}
            />
          </div>
          <div className="host-specs">
            {host.model && <span><bdi>{host.model}</bdi></span>}
            {host.cpu && <span>CPU · <bdi>{host.cpu}</bdi></span>}
            {host.ram && <span>RAM · <bdi>{host.ram} GB</bdi></span>}
            {host.storage && <span>{t("ذخیره‌سازی", "Storage")} · <bdi>{host.storage}</bdi></span>}
            {!host.model && !host.cpu && !host.ram && !host.storage && (
              <span className="muted">
                {t("مشخصات سخت‌افزار ثبت نشده", "No hardware details yet")}
              </span>
            )}
          </div>
          {host._sync && (
            <div className="host-observation">
              <b>
                {host._sync.hostname} · {host._sync.version}
              </b>
              <small>
                {new Date(host._sync.at).toLocaleString()} · {host._sync.uuid}
              </small>
            </div>
          )}
          <HostHealth host={host} t={t} />
          {canSync && /esx/i.test(host.platform) && (
            <EsxiSync
              key={host.id + host.ip}
              company={company}
              host={host}
              refresh={refresh}
              t={t}
            />
          )}
          <div className="vm-list">
            {rows
              .filter((r) => r.kind === "servers" && r.hostId === host.id)
              .map((vm) => (
                <div key={vm.id}>
                  <Monitor size={18} />
                  <div>
                    <b>{vm.name}</b>
                    {vm._sync?.snapshots?.count > 0 && (
                      <small className={aged(vm) ? "fit-old" : ""}>
                        {t("اسنپ‌شات", "Snapshots")} ·{" "}
                        {vm._sync.snapshots.count} · {t("قدیمی‌ترین", "Oldest")}{" "}
                        {new Date(
                          vm._sync.snapshots.oldest,
                        ).toLocaleDateString()}
                      </small>
                    )}
                    {vm._sync && (
                      <small dir="ltr">
                        {vm._sync.power} · {vm._sync.cpu ?? "—"} vCPU ·{" "}
                        {vm._sync.ram ?? "—"} MB ·{" "}
                        {new Date(vm._sync.at).toLocaleString()}
                      </small>
                    )}
                    <small>
                      {[
                        vm.ip,
                        vm.os,
                        rows.find((v) => v.id === vm.vlanId) &&
                          "VLAN " + rows.find((v) => v.id === vm.vlanId)?.vid,
                      ]
                        .filter(Boolean)
                        .map((part, i) => (
                          <React.Fragment key={i}>
                            {i > 0 && " · "}
                            <bdi>{part}</bdi>
                          </React.Fragment>
                        ))}
                    </small>
                  </div>
                  <Actions
                    row={vm}
                    write={write}
                    canDelete={canDelete}
                    open={open}
                  />
                </div>
              ))}
          </div>
          {write && (
            <button
              className="panel-link"
              onClick={() =>
                open({
                  type: "edit",
                  kind: "servers",
                  values: { hostId: host.id, siteId: host.siteId, type: "VM" },
                })
              }
            >
              <Plus size={16} />
              {t("افزودن VM روی این هاست", "Add a VM to this host")}
            </button>
          )}
        </section>
      ))}
      {!items.length && (
        <div className="empty">
          <Server />
          <h3>
            {t(
              "هاست ESXi یا Hyper-V را اضافه کنید",
              "Add your ESXi or Hyper-V hosts",
            )}
          </h3>
        </div>
      )}
    </div>
  );
}
export function CircuitsView({
  rows,
  items,
  t,
  fa,
  write,
  canDelete,
  open,
}: Props) {
  return (
    <div className="circuit-list">
      {items.map((c) => (
        <section key={c.id} className="panel circuit-card">
          <div className="panel-head">
            <h2>{c.name}</h2>
            <span className={"medium-tag " + c.medium}>
              {media[c.medium]?.[fa ? 0 : 1]} {c.protocol}
            </span>
            <Actions row={c} write={write} canDelete={canDelete} open={open} />
          </div>
          <div className="circuit-endpoints">
            <div>
              <MapPin size={20} />
              <b>{sitePath(rows, c.fromSiteId)}</b>
              <small>
                {rows.find((r) => r.id === c.sourceDeviceId)?.name || "—"}
              </small>
              <span className="tag">
                VLAN {rows.find((r) => r.id === c.localVlanId)?.vid || "—"}
              </span>
            </div>
            <div className={"circuit-line " + c.medium}>
              <span>{c.bandwidth}</span>
              <ArrowRight size={20} className="flip-rtl" />
            </div>
            <div>
              <MapPin size={20} />
              <b>{sitePath(rows, c.toSiteId)}</b>
              <small>
                {rows.find((r) => r.id === c.targetDeviceId)?.name || "—"}
              </small>
              <span className="tag">
                VLAN {rows.find((r) => r.id === c.remoteVlanId)?.vid || "—"}
              </span>
            </div>
          </div>
          <p>{c.description}</p>
        </section>
      ))}
      {!items.length && (
        <div className="empty">
          <h3>
            {t(
              "اتصال فیبر، رادیو یا تونل را ثبت کنید",
              "Document your fiber, radio or tunnel links",
            )}
          </h3>
        </div>
      )}
    </div>
  );
}
export function RenewalBanner({
  alerts,
  t,
  onOpen,
}: {
  alerts: any[];
  t: Translate;
  onOpen: (r: any) => void;
}) {
  if (!alerts.length) return null;
  return (
    <section className="renewal-alerts panel">
      <div className="panel-head">
        <h2>
          <CalendarClock size={21} />
          {t("هشدار تمدید سرویس‌ها", "Service renewal alerts")}{" "}
          <span className="count-badge">{alerts.length}</span>
        </h2>
        <small>
          {t("همه شرکت‌های مجاز شما", "Across your authorized companies")}
        </small>
      </div>
      {alerts.map((a) => (
        <button
          key={a.id}
          onClick={() => onOpen(a)}
          className={a.daysRemaining < 0 ? "expired" : ""}
        >
          <CalendarClock size={19} />
          <div>
            <b>{a.name}</b>
            <small>
              {[a.companyName, a.siteName].filter(Boolean).join(" · ")} ·{" "}
              <span title={a.expiresOn}>{fmtDate(a.expiresOn, t("fa", "en") === "fa")}</span>
            </small>
          </div>
          <span>
            {a.daysRemaining < 0
              ? t(
                  `${fmtNum(-a.daysRemaining, true)} روز گذشته`,
                  `${-a.daysRemaining} days overdue`,
                )
              : a.daysRemaining === 0
                ? t("امروز", "Today")
                : t(
                    `${fmtNum(a.daysRemaining, true)} روز مانده`,
                    `${a.daysRemaining} days left`,
                  )}
          </span>
        </button>
      ))}
    </section>
  );
}
