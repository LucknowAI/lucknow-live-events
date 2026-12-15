"use client";

export default function ErrorPage({ unstable_retry }: { unstable_retry: () => void }) {
  return (
    <div role="alert" className="max-w-xl mx-auto py-28 px-6 text-center">
      <h1 className="text-2xl font-bold mb-3">Events are temporarily unavailable</h1>
      <p className="text-muted-foreground mb-8">We couldn&apos;t load this page. Please try again in a minute.</p>
      <button
        type="button"
        onClick={() => unstable_retry()}
        className="rounded-full bg-primary text-primary-foreground px-6 py-3 font-semibold hover:bg-primary/90 transition-colors"
      >
        Try again
      </button>
    </div>
  );
}
