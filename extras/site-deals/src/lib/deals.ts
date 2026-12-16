// Deals feed published by the BestPicksForYou posting bot (GitHub Pages).
export const DEALS_FEED_URL = "https://guilherme-marques11.github.io/bestpicksforyou/ofertas.json";

export type Deal = {
  numero: number;
  produto: string;
  preco_de: number | null;
  preco_por: number;
  desconto: number | null;
  cupom: string | null;
  termina_em: string | null;
  loja: string | null;
  imagem: string | null;
  link: string;
  postado_em: string;
};

export type DealsFeed = {
  atualizado_em: string;
  ofertas: Deal[];
  links: Record<string, string>;
};

export async function loadDealsFeed(): Promise<DealsFeed> {
  const res = await fetch(`${DEALS_FEED_URL}?t=${Date.now()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Feed HTTP ${res.status}`);
  return (await res.json()) as DealsFeed;
}

export const usd = (n: number): string =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });

/** "Dec 22" when the deal ends within the next 14 days, otherwise null. */
export function endsSoon(iso: string | null): string | null {
  if (!iso) return null;
  const end = new Date(iso);
  const days = (end.getTime() - Date.now()) / 86_400_000;
  if (Number.isNaN(days) || days < 0 || days > 14) return null;
  return end.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export function destinationName(link: string): string {
  try {
    const host = new URL(link).hostname.toLowerCase();
    if (host.includes("amazon.") || host.includes("amzn.")) return "Amazon.com";
    return host.replace(/^www\./, "");
  } catch {
    return "the store";
  }
}

export const AFFILIATE_NOTE =
  "Prices and availability may change at any time. As an Amazon Associate I earn from qualifying purchases.";
