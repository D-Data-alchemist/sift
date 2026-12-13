import { Engine, WEIGHTS, type Contribution, type Hit } from "./engine/engine.ts";
import { FIELDS, Index } from "./engine/storage.ts";
import type { Segment } from "./engine/snippets.ts";

const PAGE = 10;
const EXAMPLES = ["remove duplicates from a list", "generater expresions", '"with open" file', "immut*", "os.path"];

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const input = byId<HTMLInputElement>("query");
const status = byId("status");
const corrections = byId("corrections");
const list = byId("results");
const more = byId<HTMLButtonElement>("more");
const examples = byId("examples");

let engine: Engine;
let limit = PAGE;

/** Make an element. Text always goes in as text, never as HTML. */
function make(tag: string, className = "", ...children: (Node | string)[]): HTMLElement {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.append(...children);
  return element;
}

function marked(segments: Segment[]): (Node | string)[] {
  return segments.map((segment) => (segment.hit ? make("mark", "", segment.text) : segment.text));
}

function search(): void {
  const query = input.value;
  const started = performance.now();
  const { total, hits } = engine.search(query, limit);
  const took = performance.now() - started;

  const url = new URL(location.href);
  if (query.trim()) url.searchParams.set("q", query);
  else url.searchParams.delete("q");
  history.replaceState(null, "", url);

  const count = engine.index.documents.length;
  status.textContent = !query.trim()
    ? `${count} sections ready. Type something, or try an example.`
    : total
      ? `${total} of ${count} sections, found in ${took.toFixed(1)} ms`
      : "Nothing matches. Try fewer words, or remove the quotes.";

  showCorrections(hits);
  list.replaceChildren(...hits.map(showHit));
  more.hidden = hits.length >= total;
}

function showCorrections(hits: Hit[]): void {
  const changed = new Map<string, Set<string>>();
  for (const part of hits.flatMap((hit) => hit.why)) {
    if (part.how !== "typo") continue;
    const matched = changed.get(part.clause) ?? new Set();
    changed.set(part.clause, matched.add(part.matched.join(" ")));
  }
  corrections.hidden = changed.size === 0;
  corrections.textContent = [...changed]
    .map(([typed, matched]) => `No section contains “${typed}”. Showing ${[...matched].join(", ")}.`)
    .join(" ");
}

function showHit(hit: Hit, place: number): HTMLElement {
  const { url, page, title } = engine.index.documents[hit.document];
  const link = make("a", "", ...marked(hit.title)) as HTMLAnchorElement;
  link.href = url;

  const why = make("details", "why", make("summary", "", "Why this result?"), showWhy(hit)) as HTMLDetailsElement;
  why.open = place === 0;

  const item = make("li", "", make("h2", "", link));
  if (page !== title) item.append(make("p", "page", page));
  item.append(make("p", "snippet", ...marked(hit.snippet)), why);
  return item;
}

function showWhy(hit: Hit): HTMLElement {
  const rows = hit.why.map((part) => {
    const bar = make("span", "fill");
    bar.style.width = `${(part.score / hit.score) * 100}%`;
    return make(
      "li",
      "",
      make("span", "term", part.matched.join(" ")),
      make("span", "bar", bar),
      make("span", "points", part.score.toFixed(2)),
      make("span", "reason", reason(part)),
    );
  });
  return make(
    "div",
    "",
    make("ul", "", ...rows),
    make("p", "total", `Total score ${hit.score.toFixed(2)}. Rarer words count for more, and repeats count for less each time.`),
  );
}

function reason(part: Contribution): string {
  const places = FIELDS.flatMap((field, i) => {
    if (!part.counts[i]) return [];
    const name = field === "page" ? "page title" : field;
    const weight = WEIGHTS[i] > 1 ? ` (counts ${WEIGHTS[i]} times)` : "";
    return [`${part.counts[i]} in ${name}${weight}`];
  });
  const how = {
    exact: "",
    phrase: part.matched.length > 1 ? "Words side by side. " : "",
    prefix: `Starts with “${part.clause}”, so worth ${percent(part.boost)}. `,
    typo: `You typed “${part.clause}”, so worth ${percent(part.boost)}. `,
  }[part.how];
  return `${how}${places.join(", ")}. Found in ${part.documentFrequency} of ${engine.index.documents.length} sections.`;
}

const percent = (value: number) => `${Math.round(value * 100)}%`;

function setQuery(query: string): void {
  input.value = query;
  limit = PAGE;
  search();
}

async function load(path: string): Promise<Uint8Array> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

async function start(): Promise<void> {
  engine = new Engine(new Index(await load("./data/index.sift"), await load("./data/docs.json")));
  for (const example of EXAMPLES) {
    const button = make("button", "", example) as HTMLButtonElement;
    button.type = "button";
    button.addEventListener("click", () => setQuery(example));
    examples.append(button);
  }
  input.disabled = false;
  input.addEventListener("input", () => setQuery(input.value));
  input.form!.addEventListener("submit", (event) => event.preventDefault());
  more.addEventListener("click", () => {
    const shown = list.children.length;
    limit += PAGE;
    search();
    list.children[shown]?.querySelector("a")?.focus(); // the button may be gone
  });
  setQuery(new URLSearchParams(location.search).get("q") ?? "");
  input.focus();
}

start().catch((error: unknown) => {
  console.error(error);
  status.textContent = "The index could not be loaded. Reload the page to try again.";
});
