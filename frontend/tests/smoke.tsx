import { renderToStaticMarkup } from "react-dom/server";
import { App } from "../src/main";
import assert from "node:assert/strict";
import type { Info } from "../src/api";
import { readFileSync } from "node:fs";
const initial: Info = JSON.parse(readFileSync(0, "utf8"));
for (const view of [
  "Chat",
  "Live voice",
  "Conversations",
  "Legal library",
  "Case law",
  "Documents",
  "Legal drafts",
  "Know your rights",
  "Knowledge base",
  "Model manager",
  "Setup",
  "Settings",
  "Privacy centre",
] as const) {
  const html = renderToStaticMarkup(<App view={view} initial={initial} />);
  assert(html.includes("Madadgaar"));
  assert(!html.includes('src="http'));
  if (view === "Chat")
    assert(html.includes("Legal question") && html.includes("Article 14"));
  if (view === "Live voice") assert(html.includes("Start voice session"));
  console.log("rendered", view);
}
