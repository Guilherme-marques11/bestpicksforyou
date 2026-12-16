import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { SiteLayout } from "@/components/site/SiteLayout";
import { DealCard } from "@/components/deals/DealCard";
import { AFFILIATE_NOTE, loadDealsFeed, type DealsFeed } from "@/lib/deals";

export const Route = createFileRoute("/deals")({
  head: () => ({
    meta: [
      { title: "Today's Deals | BestPicksForYou" },
      {
        name: "description",
        content:
          "Hand-picked Amazon deals from our Instagram and Facebook posts, updated every day.",
      },
    ],
  }),
  component: DealsPage,
});

function DealsPage() {
  const [feed, setFeed] = useState<DealsFeed | null>(null);
  const [error, setError] = useState(false);
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState<number | null>(null);

  useEffect(() => {
    loadDealsFeed()
      .then(setFeed)
      .catch(() => setError(true));
  }, []);

  const deals = useMemo(() => {
    if (!feed) return [];
    return [...feed.ofertas].sort((a, b) => {
      const byDate = b.postado_em.slice(0, 16).localeCompare(a.postado_em.slice(0, 16));
      return byDate !== 0 ? byDate : a.numero - b.numero;
    });
  }, [feed]);

  function findDeal(e: FormEvent) {
    e.preventDefault();
    const n = Number.parseInt(query.trim().replace("#", ""), 10);
    if (!Number.isFinite(n)) return;
    const el = document.getElementById(`deal-${n}`);
    if (el) {
      setHighlight(n);
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    } else {
      window.location.href = `/d/${n}`;
    }
  }

  return (
    <SiteLayout>
      <section className="mx-auto max-w-6xl px-4 pt-12 pb-6">
        <p className="font-mono text-xs tracking-widest text-primary uppercase">
          Updated every day
        </p>
        <h1 className="mt-3 text-4xl font-semibold tracking-[-0.03em] sm:text-5xl">
          Today's Deals
        </h1>
        <p className="mt-3 max-w-xl text-lg text-zinc-600">
          Saw a deal on Instagram? Type its number:
        </p>
        <form onSubmit={findDeal} className="mt-5 flex max-w-md gap-2">
          <input
            type="text"
            inputMode="numeric"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. 23"
            aria-label="Deal number"
            className="min-w-0 flex-1 rounded-xl border border-zinc-300 bg-white px-4 py-3 text-base outline-none focus:border-primary"
          />
          <button
            type="submit"
            className="rounded-xl bg-primary px-5 py-3 font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            Find deal
          </button>
        </form>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-10">
        {error && (
          <p className="rounded-xl border border-zinc-200 bg-white p-6 text-zinc-600">
            We couldn't load the deals right now. Please try again in a moment.
          </p>
        )}
        {!feed && !error && <p className="py-10 text-zinc-500">Loading deals…</p>}
        {feed && deals.length === 0 && (
          <p className="py-10 text-zinc-500">No deals right now. Check back soon!</p>
        )}

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {deals.map((d) => (
            <DealCard key={d.numero} d={d} highlighted={highlight === d.numero} />
          ))}
        </div>

        <p className="mt-10 text-center text-sm text-zinc-500">{AFFILIATE_NOTE}</p>
      </section>
    </SiteLayout>
  );
}
