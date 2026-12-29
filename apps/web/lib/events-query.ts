import type { EventStatus } from "@/lib/api";

/** null = no status filter: the API returns upcoming and ongoing events. */
export function eventStatusFromSearchParams(searchParams: Pick<URLSearchParams, "get">): EventStatus | null {
  const status = searchParams.get("status");
  return status === "upcoming" || status === "ongoing" || status === "past" ? status : null;
}

/** Maps URL search params to backend GET /events query object. */
export function searchParamsToEventQuery(searchParams: URLSearchParams): Record<string, unknown> {
  const status = eventStatusFromSearchParams(searchParams);
  const o: Record<string, unknown> = status ? { status } : {};
  if (status === "past") o.past_days = 30;
  const q = searchParams.get("q");
  if (q) o.q = q;
  const topic = searchParams.get("topic");
  if (topic) o.topic = topic;
  const mode = searchParams.get("mode");
  if (mode) o.mode = mode;
  const locality = searchParams.get("locality");
  if (locality && mode !== "online") o.locality = locality;
  const community = searchParams.get("community");
  if (community) o.community = community;
  if (searchParams.get("is_free") === "true") o.is_free = true;
  if (searchParams.get("is_student_friendly") === "true") o.is_student_friendly = true;
  const page = searchParams.get("page");
  if (page) {
    const n = Number(page);
    if (!Number.isNaN(n) && n >= 1) o.page = n;
  }
  return o;
}

export function buildEventsHref(
  base: Record<string, string | undefined>,
  overrides: Record<string, string | undefined | null>,
): string {
  const merged = { ...base, ...overrides };
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(merged)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, v);
  }
  const s = sp.toString();
  return s ? `/events?${s}` : "/events";
}
