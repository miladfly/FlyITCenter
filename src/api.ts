export let csrf = "";
export function setCSRF(value: string) {
  csrf = value;
}
export async function api(path: string, method = "GET", body?: unknown) {
  const form = body instanceof FormData;
  const r = await fetch("/api" + path, {
    method,
    headers: {
      ...(form ? {} : { "Content-Type": "application/json" }),
      "X-CSRF-Token": csrf,
    },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok)
    throw new Error(
      typeof data.detail === "string" ? data.detail : "Request failed",
    );
  return data;
}
export type Row = {
  id: string;
  kind: string;
  name: string;
  [key: string]: any;
};
export type Company = {
  id: string;
  name: string;
  industry: string;
  counts: Record<string, number>;
};
