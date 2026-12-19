export type Mode = "citizen" | "research" | "professional";
export type Lang = "auto" | "hi" | "en" | "mix";
export type Item = { id: string; title: string; updated: number };
export type Source = {
  id: string;
  topic: string;
  title: string;
  ref: string;
  quote: string;
  version: string;
  url: string;
  page: number;
  reviewed: boolean;
  jurisdiction: string;
  kind: string;
  retrieved: string;
  hash: string;
  status: string;
  decision_date?: string;
  court?: string;
  effective_from?: string;
  en?: string;
  hi?: string;
  mix?: string;
};
export type Answer = {
  text: string;
  spoken: string;
  language: Lang;
  engine: string;
  citations: Source[];
  notice: string;
};
export type Turn = {
  question: string;
  answer: Answer;
  voice?: boolean;
  delivered?: boolean;
};
export type Pref = {
  language: Lang;
  mode: Mode;
  model: string;
  save: boolean;
  keep_voice: boolean;
  dark: boolean;
  setup: boolean;
  bookmarks: string[];
};
export type Info = {
  hardware: {
    system: string;
    arch: string;
    cores: number;
    total: number;
    available: number;
    free: number;
    gpu: string[];
    profile: string;
  };
  voice: {
    voices: { id: string; name: string; lang: string }[];
    asr: string[];
    backend: string;
  };
  models: {
    options: { id: string; size: number | null }[];
    active: string;
    error: string;
  };
  settings: Pref;
  knowledge: {
    total: number;
    starter: number;
    titles: [string, string, number][];
  };
  diagnostics: Record<string, { n: number; p50: number; p95: number }>;
};
export const base = "/api/v1";
export async function request<T>(
  path: string,
  method = "GET",
  value?: unknown,
): Promise<T> {
  const form = value instanceof FormData;
  const res = await fetch(base + path, {
    method,
    headers: {
      "X-Madadgaar": "1",
      ...(form ? {} : { "Content-Type": "application/json" }),
    },
    body: form ? value : JSON.stringify(value),
  });
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    throw new Error(
      typeof e.detail === "string"
        ? e.detail
        : "Could not complete the local request.",
    );
  }
  return res.json();
}
export async function chat(
  data: unknown,
  onText: (s: string) => void,
  signal: AbortSignal,
): Promise<Answer> {
  const response = await fetch(base + "/chat/stream", {
    method: "POST",
    headers: { "X-Madadgaar": "1", "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal,
  });
  if (!response.ok || !response.body)
    throw new Error("Local assistant is unavailable.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    pending += value;
    const lines = pending.split("\n");
    pending = lines.pop()!;
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.event === "text") onText(event.delta);
      if (event.event === "done") return event.result;
    }
  }
  throw new Error("Response interrupted.");
}
export function download(title: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([content], { type: "text/plain;charset=utf-8" }),
  );
  a.download = title;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
export const languages: Record<Lang, string> = {
  auto: "Automatic",
  en: "English",
  hi: "हिन्दी",
  mix: "Hinglish",
};
