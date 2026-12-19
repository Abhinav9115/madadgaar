import React, { useState, useEffect } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Bookmark,
  BookOpen,
  Check,
  ChevronRight,
  Download,
  FileText,
  LockKeyhole,
  Mic,
  Search,
  ShieldCheck,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import {
  download,
  request,
  languages,
  type Pref,
  type Info,
  type Source,
  type Item,
  type Lang,
} from "./api";
export type Page =
  | "Chat"
  | "Live voice"
  | "Conversations"
  | "Legal library"
  | "Case law"
  | "Documents"
  | "Legal drafts"
  | "Know your rights"
  | "Knowledge base"
  | "Model manager"
  | "Privacy centre"
  | "Settings"
  | "Setup";
export type Props = {
  page: Page;
  info: Info;
  pref: Pref;
  save: (p: Partial<Pref>) => Promise<void>;
  go: (p: Page) => void;
  ask: (q: string) => void;
  inspect: (s: Source) => void;
  refresh: () => Promise<void>;
  notify: (s: string) => void;
};
export function Language({ pref, save }: { pref: Pref; save: Props["save"] }) {
  return (
    <select
      aria-label="Language"
      value={pref.language}
      onChange={(e) => save({ language: e.target.value as Lang })}
    >
      {Object.entries(languages).map(([k, n]) => (
        <option key={k} value={k}>
          {n}
        </option>
      ))}
    </select>
  );
}
export function SourcePanel({
  s,
  close,
  ask,
  pref,
  save,
}: {
  s: Source;
  close: () => void;
  ask: Props["ask"];
  pref: Pref;
  save: Props["save"];
}) {
  const marked = pref.bookmarks.includes(s.id);
  const toggle = () =>
    save({
      bookmarks: marked
        ? pref.bookmarks.filter((k) => k !== s.id)
        : [...pref.bookmarks, s.id],
    });
  return (
    <aside className="sources">
      <div className="flex between">
        <span className="eyebrow">Source details</span>
        <button aria-label="Close source" onClick={close}>
          <X />
        </button>
      </div>
      <p className="tag">{s.kind}</p>
      <h2>{s.ref}</h2>
      <b>{s.title}</b>
      <h4>{s.reviewed ? "Original excerpt" : "Imported text · unreviewed"}</h4>
      <blockquote>{s.quote}</blockquote>
      <dl>
        {Object.entries({
          Page: s.page,
          Jurisdiction: s.jurisdiction,
          Court: s.court,
          Decision: s.decision_date,
          Retrieved: s.retrieved,
          Version: s.version,
          "Effective from": s.effective_from || "Unverified",
          "Current status": s.status,
        }).map(([k, v]) =>
          v ? (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ) : null,
        )}
      </dl>
      <p className="small">
        The excerpt is stored locally. Opening the original requires internet
        access and contacts the source website.
      </p>
      {/^https:\/\/(?:[a-zA-Z0-9-]+\.)+(?:gov|nic)\.in\//.test(s.url) && (
        <a
          className="link"
          target="_blank"
          rel="noopener noreferrer"
          href={s.url}
        >
          Open official source <ArrowUpRight />
        </a>
      )}
      <p>
        <button className="soft" onClick={toggle}>
          <Bookmark fill={marked ? "currentColor" : "none"} />
          {marked ? "Saved" : "Bookmark"}
        </button>
      </p>
      {s.reviewed && (
        <button
          className="primary"
          onClick={() => ask("Explain " + s.ref + " of the " + s.title)}
        >
          <BookOpen />
          Ask about this
        </button>
      )}
    </aside>
  );
}
export function Library(p: Props) {
  const cases = p.page === "Case law",
    guide = p.page === "Know your rights",
    coverage = p.page === "Knowledge base";
  const [q, query] = useState(""),
    [kind, filter] = useState(""),
    [date, when] = useState(""),
    [state, setState] = useState(""),
    [saved, bookmarks] = useState(false),
    [rows, set] = useState<Source[]>([]);
  useEffect(() => {
    let live = true;
    const params = new URLSearchParams({
      q,
      ...(date ? { when: date } : {}),
      ...(cases ? { court: state } : { state, kind }),
    });
    const timer = setTimeout(
      () =>
        request<Source[]>(
          (cases ? "/legal/judgments?" : "/legal/search?") + params,
        )
          .then((list) => {
            if (live) set(list);
          })
          .catch((e) => p.notify(e.message)),
      120,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [q, kind, state, date, cases]);
  const visible = rows.filter(
    (s) =>
      (!saved || p.pref.bookmarks.includes(s.id)) && (!guide || s.reviewed),
  );
  if (coverage)
    return (
      <>
        <div className="grid">
          {[
            [p.info.knowledge.total, "Indexed passages"],
            [p.info.knowledge.titles.length, "Legal texts"],
            [p.info.knowledge.starter, "Curated extracts"],
          ].map(([n, t]) => (
            <div className="box" key={t}>
              <h2>{n}</h2>
              {t}
            </div>
          ))}
        </div>
        <h3>Local coverage</h3>
        {p.info.knowledge.titles.map(([name, kind, n]) => (
          <div className="row" key={name}>
            <span>
              {name}
              <small>{kind}</small>
            </span>
            <b>{n}</b>
          </div>
        ))}
        <p>
          Only the listed passages are indexed. No automatic legal updates run
          here. Full Acts, State laws, dates, amendments and case treatment need
          independent verification.
        </p>
        <p>
          Use the separate public import command in the installation guide.
          Imported passages are searchable and excluded from generated
          explanations.
        </p>
        <button className="primary" onClick={() => p.go("Legal library")}>
          Browse sources <ArrowRight />
        </button>
      </>
    );
  return (
    <>
      <p>
        {guide
          ? "Choose a topic to read a short explanation and inspect its source."
          : cases
            ? "Find an imported judgment by title, citation or text. Precedent status is unverified."
            : "Search the material installed on this device. Date filters exclude sources without a verified start date."}
      </p>
      <div className="search">
        <Search />
        <input
          aria-label="Search sources"
          type="search"
          placeholder={
            cases
              ? "Case name or citation"
              : "Search by topic, Act or provision"
          }
          value={q}
          onChange={(e) => query(e.target.value)}
        />
      </div>
      {!guide && (
        <div className="flex filters">
          {!cases && (
            <select
              aria-label="Document type"
              value={kind}
              onChange={(e) => filter(e.target.value)}
            >
              <option value="">All sources</option>
              {[...new Set(p.info.knowledge.titles.map((t) => t[1]))].map(
                (k) => (
                  <option key={k}>{k}</option>
                ),
              )}
            </select>
          )}
          <input
            type="date"
            aria-label={cases ? "Decision date" : "Effective date"}
            value={date}
            onChange={(e) => when(e.target.value)}
          />
          <input
            placeholder={cases ? "Court" : "State or UT"}
            value={state}
            onChange={(e) => setState(e.target.value)}
          />
          <button
            className={saved ? "primary" : "soft"}
            onClick={() => bookmarks(!saved)}
          >
            <Bookmark />
            Saved
          </button>
        </div>
      )}
      {visible.length === 0 && (
        <div className="box">
          {cases
            ? "No matching judgments are indexed. Import public judgments to search this collection."
            : "No matching passages. Try clearing a filter or opening Knowledge base."}
        </div>
      )}
      {visible.map((s) =>
        guide ? (
          <div key={s.id} className="box">
            <h3>{s.topic}</h3>
            <p>{s[p.pref.language === "auto" ? "en" : p.pref.language]}</p>
            <button className="link" onClick={() => p.inspect(s)}>
              {s.ref} · {s.title}
              <ChevronRight />
            </button>
          </div>
        ) : (
          <button key={s.id} className="row" onClick={() => p.inspect(s)}>
            <span>
              <small>{s.title}</small>
              <strong>
                {s.ref} · {s.topic || s.court || s.kind}
              </strong>
              <small>
                {s.quote.slice(0, 145)}
                {s.quote.length > 145 ? "…" : ""}
              </small>
            </span>
            <ChevronRight />
          </button>
        ),
      )}
    </>
  );
}
type Review = {
  title: string;
  characters: number;
  sections: Record<string, string[]>;
};
export function Documents(p: Props) {
  const [docs, list] = useState<Item[]>([]),
    [id, select] = useState(""),
    [review, set] = useState<Review>(),
    [q, query] = useState(""),
    [busy, start] = useState(false);
  const refresh = () => request<Item[]>("/documents").then(list);
  useEffect(() => {
    void refresh();
  }, []);
  async function analyse(key: string, query = "") {
    select(key);
    set(
      await request<Review>("/documents/analyse", "POST", { id: key, query }),
    );
  }
  async function upload(file: File) {
    if (file.size > 6 * 1024 * 1024)
      return p.notify("Choose a file under 6 MiB.");
    const data = new FormData();
    data.append("file", file);
    start(true);
    try {
      const doc = await request<Item>("/documents/upload", "POST", data);
      await refresh();
      query("");
      await analyse(doc.id);
    } catch (e) {
      p.notify((e as Error).message);
    } finally {
      start(false);
    }
  }
  return (
    <>
      <p>
        Find dates, obligations and important clauses. Extracted text stays in
        your private storage until you delete it. It never enters the legal
        library.
      </p>
      <label className="drop">
        <UploadCloud size={30} />
        {busy ? "Reading locally…" : "Choose a document"}
        <small>PDF with text, DOCX or TXT · 6 MiB maximum</small>
        <input
          disabled={busy}
          type="file"
          accept=".pdf,.docx,.txt"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void upload(f);
            e.target.value = "";
          }}
        />
      </label>
      {docs.map((d) => (
        <div className="row" key={d.id}>
          <button
            onClick={() => {
              query("");
              void analyse(d.id);
            }}
          >
            <FileText />
            {d.title}
          </button>
          <button
            aria-label="Delete document"
            onClick={async () => {
              if (!confirm("Delete the stored text of this file?")) return;
              await request("/documents/" + d.id, "DELETE");
              if (d.id === id) set(undefined);
              await refresh();
            }}
          >
            <Trash2 />
          </button>
        </div>
      ))}
      {review && (
        <div className="box">
          <h3>{review.title}</h3>
          <p className="small">
            {review.characters.toLocaleString()} characters · Automatic excerpt
            matching can miss clauses. Review the original.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void analyse(id, q);
            }}
            className="search"
          >
            <Search />
            <input
              placeholder="Find clauses, or clear to see highlights"
              value={q}
              onChange={(e) => query(e.target.value)}
            />
            <button>Find</button>
          </form>
          {Object.entries(review.sections).map(([heading, items]) => (
            <div key={heading}>
              <h4>{heading}</h4>
              {items.length ? (
                items.map((s, i) => <blockquote key={i}>{s}</blockquote>)
              ) : (
                <p>No matching excerpt.</p>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  );
}
const templates = [
  [
    "RTI application",
    "Public Information Officer",
    "Request for information",
    "Please provide copies of the following records for [date range].\n\n1. [Record and department]\n2. [Record and department]\n\nI prefer to receive the records by [method]. Please let me know about any applicable fees.",
  ],
  [
    "Consumer complaint",
    "Customer Grievance Officer",
    "Issue with [product or service]",
    "On [date], I purchased [item], order [number]. I experienced [problem]. I contacted [person or team] on [date].\n\nI request [resolution]. I have attached [supporting documents].",
  ],
  [
    "Police complaint",
    "Station House Officer",
    "Report of [incident]",
    "On [date and time] at [place], I observed [facts in chronological order]. Available evidence includes [details].\n\nPlease acknowledge this report and take appropriate action.",
  ],
  [
    "Rental communication",
    "[Owner or tenant]",
    "Regarding [rental address]",
    "I am writing about [issue] under the agreement dated [date]. The relevant clause states [quote]. Please confirm [requested action] by [date].",
  ],
  [
    "Workplace complaint",
    "Human Resources",
    "Workplace concern",
    "On [date], [events]. The impact was [details]. My earlier attempts to resolve this were [steps]. I request [specific action].",
  ],
  [
    "Grievance letter",
    "Grievance Officer",
    "Request for resolution",
    "My earlier request dated [date] remains unresolved. The reference is [number]. Please review [issue] and provide a written response.",
  ],
  [
    "Representation",
    "[Responsible authority]",
    "Representation regarding [matter]",
    "I submit the following facts for your consideration.\n\n[Chronology]\n\n[Supporting documents]\n\nI respectfully request [outcome].",
  ],
];
function draft(i: number) {
  const [, to, subject, body] = templates[i];
  return (
    "Date  [date]\nTo  " +
    to +
    "\n[Address]\n\nSubject  " +
    subject +
    "\n\nDear Sir or Madam,\n\n" +
    body +
    "\n\nSincerely,\n[Name and contact details]"
  );
}
export function Drafts() {
  const [i, choose] = useState(0),
    [v, edit] = useState(draft(0));
  return (
    <>
      <p>
        Editable templates. Replace the bracketed fields and check requirements
        with a qualified professional before sending. Download to keep your
        edits.
      </p>
      <select
        value={i}
        onChange={(e) => {
          if (v !== draft(i) && !confirm("Replace your current draft?")) return;
          choose(+e.target.value);
          edit(draft(+e.target.value));
        }}
      >
        {templates.map(([s], i) => (
          <option key={i} value={i}>
            {s}
          </option>
        ))}
      </select>
      <textarea
        aria-label="Editable draft"
        className="draft"
        value={v}
        onChange={(e) => edit(e.target.value)}
      />
      <button
        className="primary"
        onClick={() => download(templates[i][0] + ".txt", v)}
      >
        <Download />
        Download draft
      </button>
    </>
  );
}
export function Tools(p: Props) {
  const {
    hardware: h,
    voice: v,
    models: m,
    knowledge: k,
    diagnostics: diag,
  } = p.info;
  const [stats, update] = useState<{
    chats: number;
    documents: number;
    storage: number;
    sessions: number;
  }>();
  const [test, report] = useState(""),
    [step, next] = useState(0);
  const [tested, setTest] = useState(false);
  useEffect(() => {
    void request<NonNullable<typeof stats>>("/privacy/status").then(update);
  }, []);
  async function checkMic() {
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      report(stream.getAudioTracks()[0].label + " · permission granted");
    } catch {
      report("Microphone access unavailable. Check permissions.");
    } finally {
      stream?.getTracks().forEach((t) => t.stop());
    }
  }
  const devices = (
    <div className="box">
      <h3>{h.profile} profile</h3>
      <p>
        {h.system} · {h.arch} · {h.cores} logical cores
        <br />
        {h.available} GB available of {h.total} GB RAM · {h.free} GB disk free
        <br />
        {h.gpu.join(", ") || "GPU not detected"} · GPU memory unverified
      </p>
      <small>Estimated from available RAM. CPU inference is the default.</small>
    </div>
  );
  const selector = (
    <div className="box">
      <label>
        Local language model
        <select
          value={p.pref.model}
          onChange={(e) => p.save({ model: e.target.value })}
        >
          <option value="auto">Auto · first local model</option>
          <option value="lookup">Source lookup only</option>
          {m.options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.id} {o.size && " · " + o.size + " GB"}
            </option>
          ))}
        </select>
      </label>
      <p>
        {m.options.length
          ? "Models load on demand. The assistant chooses from sourced explanations."
          : "No compatible local LLM found. Source lookup remains available."}
      </p>
      <small>
        {m.error || m.active || "No model currently loaded by the app."}
      </small>
      <button
        className="link"
        onClick={async () => {
          await request("/models/unload", "POST");
          await p.refresh();
        }}
      >
        Unload managed model
      </button>
    </div>
  );
  const audio = (
    <div className="box">
      <h3>Local audio</h3>
      <p>
        {v.backend} · {v.asr.join(", ") || "No checkpoint"}
        <br />
        {v.voices.map((s) => s.name).join(", ") || "No voice found"}
      </p>
      <p>
        Choose a voice and devices in Live voice.{" "}
        {v.voices.some((x) => x.lang === "hi")
          ? ""
          : "Hindi speech output needs a Hindi voice."}
      </p>
      <button className="soft" onClick={checkMic}>
        <Mic />
        Check microphone permission
      </button>
      <p>{test}</p>
    </div>
  );
  const privacy = (
    <div className="box">
      {(["save", "keep_voice", "dark"] as const).map((key, i) => (
        <label className="row" key={key}>
          {
            [
              "Keep chat history on this device",
              "Include completed voice turns in chat",
              "Dark theme",
            ][i]
          }
          <input
            type="checkbox"
            checked={p.pref[key]}
            onChange={() => p.save({ [key]: !p.pref[key] })}
          />
        </label>
      ))}
      <p className="small">
        No audio recordings. Temporary chats stay in this tab. Deleting a chat
        does not delete separate uploads or exports.
      </p>
    </div>
  );
  const lang = (
    <div className="box">
      <label>
        Answer language
        <Language pref={p.pref} save={p.save} />
      </label>
      <p>
        English, Hindi and Hinglish explanations. Original extracts remain in
        English. Other languages and code-mixed voice quality have not been
        validated.
      </p>
    </div>
  );
  const install = (
    <div className="box">
      <h3>Install offline models</h3>
      <p>
        For a managed model, install llama-server and place a compatible text
        GGUF in models/llm. You can also opt into a local-only Ollama service.
        Place a complete faster-whisper checkpoint in models/asr/tiny or
        models/asr/base.
      </p>
      <p>
        Installation is separate from private chat. See the setup guide for
        explicit downloads and isolation. No automatic downloads.
      </p>
      <button className="soft" onClick={() => p.refresh()}>
        Refresh inventory
      </button>
    </div>
  );
  const verify = (
    <div className="box">
      <h3>{k.total} indexed passages</h3>
      <p>
        The starter collection installs on first launch. Coverage is limited to
        the entries in Knowledge base.
      </p>
      <button
        className="soft"
        onClick={async () => {
          await p.refresh();
          const list = await request<Source[]>("/legal/search?q=Article%2014");
          setTest(!!list.length);
        }}
      >
        Check local index
      </button>
      {tested && (
        <p>
          <Check /> Article 14 available locally. For an offline inference test,
          disconnect networking and use the verification command in the guide.
        </p>
      )}
    </div>
  );
  if (p.page === "Setup") {
    const pages = [devices, selector, install, audio, lang, privacy, verify];
    return (
      <>
        <p>
          Step {step + 1} of {pages.length}
        </p>
        <progress value={step + 1} max={pages.length} />
        {pages[step]}
        <div className="flex between">
          <button
            disabled={!step}
            className="soft"
            onClick={() => next(step - 1)}
          >
            Back
          </button>
          <button
            className="primary"
            onClick={async () => {
              if (step + 1 < pages.length) next(step + 1);
              else {
                await p.save({ setup: true });
                p.go("Chat");
              }
            }}
          >
            {step === pages.length - 1 ? "Finish" : "Continue"}
            <ArrowRight />
          </button>
        </div>
      </>
    );
  }
  if (p.page === "Privacy centre")
    return (
      <>
        <p>
          <ShieldCheck /> Private requests stay on this computer. Your
          conversation database is unencrypted. Protect the device and backups
          from other people and software.
        </p>
        {stats && (
          <div className="box">
            {stats.chats} saved chats · {stats.documents} documents ·{" "}
            {(stats.storage / 1024).toFixed(1)} KiB database · {stats.sessions}{" "}
            live calls
          </div>
        )}
        {privacy}
        <div className="flex">
          <button
            className="soft"
            onClick={async () =>
              download(
                "madadgaar-private.json",
                JSON.stringify(await request("/privacy/export"), null, 2),
              )
            }
          >
            <Download />
            Export private data
          </button>
          <button
            className="danger"
            onClick={async () => {
              if (
                confirm(
                  "Permanently delete all saved chats, extracted documents and preferences?",
                )
              ) {
                await request("/privacy/data", "DELETE");
                location.reload();
              }
            }}
          >
            <Trash2 />
            Erase private data
          </button>
        </div>
        <p className="small">
          <LockKeyhole /> No built-in tracking. This page cannot audit other
          processes, system connections or backups.
        </p>
      </>
    );
  if (p.page === "Settings")
    return (
      <>
        {lang}
        {privacy}
        <button className="soft" onClick={() => p.go("Setup")}>
          Run setup again
        </button>
      </>
    );
  return (
    <>
      {devices}
      {selector}
      {audio}
      {install}
      <h3>Session measurements</h3>
      {Object.entries(diag).map(([k, v]) => (
        <p key={k}>
          {k} · {v.n} samples · p50 {v.p50} ms · p95 {v.p95} ms
        </p>
      ))}
      <small>
        In-memory measurements only. First audio ends at synthesized samples.
        Interruption measures the browser stop command, excluding speech
        detection and device latency.
      </small>
    </>
  );
}
