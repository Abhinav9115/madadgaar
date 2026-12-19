import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUp,
  ArrowUpRight,
  AudioLines,
  BookOpen,
  BookMarked,
  BriefcaseBusiness,
  ChevronRight,
  Check,
  CircleHelp,
  Clock3,
  Copy,
  Database,
  Download,
  FilePenLine,
  FileSearch,
  FileText,
  Fingerprint,
  Gavel,
  Globe2,
  History,
  Landmark,
  LockKeyhole,
  Menu,
  MessageSquare,
  Mic,
  Moon,
  PanelLeft,
  Paperclip,
  PenLine,
  Plus,
  RefreshCw,
  Scale,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  Square,
  Sun,
  Trash2,
  UserRound,
  Wallet,
  X,
  Cpu,
  Ellipsis,
} from "lucide-react";
import {
  chat,
  download,
  request,
  type Info,
  type Pref,
  type Item,
  type Turn,
  type Source,
  type Mode,
} from "./api";
import {
  SourcePanel,
  Language,
  Library,
  Documents,
  Drafts,
  Tools,
  type Props,
  type Page,
} from "./Panels";
import { Voice } from "./Voice";
import { Court } from "./Court";
import "./style.css";
const nav = [
  ["Live voice", AudioLines],
  ["Conversations", History],
  ["Legal library", BookOpen],
  ["Case law", Gavel],
  ["Documents", FileSearch],
  ["Legal drafts", FilePenLine],
  ["Know your rights", ShieldCheck],
  ["Knowledge base", Database],
  ["Model manager", Cpu],
] as const;
const questions = [
  [
    Scale,
    "Fundamental rights",
    "What does Article 14 protect?",
    "अनुच्छेद 14 में क्या है?",
    "Article 14 kya protect karta hai?",
  ],
  [
    ShieldCheck,
    "Police & arrest",
    "Must police tell me why I was arrested?",
    "क्या पुलिस को गिरफ्तारी की वजह बतानी होगी?",
    "Kya police ko arrest ki wajah batani hogi?",
  ],
  [
    ShoppingBag,
    "Consumer rights",
    "What product details can I ask for?",
    "उपभोक्ता को क्या जानकारी मिलनी चाहिए?",
    "Consumer ko product ki kya details milni chahiye?",
  ],
  [
    FileText,
    "Right to information",
    "Do I need a reason to file an RTI?",
    "क्या आरटीआई में कारण बताना ज़रूरी है?",
    "RTI ke liye reason batana zaroori hai?",
  ],
] as const;
export function App({
  initial,
  view = "Chat",
}: {
  initial?: Info;
  view?: Page;
}) {
  const [info, setInfo] = useState<Info | undefined>(initial),
    [page, pageTo] = useState<Page>(view),
    [compact, collapse] = useState(false),
    [drawer, open] = useState(false);
  const [turns, show] = useState<Turn[]>([]),
    [history, list] = useState<Item[]>([]),
    [key, id] = useState(""),
    [title, name] = useState("");
  const [temporary, temp] = useState(false),
    [context, remember] = useState(""),
    [source, inspect] = useState<Source>();
  const [question, write] = useState(""),
    [query, search] = useState(""),
    [busy, setBusy] = useState(false),
    [progress, update] = useState(""),
    [notice, notify] = useState("");
  const [draftQuery, setDraftQuery] = useState(""),
    [filter, setFilter] = useState(false),
    [when, date] = useState(""),
    [region, state] = useState("");
  const area = useRef<HTMLTextAreaElement>(null),
    end = useRef<HTMLDivElement>(null),
    controller = useRef<AbortController | null>(null);
  const refresh = async () => {
    const data = await request<Info>("/system/status");
    setInfo(data);
    list(await request<Item[]>("/conversations"));
  };
  useEffect(() => {
    refresh().catch((e) => notify(e.message));
  }, []);
  useEffect(() => {
    let timer = setTimeout(() => notify(""), 6500);
    return () => clearTimeout(timer);
  }, [notice]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [turns, busy]);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        open(false);
        inspect(undefined);
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  useEffect(() => {
    if (area.current) {
      area.current.style.height = "auto";
      area.current.style.height =
        Math.min(area.current.scrollHeight, 177) + "px";
    }
  }, [question]);
  if (!info)
    return (
      <main className="loading">
        <img width="64" src="/mark.svg" alt="" />
        <h2>Madadgaar</h2>
        {notice || "Connecting to your local assistant…"}
        <p>
          <button className="soft" onClick={() => location.reload()}>
            Retry
          </button>
        </p>
      </main>
    );
  const pref = info.settings,
    hi = pref.language === "hi",
    mix = pref.language === "mix",
    home = page === "Chat" && !turns.length && !busy;
  const save = async (changes: Partial<Pref>) => {
    try {
      const settings = await request<Pref>("/settings", "PATCH", changes);
      setInfo((prev) => (prev ? { ...prev, settings } : prev));
    } catch (e) {
      notify((e as Error).message);
    }
  };
  const go = (p: Page) => {
    if (p !== "Chat" && busy) {
      controller.current?.abort();
      setBusy(false);
    }
    open(false);
    inspect(undefined);
    pageTo(p);
    if (p === "Model manager" || p === "Setup") void refresh();
  };
  const reset = (priv = false) => {
    controller.current?.abort();
    setBusy(false);
    go("Chat");
    id("");
    name("");
    show([]);
    write("");
    remember("");
    temp(priv);
    state("");
    date("");
    setFilter(false);
  };
  async function store(all: Turn[], session = key) {
    if (temporary || !pref.save) return;
    const row = await request<Item>(
      "/conversations" + (session ? "/" + session : ""),
      session ? "PATCH" : "POST",
      {
        title: title || all[0].question.slice(0, 70),
        messages: all.slice(-100),
      },
    );
    id(row.id);
    name(row.title);
    list(await request<Item[]>("/conversations"));
  }
  async function send(q: string, redo = false) {
    if (!q.trim() || busy) return;
    const previous = redo ? turns.slice(0, -1) : turns;
    const c = new AbortController();
    controller.current = c;
    go("Chat");
    setBusy(true);
    update("");
    write("");
    setDraftQuery(q);
    try {
      const ans = await chat(
        {
          question: q.trim(),
          mode: pref.mode,
          language: pref.language,
          context,
          when: when || null,
          state: region,
        },
        (s) => update((v) => v + " " + s),
        c.signal,
      );
      if (c.signal.aborted) return;
      const all = [...previous, { question: q, answer: ans }];
      show(all);
      remember(ans.citations[0]?.id || "");
      if (ans.citations.length && window.innerWidth > 1130)
        inspect(ans.citations[0]);
      await store(all);
    } catch (e) {
      if (!c.signal.aborted) {
        notify((e as Error).message);
        write(q);
      }
    } finally {
      if (controller.current === c) setBusy(false);
    }
  }
  const load = async (k: string) => {
    controller.current?.abort();
    setBusy(false);
    const data = await request<{ title: string; messages: Turn[] }>(
      "/conversations/" + k,
    );
    go("Chat");
    show(data.messages);
    id(k);
    name(data.title);
    temp(false);
    remember(data.messages.at(-1)?.answer.citations[0]?.id || "");
    write("");
  };
  const remove = async (k: string) => {
    if (!confirm("Delete this conversation?")) return;
    await request("/conversations/" + k, "DELETE");
    if (key === k) reset();
    list(await request<Item[]>("/conversations"));
  };
  const rename = async (i: Item) => {
    const t = prompt("Conversation name", i.title)?.trim().slice(0, 120);
    if (!t) return;
    await request("/conversations/" + i.id, "PATCH", { title: t });
    if (i.id === key) name(t);
    list(await request<Item[]>("/conversations"));
  };
  const props: Props = {
    page,
    info,
    pref,
    save,
    go,
    refresh,
    ask: (q) => {
      go("Chat");
      write(q);
      setTimeout(() => area.current?.focus(), 30);
    },
    inspect,
    notify,
  };
  const voice = () => go("Live voice");
  const composer = (
    <>
      <div className="composer">
        <textarea
          ref={area}
          value={question}
          dir="auto"
          onChange={(e) => write(e.target.value)}
          rows={home ? 2 : 1}
          maxLength={2000}
          placeholder={
            hi
              ? "कानून से जुड़ा सवाल पूछें…"
              : mix
                ? "Apna legal sawaal yahan likhein…"
                : "Ask a question about Indian law…"
          }
          aria-label="Legal question"
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void send(question);
            }
          }}
        />
        {filter && (
          <div className="flex filters">
            <input
              type="date"
              aria-label="Incident date"
              value={when}
              onChange={(e) => date(e.target.value)}
            />
            <input
              aria-label="State or Union Territory"
              placeholder="State or UT"
              value={region}
              onChange={(e) => state(e.target.value)}
            />
            <button
              onClick={() => {
                state("");
                date("");
                setFilter(false);
              }}
            >
              Clear
            </button>
          </div>
        )}
        <div className="flex between">
          <div className="flex">
            <button
              className="icon"
              onClick={() => go("Documents")}
              aria-label="Review document"
              title="Review a private document"
            >
              <Paperclip />
            </button>
            <button className="context" onClick={() => setFilter(!filter)}>
              <Landmark /> {region || "India"}
              {when ? " · " + when : ""}
            </button>
          </div>
          <div className="flex">
            <button className="voicebtn" onClick={voice}>
              <AudioLines />
              {hi ? "बात करें" : "Live voice"}
            </button>
            <button
              aria-label={busy ? "Stop" : "Send question"}
              className="send"
              disabled={!question.trim() && !busy}
              onClick={() =>
                busy ? controller.current?.abort() : void send(question)
              }
            >
              {busy ? <Square /> : <ArrowUp />}
            </button>
          </div>
        </div>
      </div>
      <div className="disclosure">
        <LockKeyhole />
        {hi
          ? "इस डिवाइस पर निजी प्रोसेसिंग · कानूनी सलाह नहीं"
          : "Processed on this device · Legal information only"}
      </div>
    </>
  );
  return (
    <div
      className={
        "app " +
        (pref.dark ? "dark " : "") +
        (drawer ? "open " : "") +
        (compact ? "compact " : "") +
        (source ? "withsource" : "")
      }
    >
      {drawer && (
        <button
          aria-label="Close menu"
          className="shade"
          onClick={() => open(false)}
        />
      )}
      <aside className="rail">
        <button className="brand" onClick={() => go("Chat")}>
          <img src="/mark.svg" alt="" />
          <span>
            Madadgaar<small>मददगार</small>
          </span>
        </button>
        <button className="new" onClick={() => reset()}>
          <Plus />
          {hi ? "नई बातचीत" : "New chat"}
        </button>
        <nav>
          {nav.map(([n, I], i) => (
            <React.Fragment key={n}>
              {(i === 2 || i === 7) && (
                <div className="label">{i === 2 ? "Workspace" : "System"}</div>
              )}
              <button
                className={page === n ? "selected" : ""}
                onClick={() => go(n)}
              >
                <I />
                {hi
                  ? [
                      "आवाज़",
                      "बातचीत",
                      "कानूनी संग्रह",
                      "न्यायिक फैसले",
                      "दस्तावेज़",
                      "मसौदे",
                      "अपने अधिकार जानें",
                      "ज्ञान भंडार",
                      "मॉडल",
                    ][i]
                  : n}
              </button>
            </React.Fragment>
          ))}
          {!!history.length && (
            <>
              <div className="label">Recent</div>
              {history.slice(0, 4).map((i) => (
                <button
                  key={i.id}
                  className="recent"
                  onClick={() => load(i.id)}
                >
                  <MessageSquare />
                  <span>{i.title}</span>
                </button>
              ))}
            </>
          )}
        </nav>
        <div className="footnav">
          {!pref.setup && (
            <button onClick={() => go("Setup")} className="quick">
              <Settings />
              <span>Set up Madadgaar</span>
              <ChevronRight />
            </button>
          )}
          <button onClick={() => go("Privacy centre")}>
            <Fingerprint />
            Privacy centre
          </button>
          <button onClick={() => go("Settings")}>
            <Settings />
            Settings
          </button>
        </div>
      </aside>
      <section className="center">
        <header>
          <div className="flex">
            <button
              className="desktop icon"
              aria-label="Toggle sidebar"
              onClick={() => collapse(!compact)}
            >
              <PanelLeft />
            </button>
            <button
              className="mobile icon"
              aria-label="Navigation menu"
              onClick={() => open(true)}
            >
              <Menu />
            </button>
            {page === "Chat" ? (
              <div className="mode">
                <select
                  aria-label="Assistant mode"
                  value={pref.mode}
                  onChange={(e) => save({ mode: e.target.value as Mode })}
                >
                  <option value="citizen">
                    {hi ? "नागरिक" : "Citizen mode"}
                  </option>
                  <option value="research">Research mode</option>
                  <option value="professional">Professional mode</option>
                </select>
              </div>
            ) : (
              <b>{page}</b>
            )}
          </div>
          <div className="flex topactions">
            {page === "Chat" && (
              <button
                className={"icon " + (temporary || !pref.save ? "active" : "")}
                aria-label="Temporary chat"
                title="Start a temporary chat"
                onClick={() => reset(!temporary)}
              >
                <Clock3 />
              </button>
            )}
            <div className="locale">
              <Globe2 />
              <Language pref={pref} save={save} />
            </div>
            <button
              className="icon"
              aria-label="Switch theme"
              onClick={() => save({ dark: !pref.dark })}
            >
              {pref.dark ? <Sun /> : <Moon />}
            </button>
          </div>
        </header>
        {page === "Chat" ? (
          home ? (
            <div className="welcome scroll">
              <div className="welcomeBody">
                <Court />
                <div className="eyebrow">
                  <span />
                  {temporary || !pref.save
                    ? "Temporary session"
                    : hi
                      ? "आपका निजी एआई कानूनी सहायक"
                      : "Private AI legal assistant"}
                  <span />
                </div>
                <h1>
                  {hi ? (
                    "मैं आपकी क्या मदद करूँ?"
                  ) : mix ? (
                    "Main aapki kya madad karun?"
                  ) : (
                    <>
                      How can I <em>help you</em> today?
                    </>
                  )}
                </h1>
                <p className="intro">
                  {hi
                    ? "अपने अधिकार जानें और भारतीय कानून को आसान भाषा में समझें।"
                    : mix
                      ? "Apne rights aur Indian law ko aasaan bhasha mein samjhein."
                      : "Understand your rights and explore Indian law in your own language."}
                </p>
                {composer}
                <div className="suggesthead">
                  {hi ? "यहाँ से शुरू करें" : "Try asking"}
                </div>
                <div className="prompts">
                  {questions.map(([I, topic, q, h, m], i) => (
                    <button
                      className={"prompt p" + i}
                      key={q}
                      onClick={() => send(hi ? h : mix ? m : q)}
                    >
                      <span className="thumb">
                        <I />
                      </span>
                      <span>
                        <b>{topic}</b>
                        <small>{hi ? h : mix ? m : q}</small>
                      </span>
                      <ArrowUpRight />
                    </button>
                  ))}
                </div>
                <button
                  className="coverage"
                  onClick={() => go("Knowledge base")}
                >
                  <BookOpen /> {info.knowledge.total} passages ·{" "}
                  {info.knowledge.titles.length} legal texts <ChevronRight />
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="thread scroll">
                <div className="threadInner">
                  <div className="flex between chatTools">
                    <small>
                      {temporary || !pref.save ? "Temporary chat" : title}
                    </small>
                    <div className="flex">
                      {turns.length > 0 && (
                        <button
                          aria-label="Export this chat"
                          onClick={() =>
                            download(
                              "madadgaar-chat.json",
                              JSON.stringify(turns, null, 2),
                            )
                          }
                        >
                          <Download />
                        </button>
                      )}
                      <button className="soft" onClick={() => reset()}>
                        <Plus />
                        New chat
                      </button>
                    </div>
                  </div>
                  {turns.map((t, i) => (
                    <article key={i}>
                      <div className="bubble" dir="auto">
                        {t.question}
                      </div>
                      <div className="assistant">
                        <img src="/mark.svg" alt="" />
                        <b>Madadgaar</b>
                        <small>{t.answer.engine}</small>
                      </div>
                      <p className="answer" dir="auto">
                        {t.answer.text}
                      </p>
                      {t.answer.citations.map((s) => (
                        <button
                          key={s.id}
                          className="cite"
                          onClick={() => inspect(s)}
                        >
                          <BookOpen />
                          <span>
                            {s.ref} · {s.title}
                          </span>
                          <ChevronRight />
                        </button>
                      ))}
                      <p className="small">{t.answer.notice}</p>
                      <div className="flex">
                        <button
                          className="link"
                          onClick={async () => {
                            await navigator.clipboard.writeText(t.answer.text);
                            notify("Copied answer");
                          }}
                        >
                          <Copy />
                          Copy
                        </button>
                        {i === turns.length - 1 && (
                          <button
                            className="link"
                            disabled={busy}
                            onClick={() => send(t.question, true)}
                          >
                            <RefreshCw />
                            Regenerate
                          </button>
                        )}
                      </div>
                    </article>
                  ))}
                  {busy && (
                    <>
                      <div className="bubble">{draftQuery}</div>
                      <p role="status">
                        {progress || "Checking local sources and model…"}
                      </p>
                    </>
                  )}
                  <div ref={end} />
                </div>
              </div>
              <div className="bottom">{composer}</div>
            </>
          )
        ) : (
          <div className="scroll">
            <div className="page">
              {page === "Live voice" ? (
                <Voice
                  info={info}
                  pref={pref}
                  context={context}
                  back={() => go("Chat")}
                  inspect={inspect}
                  complete={(t) => {
                    remember(t.answer.citations[0]?.id || "");
                    if (pref.keep_voice) {
                      const all = [...turns, t];
                      show(all);
                      void store(all);
                    }
                  }}
                />
              ) : (
                <>
                  <div className="eyebrow">Madadgaar · Local workspace</div>
                  <h1>{page}</h1>
                  {page === "Conversations" ? (
                    <>
                      <div className="search">
                        <Search />
                        <input
                          value={query}
                          placeholder="Find a chat by name"
                          onChange={(e) => search(e.target.value)}
                        />
                      </div>
                      {!history.length && <p>No saved conversations yet.</p>}
                      {history
                        .filter((i) =>
                          i.title.toLowerCase().includes(query.toLowerCase()),
                        )
                        .map((i) => (
                          <div className="row" key={i.id}>
                            <button onClick={() => load(i.id)}>
                              {i.title}
                            </button>
                            <div className="flex">
                              <button
                                aria-label="Rename conversation"
                                onClick={() => rename(i)}
                              >
                                <PenLine />
                              </button>
                              <button
                                aria-label="Delete conversation"
                                onClick={() => remove(i.id)}
                              >
                                <Trash2 />
                              </button>
                            </div>
                          </div>
                        ))}
                    </>
                  ) : page === "Documents" ? (
                    <Documents {...props} />
                  ) : page === "Legal drafts" ? (
                    <Drafts />
                  ) : [
                      "Model manager",
                      "Settings",
                      "Privacy centre",
                      "Setup",
                    ].includes(page) ? (
                    <Tools key={page} {...props} />
                  ) : (
                    <Library key={page} {...props} />
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </section>
      {source && (
        <>
          <button
            className="sourceShade"
            aria-label="Dismiss source"
            onClick={() => inspect(undefined)}
          />
          <SourcePanel
            s={source}
            close={() => inspect(undefined)}
            ask={props.ask}
            pref={pref}
            save={save}
          />
        </>
      )}
      {notice && (
        <div className="toast" role="alert">
          {notice}
          <button onClick={() => notify("")}>
            <X />
          </button>
        </div>
      )}
    </div>
  );
}
if (typeof document !== "undefined")
  createRoot(document.getElementById("root")!).render(<App />);
