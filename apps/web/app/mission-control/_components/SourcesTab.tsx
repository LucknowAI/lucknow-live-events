"use client";

import { useEffect, useState } from "react";
import { adminService, type AdminSource } from "@/lib/admin-api";
import { Loader2, Plus, Trash2, Shield, ShieldOff, ShieldCheck, X } from "lucide-react";

const STATUS_CONFIG = {
  active: { label: "Active", color: "bg-green-500/10 text-green-600" },
  whitelisted: { label: "Whitelisted", color: "bg-blue-500/10 text-blue-600" },
  blacklisted: { label: "Blacklisted", color: "bg-destructive/10 text-destructive" },
};

// The platforms the engine can run (backend/engine/sources REGISTRY) and the
// config_json keys each adapter reads (REQUIRED_CONFIG in admin_service.py).
type PlatformId = "bevy" | "luma" | "unstop";

// Migration 20261127120000_disable_old_sources dropped "competitions" from Unstop sources.
const UNSTOP_TYPES = ["hackathons", "workshops"] as const;

const PLATFORMS: Record<PlatformId, { label: string; urlPlaceholder: string }> = {
  bevy: { label: "Bevy (GDG chapters)", urlPlaceholder: "https://gdg.community.dev/gdg-lucknow/" },
  luma: { label: "Luma", urlPlaceholder: "https://lu.ma/lucknow" },
  unstop: { label: "Unstop", urlPlaceholder: "https://unstop.com/hackathons" },
};

// Admin-facing names for the config_json keys, used when the API reports a missing key.
const FIELD_LABELS: Record<string, string> = {
  chapter_id: "Chapter ID",
  latitude: "Latitude",
  longitude: "Longitude",
  opportunity_types: "Opportunity types",
  categories: "Categories",
  allowed_hosts: "Allowed host IDs",
};

type ConfigForm = {
  chapter_id: string;
  lucknow_community: boolean;
  latitude: string;
  longitude: string;
  categories: string;
  allowed_hosts: string;
  opportunity_types: string[];
};

/** Splits a comma-separated field into trimmed, non-empty values. */
function splitList(value: string): string[] {
  return value.split(",").map((v) => v.trim()).filter(Boolean);
}

/** Builds config_json for the platform, or returns the message for the field the admin must fix. */
function buildSourceConfig(
  platform: PlatformId,
  form: ConfigForm,
): { config: Record<string, unknown> } | { error: string } {
  if (platform === "bevy") {
    const id = Number(form.chapter_id);
    if (!form.chapter_id.trim() || !Number.isInteger(id) || id <= 0) {
      return { error: "Chapter ID must be a whole number, e.g. 1227." };
    }
    // Without lucknow_community, rules.online_allowed rejects the chapter's online events.
    return { config: form.lucknow_community ? { chapter_id: id, lucknow_community: true } : { chapter_id: id } };
  }
  if (platform === "luma") {
    const lat = Number(form.latitude);
    const lng = Number(form.longitude);
    if (!form.latitude.trim() || !Number.isFinite(lat) || lat < -90 || lat > 90) {
      return { error: "Latitude must be a number between -90 and 90." };
    }
    if (!form.longitude.trim() || !Number.isFinite(lng) || lng < -180 || lng > 180) {
      return { error: "Longitude must be a number between -180 and 180." };
    }
    // The Luma adapter keeps only events whose category or host is listed (luma.py to_event),
    // so a source with neither would run and never add anything.
    const categories = splitList(form.categories);
    const allowedHosts = splitList(form.allowed_hosts);
    if (categories.length === 0 && allowedHosts.length === 0) {
      return { error: "Add at least one category (e.g. Tech) or allowed host ID, or Luma won't add any events." };
    }
    return { config: { latitude: lat, longitude: lng, categories, allowed_hosts: allowedHosts } };
  }
  if (form.opportunity_types.length === 0) {
    return { error: "Pick at least one opportunity type." };
  }
  return { config: { opportunity_types: form.opportunity_types } };
}

/** Turns an API error into a sentence that names the form field, not the internal config_json key. */
function sourceErrorMessage(detail: unknown): string {
  if (typeof detail === "string") {
    const missing = detail.match(/^config_json for \w+ needs: (.+)$/);
    if (missing) {
      const fields = missing[1].split(", ").map((key) => FIELD_LABELS[key] ?? key);
      return `Fill in ${fields.join(" and ")}.`;
    }
    return detail;
  }
  // FastAPI validation errors come as a list of { msg } objects.
  if (Array.isArray(detail)) {
    const msgs = detail.map((d) => (d && typeof d === "object" && "msg" in d ? String(d.msg) : "")).filter(Boolean);
    if (msgs.length) return msgs.join(" ");
  }
  return "Failed to add source";
}

const inputClass =
  "mt-1 w-full rounded-lg border border-border bg-input px-3 py-2 text-sm focus:border-primary focus:outline-none";
const labelClass = "text-xs font-semibold text-muted-foreground uppercase tracking-wider";

function AddSourceModal({ onClose, onAdded }: { onClose: () => void; onAdded: (s: AdminSource) => void }) {
  const [form, setForm] = useState({ name: "", base_url: "", platform: "bevy" as PlatformId });
  const [config, setConfig] = useState<ConfigForm>({
    chapter_id: "",
    lucknow_community: true,
    latitude: "",
    longitude: "",
    categories: "Tech",
    allowed_hosts: "",
    opportunity_types: ["hackathons"],
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function toggleType(type: string) {
    setConfig((c) => ({
      ...c,
      opportunity_types: c.opportunity_types.includes(type)
        ? c.opportunity_types.filter((t) => t !== type)
        : [...c.opportunity_types, type],
    }));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    const built = buildSourceConfig(form.platform, config);
    if ("error" in built) {
      setError(built.error);
      return;
    }
    setSaving(true);
    try {
      const s = await adminService.createSource({
        name: form.name,
        base_url: form.base_url,
        platform: form.platform,
        config_json: built.config,
      });
      onAdded(s);
      onClose();
    } catch (e: any) {
      setError(sourceErrorMessage(e?.response?.data?.detail));
    } finally { setSaving(false); }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-card border border-border rounded-2xl w-full max-w-md shadow-2xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-extrabold text-lg">Add Source</h3>
          <button onClick={onClose} aria-label="Close"><X className="w-5 h-5" /></button>
        </div>
        <form onSubmit={submit} className="space-y-3">
          <div>
            <label htmlFor="source-platform" className={labelClass}>Platform</label>
            <select
              id="source-platform"
              value={form.platform}
              onChange={(e) => { setForm((f) => ({ ...f, platform: e.target.value as PlatformId })); setError(""); }}
              className={inputClass}
            >
              {(Object.keys(PLATFORMS) as PlatformId[]).map((id) => (
                <option key={id} value={id}>{PLATFORMS[id].label}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="source-name" className={labelClass}>Name</label>
            <input
              id="source-name"
              required
              placeholder="GDG Lucknow"
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="source-url" className={labelClass}>Base URL</label>
            <input
              id="source-url"
              required
              type="url"
              placeholder={PLATFORMS[form.platform].urlPlaceholder}
              value={form.base_url}
              onChange={(e) => setForm((f) => ({ ...f, base_url: e.target.value }))}
              className={inputClass}
            />
          </div>

          {form.platform === "bevy" && (
            <div>
              <label htmlFor="source-chapter" className={labelClass}>Chapter ID</label>
              <input
                id="source-chapter"
                required
                inputMode="numeric"
                placeholder="1227"
                value={config.chapter_id}
                onChange={(e) => setConfig((c) => ({ ...c, chapter_id: e.target.value }))}
                className={inputClass}
              />
              <p className="mt-1 text-xs text-muted-foreground">
                In the chapter page&apos;s source, look for <code>chapter_id = &apos;1227&apos;</code>.
              </p>
              <label className="mt-2 flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={config.lucknow_community}
                  onChange={(e) => setConfig((c) => ({ ...c, lucknow_community: e.target.checked }))}
                />
                Lucknow community: also list its online events
              </label>
            </div>
          )}

          {form.platform === "luma" && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="source-lat" className={labelClass}>Latitude</label>
                <input
                  id="source-lat"
                  required
                  inputMode="decimal"
                  placeholder="26.8467"
                  value={config.latitude}
                  onChange={(e) => setConfig((c) => ({ ...c, latitude: e.target.value }))}
                  className={inputClass}
                />
              </div>
              <div>
                <label htmlFor="source-lng" className={labelClass}>Longitude</label>
                <input
                  id="source-lng"
                  required
                  inputMode="decimal"
                  placeholder="80.9462"
                  value={config.longitude}
                  onChange={(e) => setConfig((c) => ({ ...c, longitude: e.target.value }))}
                  className={inputClass}
                />
              </div>
              <p className="col-span-2 -mt-1 text-xs text-muted-foreground">
                Luma lists events near this point. Lucknow is 26.8467, 80.9462.
              </p>
              <div className="col-span-2">
                <label htmlFor="source-categories" className={labelClass}>Categories</label>
                <input
                  id="source-categories"
                  placeholder="Tech, AI"
                  value={config.categories}
                  onChange={(e) => setConfig((c) => ({ ...c, categories: e.target.value }))}
                  className={inputClass}
                />
              </div>
              <div className="col-span-2">
                <label htmlFor="source-hosts" className={labelClass}>Allowed host IDs (optional)</label>
                <input
                  id="source-hosts"
                  placeholder="usr-AbC123"
                  value={config.allowed_hosts}
                  onChange={(e) => setConfig((c) => ({ ...c, allowed_hosts: e.target.value }))}
                  className={inputClass}
                />
              </div>
              <p className="col-span-2 -mt-1 text-xs text-muted-foreground">
                Comma-separated. Only events in these Luma categories, or hosted by these hosts, are added; give at
                least one. Host IDs are Luma&apos;s host <code>api_id</code> values, not display names.
              </p>
            </div>
          )}

          {form.platform === "unstop" && (
            <fieldset>
              <legend className={labelClass}>Opportunity types</legend>
              <div className="mt-2 flex flex-wrap gap-3">
                {UNSTOP_TYPES.map((type) => (
                  <label key={type} className="flex items-center gap-1.5 text-sm capitalize">
                    <input
                      type="checkbox"
                      checked={config.opportunity_types.includes(type)}
                      onChange={() => toggleType(type)}
                    />
                    {type}
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
          <div className="flex gap-3 pt-1">
            <button type="button" onClick={onClose} className="flex-1 rounded-lg border border-border py-2 text-sm font-semibold">Cancel</button>
            <button type="submit" disabled={saving} className="flex-1 rounded-lg bg-primary text-primary-foreground py-2 text-sm font-bold disabled:opacity-50">
              {saving ? <Loader2 className="w-4 h-4 animate-spin mx-auto" /> : "Add Source"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function SourcesTab() {
  const [sources, setSources] = useState<AdminSource[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  useEffect(() => {
    let active = true;
    queueMicrotask(async () => {
      if (!active) return;
      setLoading(true);
      const data = await adminService.listSources().catch(() => [] as AdminSource[]);
      if (active) {
        setSources(data);
        setLoading(false);
      }
    });
    return () => { active = false; };
  }, []);

  async function setStatus(id: string, status: "active" | "whitelisted" | "blacklisted") {
    setActionId(id);
    setActionError(null);
    try {
      const updated = await adminService.setSourceStatus(id, status);
      setSources((list) => list.map((s) => s.id === id ? updated : s));
    } catch {
      setActionError("Could not update this source. Please try again.");
    } finally {
      setActionId(null);
    }
  }

  async function deleteSource(id: string) {
    if (!confirm("Delete this source permanently?")) return;
    setActionId(id);
    setActionError(null);
    try {
      await adminService.deleteSource(id);
      setSources((list) => list.filter((s) => s.id !== id));
    } catch {
      setActionError("Could not delete this source. Please try again.");
    } finally {
      setActionId(null);
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-extrabold text-base">{sources.length} Sources</h2>
        <div className="flex gap-2">
          <button onClick={() => setShowAdd(true)} className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary text-primary-foreground text-xs font-bold">
            <Plus className="w-4 h-4" /> Add Source
          </button>
        </div>
      </div>

      {actionError && (
        <div role="alert" className="mb-4 rounded-xl border border-destructive/20 bg-destructive/10 px-4 py-3 text-sm font-medium text-destructive">
          {actionError}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-16"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
      ) : (
        <div className="rounded-xl border border-border overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left px-4 py-3 font-semibold text-muted-foreground text-xs uppercase">Source</th>
                <th className="text-left px-4 py-3 font-semibold text-muted-foreground text-xs uppercase hidden md:table-cell">Platform</th>
                <th className="text-left px-4 py-3 font-semibold text-muted-foreground text-xs uppercase">Status</th>
                <th className="text-left px-4 py-3 font-semibold text-muted-foreground text-xs uppercase hidden lg:table-cell">Trust</th>
                <th className="text-left px-4 py-3 font-semibold text-muted-foreground text-xs uppercase hidden lg:table-cell">Last Success</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {sources.map((src) => {
                const cfg = STATUS_CONFIG[src.status] ?? STATUS_CONFIG.active;
                return (
                  <tr key={src.id} className="hover:bg-muted/20 transition-colors group">
                    <td className="px-4 py-3">
                      <div className="font-semibold">{src.name}</div>
                      <div className="text-xs text-muted-foreground truncate max-w-[200px]">{src.base_url}</div>
                    </td>
                    <td className="px-4 py-3 hidden md:table-cell text-muted-foreground capitalize">{src.platform ?? "—"}</td>
                    <td className="px-4 py-3">
                      <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded-full uppercase ${cfg.color}`}>
                        {cfg.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 hidden lg:table-cell">
                      <div className="flex items-center gap-1.5">
                        <div className="h-1.5 w-16 bg-muted rounded-full overflow-hidden">
                          <div className="h-full bg-primary rounded-full" style={{ width: `${src.trust_score * 100}%` }} />
                        </div>
                        <span className="text-xs text-muted-foreground">{Math.round(src.trust_score * 100)}%</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 hidden lg:table-cell text-xs text-muted-foreground">
                      {src.last_success_at ? new Date(src.last_success_at).toLocaleDateString("en-IN") : "Never"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1 justify-end opacity-100 md:opacity-0 md:group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
                        {src.status !== "whitelisted" && (
                          <button onClick={() => setStatus(src.id, "whitelisted")} disabled={actionId === src.id} title="Whitelist" className="p-1.5 rounded-lg hover:bg-blue-500/10">
                            <ShieldCheck className="w-3.5 h-3.5 text-blue-500" />
                          </button>
                        )}
                        {src.status !== "blacklisted" && (
                          <button onClick={() => setStatus(src.id, "blacklisted")} disabled={actionId === src.id} title="Blacklist" className="p-1.5 rounded-lg hover:bg-destructive/10">
                            <ShieldOff className="w-3.5 h-3.5 text-destructive" />
                          </button>
                        )}
                        {src.status !== "active" && (
                          <button onClick={() => setStatus(src.id, "active")} disabled={actionId === src.id} title="Set Active" className="p-1.5 rounded-lg hover:bg-green-500/10">
                            <Shield className="w-3.5 h-3.5 text-green-500" />
                          </button>
                        )}
                        <button onClick={() => deleteSource(src.id)} disabled={actionId === src.id} title="Delete" className="p-1.5 rounded-lg hover:bg-destructive/10 text-destructive">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {showAdd && <AddSourceModal onClose={() => setShowAdd(false)} onAdded={(s) => { setSources((list) => [s, ...list]); setShowAdd(false); }} />}

    </div>
  );
}
