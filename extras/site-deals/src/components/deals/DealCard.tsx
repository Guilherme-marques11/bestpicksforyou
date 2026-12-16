import { endsSoon, usd, type Deal } from "@/lib/deals";

export function DealCard({ d, highlighted }: { d: Deal; highlighted: boolean }) {
  const ends = endsSoon(d.termina_em);
  return (
    <article
      id={`deal-${d.numero}`}
      className={`flex scroll-mt-24 flex-col overflow-hidden rounded-2xl border bg-white shadow-sm transition-shadow ${
        highlighted ? "border-primary ring-4 ring-primary/30" : "border-zinc-200"
      }`}
    >
      <div className="relative flex aspect-square items-center justify-center bg-white p-6">
        {d.imagem ? (
          <img
            src={d.imagem}
            alt={d.produto}
            loading="lazy"
            className="max-h-full max-w-full object-contain"
          />
        ) : (
          <span className="text-sm text-zinc-400">No photo</span>
        )}
        <span className="absolute top-3 left-3 rounded-full bg-ink px-3 py-1 text-sm font-semibold text-white">
          #{d.numero}
        </span>
        {d.desconto ? (
          <span className="absolute top-3 right-3 rounded-full bg-primary px-3 py-1 text-sm font-bold text-primary-foreground">
            -{d.desconto}%
          </span>
        ) : null}
      </div>
      <div className="flex flex-1 flex-col gap-2 border-t border-zinc-100 p-5">
        {d.loja && <p className="font-mono text-xs text-zinc-500 uppercase">{d.loja}</p>}
        <h2 className="text-base leading-snug font-medium">{d.produto}</h2>
        <div className="flex items-baseline gap-2">
          <span className="text-2xl font-semibold text-primary">{usd(d.preco_por)}</span>
          {d.preco_de && d.preco_de > d.preco_por ? (
            <s className="text-sm text-zinc-500">was {usd(d.preco_de)}</s>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2 text-xs font-semibold">
          {d.cupom && <span className="rounded-full bg-zinc-100 px-3 py-1">Code: {d.cupom}</span>}
          {ends && <span className="rounded-full bg-zinc-100 px-3 py-1">Ends {ends}</span>}
        </div>
        <a
          href={d.link}
          target="_blank"
          rel="sponsored nofollow noopener"
          className="mt-auto inline-flex items-center justify-center rounded-xl bg-ink px-4 py-3 text-sm font-semibold text-white transition-opacity hover:opacity-90"
        >
          View deal on Amazon
        </a>
      </div>
    </article>
  );
}
