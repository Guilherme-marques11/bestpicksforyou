import { createFileRoute, redirect } from "@tanstack/react-router";

// Menu links are built as /en/<path>; the deals page lives at /deals.
export const Route = createFileRoute("/$lang/deals")({
  beforeLoad: () => {
    throw redirect({ to: "/deals", replace: true });
  },
});
