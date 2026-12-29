"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { adminService, type EventSubmission } from "@/lib/admin-api";
import { CheckCircle, ExternalLink, Inbox, Loader2, RefreshCw, XCircle } from "lucide-react";

export function EventSubmissionReview({ onResolved }: { onResolved: () => void }) {
  const [items, setItems] = useState<EventSubmission[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    const data = await adminService.listEventSubmissions().catch(() => []);
    setItems(data);
    setLoading(false);
  }

  useEffect(() => {
    let active = true;
    queueMicrotask(() => { if (active) void load(); });
    return () => { active = false; };
  }, []);

  async function resolve(id: string, action: "review" | "reject") {
    setActionId(id);
    setActionError(null);
    const request = action === "review"
      ? adminService.reviewEventSubmission(id)
      : adminService.rejectEventSubmission(id);
    try {
      await request;
      setItems((list) => list.filter((item) => item.id !== id));
      onResolved();
    } catch {
      setActionError("Could not update this event submission. Please try again.");
    } finally {
      setActionId(null);
    }
  }

  return (
    <section className="mb-12">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="font-extrabold text-lg">Event Link Review</h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Public event links waiting for a maintainer to check them.
          </p>
          <p className="text-xs text-muted-foreground mt-2">
            Mark reviewed only records that you checked the link; it does not publish an event or start an import.
            For Luma, Unstop, and Bevy links, use Sources to check or configure the relevant source.
            The next scheduled run checks enabled sources and publishes eligible events under the existing rules.
            Configuring a source does not guarantee that a particular event will be listed.
          </p>
        </div>
        <button
          onClick={load}
          className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground hover:text-primary transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
        </button>
      </div>

      {actionError && (
        <div className="mb-4 max-w-3xl rounded-xl border border-destructive/20 bg-destructive/10 px-4 py-3 text-sm font-medium text-destructive">
          {actionError}
        </div>
      )}

      {loading && items.length === 0 ? (
        <div className="flex items-center gap-2 text-muted-foreground py-8">
          <Loader2 className="w-5 h-5 animate-spin" /> Loading event submissions…
        </div>
      ) : items.length === 0 ? (
        <div className="flex items-center gap-3 rounded-xl border border-dashed border-border bg-card px-5 py-4 text-sm text-muted-foreground">
          <Inbox className="w-4 h-4" /> No pending event links.
        </div>
      ) : (
        <div className="space-y-3 max-w-3xl">
          {items.map((item) => {
            const isActioning = actionId === item.id;
            return (
              <div key={item.id} className="rounded-xl border border-border bg-card p-5">
                <div className="flex flex-col sm:flex-row sm:items-center gap-4 justify-between">
                  <div className="min-w-0">
                    {item.event_url?.trim() ? (
                      <a
                        href={item.event_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-2 text-sm font-bold text-primary hover:underline"
                      >
                        <ExternalLink className="w-4 h-4 flex-shrink-0" />
                        <span className="truncate">{item.event_url}</span>
                      </a>
                    ) : (
                      <p className="text-sm text-muted-foreground">No event URL recorded</p>
                    )}
                    {item.matching_event_slug && (
                      <Link
                        href={`/events/${item.matching_event_slug}`}
                        className="inline-block mt-2 text-sm font-bold text-primary hover:underline"
                      >
                        Already listed
                      </Link>
                    )}
                    <p className="mt-2 text-[11px] text-muted-foreground">
                      Submitted {new Date(item.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}
                    </p>
                  </div>
                  <div className="flex gap-2 flex-shrink-0">
                    <button
                      onClick={() => resolve(item.id, "review")}
                      disabled={isActioning}
                      className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-green-500/10 text-green-600 text-xs font-bold border border-green-500/20 hover:bg-green-500/20 transition-colors disabled:opacity-50"
                    >
                      {isActioning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle className="w-3.5 h-3.5" />}
                      Mark reviewed
                    </button>
                    <button
                      onClick={() => resolve(item.id, "reject")}
                      disabled={isActioning}
                      className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-destructive/10 text-destructive text-xs font-bold border border-destructive/20 hover:bg-destructive/20 transition-colors disabled:opacity-50"
                    >
                      {isActioning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <XCircle className="w-3.5 h-3.5" />}
                      Reject
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
