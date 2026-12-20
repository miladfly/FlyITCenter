import type { Row } from "./api";
export type Translate = (fa: string, en: string) => string;
export const allOf = (rows: Row[], kind: string) =>
  rows.filter((r) => r.kind === kind);
export function sitePath(rows: Row[], id: string): string {
  const parts: string[] = [];
  const seen = new Set<string>();
  let r = rows.find((r) => r.kind === "sites" && r.id === id);
  while (r && !seen.has(r.id)) {
    seen.add(r.id);
    parts.unshift(r.name);
    r = rows.find((x) => x.kind === "sites" && x.id === r?.parentId);
  }
  return parts.join(" / ");
}
export function inScope(rows: Row[], record: Row, site: string): boolean {
  if (!site) return true;
  if (site === "unassigned")
    return !record.siteId && !["sites", "circuits"].includes(record.kind);
  const ids = new Set([site]);
  let count = 0;
  while (count !== ids.size) {
    count = ids.size;
    rows
      .filter((r) => r.kind === "sites" && ids.has(r.parentId))
      .forEach((r) => ids.add(r.id));
  }
  if (record.kind === "sites") return ids.has(record.id);
  if (record.kind === "circuits")
    return ids.has(record.fromSiteId) || ids.has(record.toSiteId);
  return ids.has(record.siteId);
}
export function portNumber(value: unknown) {
  return Number(String(value || "").match(/\d+$/)?.[0] || 0);
}
export function connectedPorts(link: Row, device: Row) {
  if (
    link.sourceId === device.id ||
    (!link.sourceId &&
      link.source === device.name &&
      (!link.siteId || link.siteId === device.siteId))
  )
    return String(link.sourcePort || "")
      .split(",")
      .map(portNumber);
  if (
    link.targetId === device.id ||
    (!link.targetId &&
      link.target === device.name &&
      (!link.siteId || link.siteId === device.siteId))
  )
    return String(link.targetPort || "")
      .split(",")
      .map(portNumber);
  return [];
}
export const media: Record<string, [string, string]> = {
  fiber: ["فیبر نوری", "Fiber"],
  radio: ["رادیو", "Radio"],
  tunnel: ["تونل", "Tunnel"],
  ethernet: ["کابل شبکه", "Ethernet"],
};
/** Number in the reader's digits (Persian digits in Persian mode). */
export const fmtNum = (n: number | string, fa: boolean) =>
  Number(n).toLocaleString(fa ? "fa-IR" : "en-US");
/** A YYYY-MM-DD date: Solar Hijri in Persian mode, readable Gregorian otherwise. */
export function fmtDate(iso: string, fa: boolean) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || "")) return iso || "—";
  const d = new Date(iso + "T12:00:00Z");
  return d.toLocaleDateString(fa ? "fa-IR-u-ca-persian" : "en-GB", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  });
}
/** A timestamp in Tehran time, in the reader's calendar. */
export const fmtTime = (iso: string, fa: boolean) =>
  new Date(iso).toLocaleString(fa ? "fa-IR" : "en-GB", {
    timeZone: "Asia/Tehran",
    dateStyle: "medium",
    timeStyle: "short",
  });
