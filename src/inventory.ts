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
