import { SwitchDiscovery } from "./SwitchDiscovery";
import React from "react";
import {
  Network,
  Pencil,
  Link2,
  Plus,
  ArrowRight,
  Server,
  Trash2,
} from "lucide-react";
import type { Row } from "../api";
type Props = {
  company: string;
  refresh: () => Promise<void>;
  t: (fa: string, en: string) => string;
  devices: Row[];
  device: Row | undefined;
  setSelectedDevice: (id: string) => void;
  setSelectedPort: (port: number | null) => void;
  selectedPort: number | null;
  can: (permission: string) => boolean;
  open: (modal: any) => void;
  linkFor: (port: number) => Row[];
  group: (kind: string) => Row[];
  empty: () => React.ReactNode;
  addButton: (kind: string) => React.ReactNode;
};
export function Devices({
  company,
  refresh,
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
}: Props) {
  const observed = (number: number) => device?._sync?.ports?.[number];
  return (
    <>
      <div className="device-tabs">
        {devices.map((d) => (
          <button
            key={d.id}
            className={d.id === device?.id ? "selected" : ""}
            onClick={() => {
              setSelectedDevice(d.id);
              setSelectedPort(null);
            }}
          >
            <Network size={18} />
            <span>
              {d.name}
              <small>{d.model}</small>
            </span>
            <span className="tag">{d.ports} P</span>
          </button>
        ))}
      </div>
      {device && (
        <SwitchDiscovery
          refresh={refresh}
          vault={group("vault")}
          key={company + device.id + device.ip}
          company={company}
          device={device}
          t={t}
          canWrite={can("write") && can("vault")}
        />
      )}
      {device ? (
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>
                {device.name} · {t("مستندات دستی", "Manual documentation")}
              </h2>
              <p>
                {device.model} · {device.location}
              </p>
            </div>
            <div className="inline">
              <span className="status-tag">
                {device.status === "needs_review"
                  ? t("نیاز به تکمیل مشخصات", "Specifications need review")
                  : t("مستندشده", "Documented")}
              </span>
              {can("delete") && (
                <button
                  className="btn danger"
                  onClick={() => open({ type: "delete", row: device })}
                >
                  <Trash2 size={16} />
                  {t("حذف تجهیز", "Delete device")}
                </button>
              )}
              {can("write") && can("vault") && (
                <button
                  className="btn"
                  onClick={() => open({ type: "reclassify", row: device })}
                >
                  {t("تغییر نوع", "Change type")}
                </button>
              )}
              {can("write") && (
                <button
                  className="btn"
                  onClick={() =>
                    open({
                      type: "edit",
                      kind: "devices",
                      values: device,
                    })
                  }
                >
                  <Pencil size={15} />
                  {t("ویرایش", "Edit")}
                </button>
              )}
            </div>
          </div>
          {!Number(device.ports) && (
            <div className="info-banner">
              {t(
                "مدل و تعداد پورت در فایل مشخص نشده؛ مشخصات تجهیز را ویرایش کنید.",
                "The workbook does not specify a model or port count. Edit this device to complete its specifications.",
              )}
            </div>
          )}
          <div className="switch-shell" dir="ltr">
            <div className="switch-brand">
              <b>
                {device.vendor ||
                  (device.model?.toLowerCase().includes("cisco")
                    ? "CISCO"
                    : "SWITCH")}
              </b>
              <small>{device.ports} PORT SWITCH</small>
              <span>
                <i /> SYSTEM
              </span>
            </div>
            <div className="ports-grid">
              {Array.from(
                { length: Number(device.ports) || 0 },
                (_, i) => i + 1,
              ).map((p) => (
                <button
                  key={p}
                  title={`Port ${p} — ${
                    linkFor(p)
                      .map((l) =>
                        l.targetId === device.id ? l.source : l.target,
                      )
                      .join(", ") || "Undocumented"
                  }`}
                  className={
                    "port " +
                    ((
                      observed(p)?.state
                        ? observed(p).state === "connected"
                        : linkFor(p).length
                    )
                      ? "connected "
                      : "") +
                    ((
                      observed(p)?.mode
                        ? observed(p).mode === "trunk"
                        : linkFor(p).some((l) =>
                            ["uplink", "trunk"].includes(l.purpose),
                          )
                    )
                      ? "uplink "
                      : "") +
                    (selectedPort === p ? "chosen" : "")
                  }
                  onClick={() => setSelectedPort(p)}
                >
                  <span className="jack" />
                  <small>{p}</small>
                </button>
              ))}
            </div>
            <div className="switch-vents" />
          </div>
          <div className="port-legend">
            <span>
              <i className="legend-dot uplink-dot" />
              {t("آپلینک / ترانک", "Uplink / trunk")}
            </span>
            <span>
              <i className="legend-dot" />
              {t("اتصال ثبت‌شده", "Documented link")}
            </span>
            <span>
              <i className="legend-dot gray" />
              {t("بدون مستند اتصال", "Undocumented")}
            </span>
            <small>
              {t(
                "برای دیدن مقصد، یک پورت را انتخاب کنید",
                "Select a port to inspect its connection",
              )}
            </small>
          </div>
          {selectedPort && (
            <div className="port-details">
              <div>
                <Link2 size={22} />
                <b>Port {selectedPort}</b>
              </div>
              {observed(selectedPort) && (
                <div className="tag" dir="ltr">
                  {observed(selectedPort).name} · {observed(selectedPort).state}{" "}
                  · {observed(selectedPort).mode} · VLAN{" "}
                  {observed(selectedPort).mode === "trunk"
                    ? observed(selectedPort).allowedVlans
                    : observed(selectedPort).accessVlan}{" "}
                  · {new Date(observed(selectedPort).seen).toLocaleString()}
                </div>
              )}
              {linkFor(selectedPort).length ? (
                linkFor(selectedPort).map((l) => (
                  <div key={l.id} className="connection-path">
                    <code>
                      {l.source} / {l.sourcePort}
                    </code>
                    <ArrowRight size={20} className="flip-rtl" />
                    <code>
                      {l.target} {l.targetPort}
                    </code>
                    <span className="tag">VLAN {l.vlans}</span>
                  </div>
                ))
              ) : (
                <p>
                  {t(
                    "برای این پورت اتصالی ثبت نشده است.",
                    "No connection is documented for this port.",
                  )}
                </p>
              )}
              {can("write") && (
                <button
                  className="btn"
                  onClick={() =>
                    open({
                      type: "edit",
                      kind: "links",
                      values: {
                        source: device.name,
                        sourceId: device.id,
                        siteId: device.siteId,
                        purpose: "uplink",
                        sourcePort: `Gig 1/0/${selectedPort}`,
                      },
                    })
                  }
                >
                  <Plus size={16} />
                  {t("ثبت اتصال", "Add connection")}
                </button>
              )}
            </div>
          )}
        </section>
      ) : (
        empty()
      )}
      <section className="panel links-panel">
        <div className="panel-head">
          <div>
            <h2>{t("نقشه اتصال‌ها", "Connection map")}</h2>
            <p>
              {t(
                "مبدأ، مقصد و VLANهای عبوری؛ مطابق مستندات شما",
                "Source, destination and allowed VLANs, from your documentation",
              )}
            </p>
          </div>
          {addButton("links")}
        </div>
        <div className="connection-list">
          {group("links").map((l) => (
            <div className="connection-row" key={l.id}>
              <div className="endpoint">
                <Network size={20} />
                <div>
                  <b>{l.source}</b>
                  <small className="mono">{l.sourcePort}</small>
                </div>
              </div>
              <div className="connection-wire">
                <span>{l.vlans || "—"}</span>
                <i />
              </div>
              <div className="endpoint">
                <Server size={20} />
                <div>
                  <b>{l.target}</b>
                  <small>
                    {l.targetPort ||
                      t("طبق نام مقصد", "As specified in destination")}
                  </small>
                </div>
              </div>
              {(can("write") || can("delete")) && (
                <div className="inline">
                  {can("write") && (
                    <button
                      className="icon-btn"
                      onClick={() =>
                        open({ type: "edit", kind: "links", values: l })
                      }
                    >
                      <Pencil size={15} />
                    </button>
                  )}
                  {can("delete") && (
                    <button
                      title={t("حذف اتصال", "Delete link")}
                      className="icon-btn danger"
                      onClick={() => open({ type: "delete", row: l })}
                    >
                      <Trash2 size={15} />
                    </button>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
