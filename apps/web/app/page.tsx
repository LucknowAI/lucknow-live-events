import { ArrowRight, Sparkles } from "lucide-react";
import Link from "next/link";
import { eventService, Event } from "@/lib/api";
import { EventCard } from "@/components/EventCard";

export const revalidate = 60; // SSR with 60s cache

export default async function HomePage() {
  let currentEvents: Event[] = [];
  let featuredEvents: Event[] = [];
  let thisWeekEvents: Event[] = [];
  let studentEvents: Event[] = [];

  try {
    currentEvents = (await eventService.getCurrent(6)).items;
  } catch (e) {
    console.error("Failed to fetch current events:", e);
  }

  try {
    featuredEvents = await eventService.getFeatured();
  } catch (e) {
    console.error("Failed to fetch featured events:", e);
  }

  try {
    thisWeekEvents = await eventService.getThisWeek();
  } catch (e) {
    console.error("Failed to fetch this week events:", e);
  }

  try {
    studentEvents = await eventService.getStudentFriendly();
  } catch (e) {
    console.error("Failed to fetch student-friendly events:", e);
  }

  return (
    <div className="flex flex-col gap-16 py-12 px-6">
      {/* Hero Section */}
      <section className="flex flex-col items-center text-center max-w-3xl mx-auto space-y-6">
        <Sparkles className="w-8 h-8 text-primary shadow-primary drop-shadow-md" />
        <h1 className="text-4xl md:text-6xl font-bold tracking-tight text-foreground">
          Lucknow Tech Events
        </h1>
        <p className="text-sm tracking-widest text-primary uppercase font-bold">
          Empowering the Local Community
        </p>
        <p className="text-lg md:text-xl text-muted-foreground mt-2 max-w-2xl">
          The central directory for tech events across Lucknow and Uttar Pradesh. Discover meetups, hackathons, and workshops organized by the community.
        </p>
        <div className="pt-4 flex flex-wrap justify-center gap-4">
          <Link
            href="/events"
            className="inline-flex items-center justify-center rounded-full bg-primary text-primary-foreground px-6 py-3 font-semibold hover:bg-primary/90 transition-colors"
          >
            Browse Events
          </Link>
          <Link
            href="/submit"
            className="inline-flex items-center justify-center rounded-full border border-border bg-transparent text-foreground px-6 py-3 font-semibold hover:bg-muted transition-colors"
          >
            Submit an Event
          </Link>
        </div>
      </section>

      <div className="w-full h-px bg-border max-w-4xl mx-auto" />

      {/* Upcoming & happening now */}
      <section className="space-y-6 w-full max-w-6xl mx-auto">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold tracking-tight">Upcoming &amp; happening now</h2>
          <Link href="/events" className="text-sm text-primary flex items-center gap-1 hover:underline">
            View all <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {currentEvents.length > 0 ? (
          <EventGrid events={currentEvents} />
        ) : (
          <div className="rounded-xl border border-dashed border-border p-12 text-center flex flex-col items-center">
            <p className="text-muted-foreground mb-4">No upcoming events yet.</p>
            <Link href="/submit" className="text-primary hover:underline text-sm font-medium">
              Submit an event
            </Link>
          </div>
        )}
      </section>

      <Shelf title="Featured Events" events={featuredEvents} />
      <Shelf title="This Week" events={thisWeekEvents} />
      <Shelf
        title="Student-friendly & free"
        events={studentEvents}
        href="/events?is_student_friendly=true&is_free=true"
      />
    </div>
  );
}

function EventGrid({ events }: { events: Event[] }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {events.map((event) => <EventCard key={event.id} event={event} />)}
    </div>
  );
}

// Secondary shelves only render when they have events.
function Shelf({ title, events, href }: { title: string; events: Event[]; href?: string }) {
  if (events.length === 0) return null;
  return (
    <section className="space-y-6 w-full max-w-6xl mx-auto">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold tracking-tight">{title}</h2>
        {href && (
          <Link href={href} className="text-sm text-primary hover:underline">
            View filtered list →
          </Link>
        )}
      </div>
      <EventGrid events={events} />
    </section>
  );
}
