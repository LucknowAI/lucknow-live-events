"use client";

import { useState } from "react";
import { PlusCircle, Info, Send } from "lucide-react";
import { ApiError, eventService } from "@/lib/api";

export function CommunitySubmitForm() {
  const [toast, setToast] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [link, setLink] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const showToast = (message: string) => {
    setToast(message);
    setTimeout(() => setToast(null), 3000);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !link || submitting) return;

    setSubmitting(true);
    try {
      await eventService.submitCommunity({ name, url: link });
      showToast("Sent to moderation!");
      setName("");
      setLink("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        showToast("You're submitting too quickly! Please wait a while before trying again.");
      } else {
        showToast("Could not submit this community. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-card border border-border rounded-2xl p-6 mt-12 relative overflow-hidden">
      <div className="flex items-center gap-3 mb-4">
        <PlusCircle className="w-6 h-6 text-primary" />
        <h2 className="text-xl font-bold">Did we miss a community?</h2>
      </div>
      <p className="text-sm text-muted-foreground mb-6">
        Submit a community for review. Approved groups appear in the directory, even without events.
        Groups already listed appear only once.
      </p>
      
      <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-4">
        <div className="flex-1">
          <input
            type="text"
            placeholder="Community Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="w-full h-10 rounded-xl border border-border bg-background px-4 text-sm font-medium focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary shadow-sm transition-all"
          />
        </div>
        <div className="flex-1">
          <input
            type="url"
            pattern="[Hh][Tt][Tt][Pp][Ss]?://.+"
            title="Enter a link starting with http:// or https://"
            placeholder="Community Link"
            value={link}
            onChange={(e) => setLink(e.target.value)}
            required
            className="w-full h-10 rounded-xl border border-border bg-background px-4 text-sm font-medium focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary shadow-sm transition-all"
          />
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="h-10 px-6 rounded-xl bg-primary text-primary-foreground text-sm font-bold shadow-md hover:bg-primary/90 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Send className="w-4 h-4" /> {submitting ? "Submitting..." : "Submit"}
        </button>
      </form>

      {toast && (
        <div className="absolute top-6 right-6 flex items-center gap-2 bg-primary text-primary-foreground px-4 py-2 rounded-lg shadow-lg font-medium text-sm z-50 animate-in fade-in">
          <Info className="w-4 h-4" />
          {toast}
        </div>
      )}
    </div>
  );
}
