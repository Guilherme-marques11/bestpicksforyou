import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { SiteLayout } from "@/components/site/SiteLayout";
import { AFFILIATE_NOTE, destinationName, loadDealsFeed } from "@/lib/deals";

// Short link used in the Instagram posts: /d/23 -> deal #23 on Amazon.
export const Route = createFileRoute("/d/$numero")({
  head: () => ({
    meta: [{ title: "Opening deal… | BestPicksForYou" }, { name: "robots", content: "noindex" }],
  }),
  component: DealRedirect,
});

function DealRedirect() {
  const { numero } = Route.useParams();
  const [link, setLink] = useState<string | null>(null);
  const [state, setState] = useState<"loading" | "found" | "missing" | "error">("loading");

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    loadDealsFeed()
      .then((feed) => {
        const target = feed.links[String(Number.parseInt(numero, 10))];
        if (!target) {
          setState("missing");
          return;
        }
        setLink(target);
        setState("found");
        timer = setTimeout(() => window.location.replace(target), 800);
      })
      .catch(() => setState("error"));
    return () => clearTimeout(timer);
  }, [numero]);

  return (
    <SiteLayout>
      <section className="mx-auto flex max-w-xl flex-col items-center px-4 py-24 text-center">
        <p className="font-mono text-xs tracking-widest text-primary uppercase">Deal #{numero}</p>
        {state === "loading" && <h1 className="mt-4 text-2xl font-semibold">Finding your deal…</h1>}
        {state === "found" && link && (
          <>
            <h1 className="mt-4 text-2xl font-semibold">
              Taking you to {destinationName(link)}…
            </h1>
            <a
              href={link}
              rel="sponsored nofollow"
              className="mt-6 text-sm font-semibold text-primary underline underline-offset-4"
            >
              Tap here if nothing happens
            </a>
          </>
        )}
        {(state === "missing" || state === "error") && (
          <>
            <h1 className="mt-4 text-2xl font-semibold">
              {state === "missing" ? "Deal not found" : "We couldn't load this deal"}
            </h1>
            <p className="mt-2 text-zinc-600">It may have expired. Check today's deals instead.</p>
            <a
              href="/deals"
              className="mt-6 rounded-xl bg-primary px-5 py-3 font-semibold text-primary-foreground"
            >
              See today's deals
            </a>
          </>
        )}
        <p className="mt-16 text-xs text-zinc-500">{AFFILIATE_NOTE}</p>
      </section>
    </SiteLayout>
  );
}
