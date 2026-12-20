import { useMemo, useState } from "react";
import {
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Network,
  MapPin,
  Pencil,
  Plus,
} from "lucide-react";
import type { Row } from "../api";
import { Translate, inScope, sitePath, media } from "../inventory";
type Node = {
  id: string;
  name: string;
  subtitle: string;
  site: string;
  kind: string;
  record?: Row;
  x: number;
  y: number;
};
type Edge = {
  id: string;
  source: string;
  target: string;
  label: string;
  medium: string;
  record?: Row;
};
type Props = {
  rows: Row[];
  scope: string;
  company: string;
  t: Translate;
  fa: boolean;
  canWrite: boolean;
  canDelete:boolean;
  open: (m: any) => void;
  inspect: (id: string) => void;
};
const colors: Record<string, string> = {
  fiber: "#4ba782",
  radio: "#d29b4d",
  tunnel: "#9380de",
  ethernet: "#6d9fc7",
  vm: "#ae88a9",
  hierarchy: "#85968d",
};
function external(raw: string) {
  const m = raw.match(/^(.+?)\(([^()]+)\)$/);
  if (m) return { name: m[2], port: m[1] };
  const n = raw.match(/^(Gig\s*\d+(?:\/\d+)*)[_-](.+)$/i);
  return n ? { name: n[2], port: n[1] } : { name: raw, port: "" };
}
export function Topology({
  rows,
  scope,
  company,
  t,
  fa,
  canWrite,canDelete,
  open,
  inspect,
}: Props) {
  const [mode, setMode] = useState<"equipment" | "locations">("equipment"),
    [zoom, setZoom] = useState(1),
    [selected, setSelected] = useState<{ node?: Node; edge?: Edge } | null>(
      null,
    );
  const [layoutRevision, setLayoutRevision] = useState(0);
  const key = `fly-layout-${company}-${mode}`;
  const [positions, setPositions] = useState<
    Record<string, { x: number; y: number }>
  >({});
  const [drag, setDrag] = useState<{
    id: string;
    x: number;
    y: number;
    px: number;
    py: number;
  } | null>(null);
  const graph = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];
    const add = (
      id: string,
      name: string,
      kind: string,
      subtitle: string,
      site = "",
      record?: Row,
    ) => {
      if (!nodes.some((n) => n.id === id))
        nodes.push({ id, name, kind, subtitle, site, record, x: 0, y: 0 });
      return id;
    };
    if (mode === "locations") {
      const circuits = rows.filter(
        (r) => r.kind === "circuits" && inScope(rows, r, scope),
      );
      const wanted = new Set(
        rows
          .filter((r) => r.kind === "sites" && inScope(rows, r, scope))
          .map((r) => r.id),
      );
      circuits.forEach((r) => {
        wanted.add(r.fromSiteId);
        wanted.add(r.toSiteId);
      });
      rows
        .filter((r) => r.kind === "sites" && wanted.has(r.id))
        .forEach((r) =>
          add(r.id, r.name, "sites", r.siteType || "", r.parentId || "", r),
        );
      nodes.forEach((n) => {
        if (n.record?.parentId && wanted.has(n.record.parentId))
          edges.push({
            id: "parent-" + n.id,
            source: n.record.parentId,
            target: n.id,
            label: t("زیرمجموعه", "Contains"),
            medium: "hierarchy",
          });
      });
      circuits.forEach((r) => {
        const local = rows.find((v) => v.id === r.localVlanId),
          remote = rows.find((v) => v.id === r.remoteVlanId);
        edges.push({
          id: r.id,
          source: r.fromSiteId,
          target: r.toSiteId,
          medium: r.medium,
          label: `${media[r.medium]?.[fa ? 0 : 1] || r.medium} ${r.protocol || ""}${local || remote ? ` · VLAN ${local?.vid ?? "—"} ↔ ${remote?.vid ?? "—"}` : ""}`,
          record: r,
        });
      });
    } else {
      rows
        .filter(
          (r) =>
            ["devices", "hosts", "servers"].includes(r.kind) &&
            inScope(rows, r, scope),
        )
        .forEach((r) =>
          add(
            r.id,
            r.name,
            r.kind,
            [r.model || r.platform || r.os, r.ip].filter(Boolean).join(" · "),
            r.siteId || "",
            r,
          ),
        );
      const endpoint = (r: Row, side: "source" | "target") => {
        const ref = r[side + "Id"];
        const label = r[side] || "";
        const parsed = external(label);
        const device =
          rows.find((d) => d.id === ref) ||
          rows.find(
            (d) =>
              d.kind === "devices" &&
              d.name === parsed.name &&
              (d.siteId || "") === (r.siteId || ""),
          );
        if (device)
          return add(
            device.id,
            device.name,
            device.kind,
            [device.model || device.platform, device.ip]
              .filter(Boolean)
              .join(" · "),
            device.siteId || "",
            device,
          );
        return add(
          `external:${r.siteId || ""}:${parsed.name}`,
          parsed.name || t("نامشخص", "Unknown"),
          "external",
          t(
            "مقصد مستند؛ تجهیز تعریف نشده",
            "Documented endpoint · not in inventory",
          ),
          r.siteId || "",
        );
      };
      const seen = new Set<string>();
      rows
        .filter((r) => r.kind === "links" && inScope(rows, r, scope))
        .forEach((r) => {
          const source = endpoint(r, "source"),
            target = endpoint(r, "target");
          const targetPort = r.targetPort || external(r.target).port;
          const identity = [
            source + ":" + r.sourcePort,
            target + ":" + targetPort,
          ]
            .sort()
            .join("|");
          if (seen.has(identity)) return;
          seen.add(identity);
          edges.push({
            id: r.id,
            source,
            target,
            medium: r.medium || "ethernet",
            label: `${r.sourcePort || "?"} ↔ ${targetPort || "?"}${r.purpose ? " · " + r.purpose : ""}${r.vlans ? " · VLAN " + r.vlans : ""}`,
            record: r,
          });
        });
      rows
        .filter(
          (r) => r.kind === "servers" && r.hostId && inScope(rows, r, scope),
        )
        .forEach((r) => {
          const host = rows.find((h) => h.id === r.hostId);
          if (host) {
            add(
              host.id,
              host.name,
              "hosts",
              host.platform,
              host.siteId || "",
              host,
            );
            edges.push({
              id: "vm-" + r.id,
              source: host.id,
              target: r.id,
              medium: "vm",
              label: "VM",
              record: r,
            });
          }
        });
    }
    nodes.sort(
      (a, b) =>
        sitePath(rows, a.site).localeCompare(sitePath(rows, b.site)) ||
        Number(/core/i.test(b.name)) - Number(/core/i.test(a.name)) ||
        a.name.localeCompare(b.name),
    );
    nodes.forEach((n, i) => {
      n.x = 55 + (i % 3) * 400;
      n.y = 70 + Math.floor(i / 3) * 220;
    });
    return { nodes, edges };
  }, [rows, scope, mode, fa]);
  const stored = useMemo(() => {
    try {
      return JSON.parse(localStorage.getItem(key) || "{}");
    } catch {
      return {};
    }
  }, [key, layoutRevision]);
  const nodes = graph.nodes.map((n) => ({
    ...n,
    ...(positions[key + ":" + n.id] || stored[n.id] || {}),
  }));
  const height = Math.max(500, ...nodes.map((n) => n.y + 160));
  const width = Math.max(1220, ...nodes.map((n) => n.x + 330));
  function savePosition(id: string, x: number, y: number) {
    const next = { ...stored };
    nodes.forEach((n) => {
      next[n.id] = { x: n.x, y: n.y };
    });
    next[id] = { x, y };
    localStorage.setItem(key, JSON.stringify(next));
    setPositions((p) => ({ ...p, [key + ":" + id]: { x, y } }));
  }
  return (
    <section className="panel topology-panel">
      <div className="panel-head">
        <div>
          <h2>
            <Network size={20} />
            {t("نقشه گرافیکی شبکه", "Network topology")}
          </h2>
          <p>
            {t(
              "اتصال‌ها از مستندات شما ساخته می‌شوند. روی خط یا تجهیز کلیک کنید؛ گره‌ها را می‌توانید جابه‌جا کنید.",
              "Built from your records. Select an edge or device; drag nodes to arrange your map.",
            )}
          </p>
        </div>
        <div className="inline">
          {canWrite && (
            <button
              className="btn"
              onClick={() =>
                open({
                  type: "edit",
                  kind: mode === "locations" ? "circuits" : "links",
                  values: {},
                })
              }
            >
              <Plus size={16} />
              {t("اتصال جدید", "Add connection")}
            </button>
          )}
        </div>
      </div>
      <div className="map-toolbar">
        <div className="segmented">
          <button
            className={mode === "equipment" ? "active" : ""}
            onClick={() => {
              setMode("equipment");
              setSelected(null);
            }}
          >
            <Network size={16} />
            {t("تجهیزات و آپلینک‌ها", "Devices & uplinks")}
          </button>
          <button
            className={mode === "locations" ? "active" : ""}
            onClick={() => {
              setMode("locations");
              setSelected(null);
            }}
          >
            <MapPin size={16} />
            {t("شعب، سالن‌ها و تونل‌ها", "Sites, halls & tunnels")}
          </button>
        </div>
        <div className="inline">
          <button
            className="icon-btn"
            aria-label="Zoom out"
            onClick={() => setZoom(Math.max(0.4, zoom - 0.2))}
          >
            <ZoomOut size={18} />
          </button>
          <span>{Math.round(zoom * 100)}%</span>
          <button
            className="icon-btn"
            aria-label="Zoom in"
            onClick={() => setZoom(Math.min(2, zoom + 0.2))}
          >
            <ZoomIn size={18} />
          </button>
          <button
            className="icon-btn"
            aria-label="Reset layout"
            onClick={() => {
              localStorage.removeItem(key);
              setLayoutRevision((v) => v + 1);
              setPositions({});
              setZoom(1);
              setSelected(null);
            }}
          >
            <RotateCcw size={17} />
          </button>
        </div>
      </div>
      <div className="map-legend">
        {Object.entries(colors).map(([m, c]) => (
          <span key={m}>
            <i style={{ background: c }} />
            {media[m]?.[fa ? 0 : 1] ||
              (
                {
                  vm: "VM",
                  hierarchy: t("ساختار مکانی", "Location hierarchy"),
                } as any
              )[m]}
          </span>
        ))}
      </div>
      {!nodes.length ? (
        <div className="empty">
          <Network size={35} />
          <h3>{t("نقشه هنوز خالی است", "Your map is empty")}</h3>
          <p>
            {t(
              "ابتدا شعبه و تجهیزات را بسازید، سپس اتصال پورت‌ها یا ارتباط بین شعب را ثبت کنید.",
              "Create locations and devices, then add port links or site connections.",
            )}
          </p>
        </div>
      ) : (
        <div className="network-canvas" dir="ltr">
          <svg
            role="img"
            aria-label="Network topology graph"
            width={width * zoom}
            height={height * zoom}
            viewBox={`0 0 ${width} ${height}`}
            onPointerMove={(e) => {
              if (drag) {
                const x = Math.max(10, drag.x + (e.clientX - drag.px) / zoom),
                  y = Math.max(30, drag.y + (e.clientY - drag.py) / zoom);
                setPositions((p) => ({
                  ...p,
                  [key + ":" + drag.id]: { x, y },
                }));
              }
            }}
            onPointerUp={() => {
              if (drag) {
                const n = nodes.find((n) => n.id === drag.id)!;
                savePosition(n.id, n.x, n.y);
                setDrag(null);
              }
            }}
            onPointerCancel={() => setDrag(null)}
          >
            <defs>
              <pattern
                id="map-grid"
                width="20"
                height="20"
                patternUnits="userSpaceOnUse"
              >
                <circle cx="1" cy="1" r=".8" fill="currentColor" />
              </pattern>
            </defs>
            <rect
              width="100%"
              height="100%"
              fill="url(#map-grid)"
              className="map-dots"
            />
            {graph.edges.map((edge, index) => {
              const a = nodes.find((n) => n.id === edge.source),
                b = nodes.find((n) => n.id === edge.target);
              if (!a || !b) return null;
              const x1 = a.x + 135,
                y1 = a.y + 96,
                x2 = b.x + 135,
                y2 = b.y;
              const middle = (y1 + y2) / 2 + (index % 3) * 14;
              const d = `M${x1},${y1} C${x1},${middle + 60} ${x2},${middle - 60} ${x2},${y2}`;
              return (
                <g
                  className="map-edge"
                  key={edge.id}
                  tabIndex={0}
                  role="button"
                  aria-label={edge.label}
                  onClick={() => setSelected({ edge })}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") setSelected({ edge });
                  }}
                >
                  <path
                    d={d}
                    fill="none"
                    stroke="transparent"
                    strokeWidth="18"
                  />
                  <path
                    d={d}
                    fill="none"
                    stroke={colors[edge.medium] || colors.ethernet}
                    strokeWidth={selected?.edge?.id === edge.id ? 4 : 2}
                    strokeDasharray={
                      ["tunnel", "radio", "hierarchy"].includes(edge.medium)
                        ? "7 5"
                        : undefined
                    }
                  />
                  <circle
                    cx={x1}
                    cy={y1}
                    r="4"
                    fill={colors[edge.medium] || colors.ethernet}
                  />
                  <circle
                    cx={x2}
                    cy={y2}
                    r="4"
                    fill={colors[edge.medium] || colors.ethernet}
                  />
                  <rect
                    x={(x1 + x2) / 2 - 145}
                    y={middle - 10}
                    width="290"
                    height="22"
                    rx="6"
                    className="edge-caption"
                  />
                  <text
                    x={(x1 + x2) / 2}
                    y={middle + 5}
                    textAnchor="middle"
                    className="edge-label"
                    fill={colors[edge.medium] || colors.ethernet}
                  >
                    {edge.label.length > 53
                      ? edge.label.slice(0, 50) + "…"
                      : edge.label}
                  </text>
                  <title>{edge.label}</title>
                </g>
              );
            })}
            {nodes.map((n) => (
              <g
                key={n.id}
                data-node-id={n.id}
                className={
                  "map-node " +
                  n.kind +
                  (selected?.node?.id === n.id ? " selected" : "")
                }
                role="button"
                tabIndex={0}
                aria-label={n.name}
                transform={`translate(${n.x},${n.y})`}
                onClick={() => setSelected({ node: n })}
                onKeyDown={(e) => {
                  if (e.key === "Enter") setSelected({ node: n });
                }}
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  setDrag({
                    id: n.id,
                    x: n.x,
                    y: n.y,
                    px: e.clientX,
                    py: e.clientY,
                  });
                }}
              >
                <text x="3" y="-12" className="node-site">
                  {sitePath(rows, n.site) ||
                    (mode === "locations"
                      ? t("شعبه اصلی", "Root location")
                      : t("بدون تخصیص شعبه", "Unassigned"))}
                </text>
                <rect width="270" height="96" rx="12" className="node-body" />
                <rect
                  x="13"
                  y="15"
                  width="34"
                  height="34"
                  rx="8"
                  className="node-symbol"
                />
                <text
                  x="30"
                  y="37"
                  textAnchor="middle"
                  className="node-symbol-text"
                >
                  {n.kind === "sites"
                    ? "⌂"
                    : n.kind === "servers"
                      ? "VM"
                      : n.kind === "hosts"
                        ? "HV"
                        : "⇄"}
                </text>
                <text x="58" y="30" className="node-name">
                  {n.name.length > 26 ? n.name.slice(0, 24) + "…" : n.name}
                </text>
                <text x="58" y="47" className="node-subtitle">
                  {n.subtitle.slice(0, 32)}
                </text>
                {n.kind === "devices" ? (
                  <>
                    {Array.from(
                      { length: Math.min(Number(n.record?.ports) || 0, 16) },
                      (_, i) => (
                        <rect
                          key={i}
                          x={15 + i * 12}
                          y="68"
                          width="8"
                          height="10"
                          rx="1"
                          className="node-port"
                        />
                      ),
                    )}
                    <text
                      x="252"
                      y="77"
                      textAnchor="end"
                      className="node-subtitle"
                    >
                      {n.record?.ports || "?"} P
                    </text>
                  </>
                ) : (
                  <text x="17" y="77" className="node-subtitle">
                    {n.kind === "hosts"
                      ? n.record?.platform
                      : n.kind === "servers"
                        ? "VIRTUAL MACHINE / SERVER"
                        : n.kind === "external"
                          ? t(
                              "تکمیل مشخصات از بخش تجهیزات",
                              "Add device details in inventory",
                            )
                          : n.record?.address?.slice(0, 35)}
                  </text>
                )}
                <title>
                  {n.name} · {n.subtitle}
                </title>
              </g>
            ))}
          </svg>
        </div>
      )}
      {selected && (
        <div className="map-inspector">
          <div>
            <b>
              {selected.node?.name ||
                selected.edge?.record?.name ||
                selected.edge?.label}
            </b>
            <p>{selected.node?.subtitle || selected.edge?.label}</p>
            {selected.edge?.record?.description && (
              <p>{selected.edge.record.description}</p>
            )}
          </div>
          <div className="inline">
            {selected.node?.kind === "devices" && (
              <button
                className="btn primary"
                onClick={() => inspect(selected.node!.id)}
              >
                {t("مشاهده پورت‌ها", "Inspect ports")}
              </button>
            )}
            {canDelete && (selected.node?.record || selected.edge?.record) && <button className="btn danger" onClick={()=>open({type:"delete",row:selected.node?.record || selected.edge?.record})}>{t("حذف","Delete")}</button>}
            {canWrite && (selected.node?.record || selected.edge?.record) && (
              <button
                className="btn"
                onClick={() => {
                  const record = (selected.node?.record ||
                    selected.edge?.record)!;
                  open({ type: "edit", kind: record.kind, values: record });
                }}
              >
                <Pencil size={15} />
                {t("ویرایش", "Edit")}
              </button>
            )}
          </div>
        </div>
      )}
      <div className="panel-footer">
        <span>
          {nodes.length} {t("گره", "nodes")} · {graph.edges.length}{" "}
          {t("ارتباط", "connections")}
        </span>
        <small>
          {t(
            "بدون پایش زنده • چیدمان در همین مرورگر ذخیره می‌شود",
            "No live monitoring · Layout saved in this browser",
          )}
        </small>
      </div>
    </section>
  );
}
