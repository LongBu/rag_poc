import {useEffect, useRef, useState, type FormEvent} from "react";
import type {User, UserManager} from "oidc-client-ts";
import {query, validPrompt, type Config, type Exchange, type Usage, type Source} from "./data";
import {signOut, validUser} from "./auth";
import {HistoryCleared, HistoryStore} from "./history";

export function App({config, auth, initialUser, initialNotice}: {config: Config; auth: UserManager; initialUser: User | null; initialNotice: string}) {
  const [user, setUser] = useState(() => validUser(initialUser, config) ? initialUser : null);
  const [messages, setMessages] = useState<Exchange[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [restoring, setRestoring] = useState(() => validUser(initialUser, config));
  const [notice, setNotice] = useState(initialNotice);
  const [usage, setUsage] = useState<Usage | null>(null);
  const generation = useRef(0);
  const inFlight = useRef(false);
  const store = useRef<HistoryStore | null>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const nearBottom = useRef(true);
  const [sourceText, setSourceText] = useState("");

  useEffect(() => {
    if (user === null) return;
    let active = true;
    const history = new HistoryStore(config.tenantId, config.ownerObjectId);
    function restore(history: HistoryStore, failureNotice: string) {
      const version = generation.current;
      store.current = history;
      setRestoring(true);
      void history.load().then(saved => {
        if (active && version === generation.current) setMessages(saved);
      }).catch(() => {
        if (active && version === generation.current) {
          store.current = null;
          setNotice(failureNotice);
        }
      }).finally(() => {if (active && version === generation.current) setRestoring(false);});
    }
    restore(history, "Saved history could not be restored. Continuing in memory.");
    const removed = (event: StorageEvent) => {
      if (event.key === null || event.key === history.epochKey || (event.key === history.key && event.newValue === null)) {
        generation.current++;
        inFlight.current = false;
        setPending(false);
        setMessages([]);
        setDraft("");
        setUsage(null);
        setSourceText("");
        setNotice("Conversation cleared in another tab.");
        restore(new HistoryStore(config.tenantId, config.ownerObjectId), "Saved history unavailable. Clear Chrome site data if erasure failed.");
      }
    };
    const expired = () => {
      generation.current++;
      inFlight.current = false;
      setPending(false);
      setUsage(null);
        setSourceText("");
      store.current = null;
      setMessages([]);
      setDraft("");
      setUser(null);
      setNotice("Sign in again to continue.");
    };
    window.addEventListener("storage", removed);
    auth.events.addAccessTokenExpired(expired);
    return () => {
      active = false;
      generation.current++;
      window.removeEventListener("storage", removed);
      auth.events.removeAccessTokenExpired(expired);
    };
  }, [user, config, auth]);

  useEffect(() => {
    if (transcript.current && nearBottom.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [messages, pending]);

  async function clear() {
    generation.current++;
    inFlight.current = false;
    setPending(false);
    setRestoring(false);
    setMessages([]);
    setDraft("");
    setUsage(null);
        setSourceText("");
    try {
      await (store.current ?? new HistoryStore(config.tenantId, config.ownerObjectId)).clear();
      setNotice("Conversation cleared.");
      return true;
    } catch {
      store.current = null;
      setNotice("Saved history could not be erased. Clear this site's data in Chrome settings.");
      return false;
    }
  }

  async function logout() {
    const erased = await clear();
    setUser(null);
    if (!erased) window.alert("Saved history could not be erased. Clear this site's data in Chrome settings.");
    try { await signOut(auth); }
    catch { setNotice("Local session ended. Hosted sign-out failed; close this tab or try signing out again."); }
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    if (restoring || inFlight.current || !validPrompt(draft)) return;
    if (!validUser(user, config)) {
      setUser(null);
      setNotice("Sign in again to continue.");
      return;
    }
    inFlight.current = true;
    setPending(true);
    setNotice("");
    const version = generation.current;
    const prompt = draft;
    try {
      const result = await query(config, user.access_token, prompt);
      if (version !== generation.current) return;
      let next = [...messages, {user: prompt, assistant: result.text, timestamp: Date.now(), sources: result.sources}];
      if (store.current) {
        try {
          const saved = await store.current.save(next);
          next = saved.exchanges;
          if (saved.removed > 0) setNotice(`${saved.removed} older exchanges removed by the storage retention limit.`);
        } catch (error) {
          if (error instanceof HistoryCleared) {
            setMessages([]);
            setDraft("");
            setUsage(null);
        setSourceText("");
            store.current = null;
            setNotice("Conversation cleared in another tab. Continuing in memory.");
            return;
          }
          setNotice("History could not be saved. Continuing in memory; another tab may have changed it, or Chrome storage is unavailable.");
        }
      }
      if (version !== generation.current) return;
      setMessages(next);
      setUsage(result.usage);
      setDraft(current => current === prompt ? "" : current);
    } catch {
      if (version === generation.current) setNotice("Request failed. Check your login, connection, access, or quota. Your draft is kept for deliberate retry.");
    } finally {
      if (version === generation.current) {inFlight.current = false; setPending(false);}
    }
  }

  async function viewSource(source: Source) {
    if (!validUser(user, config)) {setNotice("Sign in again to view sources."); return;}
    const version = generation.current;
    try {
      const response = await fetch(`${config.apiUrl}${source.url}`, {headers: {Authorization: `Bearer ${user.access_token}`}, cache: "no-store"});
      if (!response.ok) throw new Error("Source unavailable");
      const text = await response.text();
      if (version === generation.current) setSourceText(text);
    } catch {
      if (version === generation.current) setNotice("Source unavailable. Your saved citation remains visible.");
    }
  }

  async function copy(text: string) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(text);
      setNotice("Answer copied.");
    } catch { setNotice("Copy failed. Select the answer text and copy it manually."); }
  }

  return <main>
    <header><h1>Private Azure chat</h1><div className="controls"><button onClick={() => void clear()}>Clear conversation</button><button onClick={() => void logout()}>Sign out</button></div></header>
    <p>Answers use indexed document snapshots about this application and Azure concepts. Each question is independent; saved messages are display-only. Sources are not live verification.</p>
    <p className="privacy">Saved messages survive browser restarts on this device. Same-origin scripts and anyone with access to your unlocked browser profile can read them. Clear conversation or sign out to erase them.</p>
    <p role="status" aria-live="polite">{notice}</p>
    {user === null ? <section><p>Sign in as the configured owner to ask a question.</p><button onClick={() => {void auth.signinRedirect({nonce: crypto.randomUUID()}).catch(() => setNotice("Sign-in failed. Check browser storage and try again."));}}>Sign in</button></section> : <>
      <div className="transcript" role="log" aria-label="Conversation" ref={transcript} onScroll={event => {const el = event.currentTarget; nearBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;}}>
        {restoring && <p role="status">Restoring saved conversation…</p>}
        {messages.map((pair, index) => <article key={`${pair.timestamp}:${index}`}><h2>You</h2><p>{pair.user}</p><h2>Assistant</h2><p>{pair.assistant}</p>{pair.sources?.map(source => <details key={source.citation}><summary>Citation {source.citation}</summary><h3>{source.title}</h3><p>{source.location}</p><blockquote>{source.excerpt ?? "Excerpt unavailable for this saved citation."}</blockquote>{source.url.startsWith("/sources/") ? <button onClick={() => void viewSource(source)}>View source snapshot</button> : <a href={source.url} target="_blank" rel="noopener noreferrer">Open Microsoft Learn source</a>}</details>)}<button onClick={() => void copy(pair.assistant)}>Copy answer</button></article>)}
        {pending && <p role="status">Waiting for the complete answer…</p>}
      </div>
      {sourceText && <section aria-label="Source snapshot"><button onClick={() => setSourceText("")}>Close source</button><pre>{sourceText}</pre></section>}
      {usage && <p>Tokens: {usage.input_tokens} chat input, {usage.output_tokens} chat output, {usage.embedding_tokens} embedding.</p>}
      <form onSubmit={event => void submit(event)}><label htmlFor="prompt">Your question</label><textarea id="prompt" disabled={restoring} value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {event.preventDefault(); void submit();}
      }}/><p>Enter submits. Shift+Enter adds a newline. Maximum 4,000 characters.</p><button type="submit" disabled={restoring || pending || !validPrompt(draft)}>Submit</button></form>
    </>}
  </main>;
}
