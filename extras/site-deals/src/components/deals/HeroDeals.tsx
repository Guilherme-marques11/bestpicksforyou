import { ArrowUpRight } from "lucide-react";
import { useEffect, useState } from "react";
import { loadDealsFeed, usd, type Deal } from "@/lib/deals";

/** Four latest deals from the posting bot, shown in the homepage hero. */
export function HeroDeals() {
  const [deals, setDeals] = useState<Deal[] | null>(null);

  useEffect(() => {
    loadDealsFeed()
      .then((feed) => {
        const latest = [...feed.ofertas]
          .filter((d) => d.imagem)
          .sort((a, b) => b.postado_em.slice(0, 16).localeCompare(a.postado_em.slice(0, 16)))
          .slice(0, 4);
        setDeals(latest);
      })
      .catch(() => setDeals([]));
  }, []);

  if (deals && deals.length === 0) return null;

  return (
    <div aria-label="Today's deals" className="grid grid-cols-2 gap-3 sm:gap-4">
      {(deals ?? Array.from({ length: 4 }, () => null)).map((d, i) =>
        d ? (
          <a
            key={d.numero}
            href={`/d/${d.numero}`}
            className="lift group min-w-0 overflow-hidden rounded-2xl border bg-white/90 p-3 hover:border-primary sm:p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="rounded-full bg-primary px-2 py-0.5 text-xs font-bold text-primary-foreground">
                {d.desconto ? `-${d.desconto}%` : `#${d.numero}`}
              </span>
              <ArrowUpRight className="h-4 w-4 shrink-0 text-heat" aria-hidden="true" />
            </div>
            <div className="mt-2 flex h-28 items-center justify-center sm:h-36">
              <img
                src={d.imagem ?? ""}
                alt={d.produto}
                width={200}
                height={200}
                fetchPriority={i === 0 ? "high" : "auto"}
                className="h-full w-full object-contain mix-blend-multiply"
              />
            </div>
            <span className="mt-2 line-clamp-1 block text-xs text-muted-foreground sm:text-sm">
              {d.produto}
            </span>
            <span className="block text-base font-semibold text-heat">{usd(d.preco_por)}</span>
          </a>
        ) : (
          <div key={i} className="h-48 animate-pulse rounded-2xl border bg-white/70 sm:h-60" />
        ),
      )}
    </div>
  );
}
