import { useCallback, useEffect, useMemo, useState } from "react";
import * as api from "./api.js";
import Client from "./Client.jsx";
import Landing, { remember } from "./Landing.jsx";
import Transcript from "./Transcript.jsx";
import Verify from "./Verify.jsx";
import Workspace from "./Workspace.jsx";
import BriefView from "./Brief.jsx";
import { buildMarks } from "./marks.js";
import { Alert, Chip, LinkButton } from "./ui.jsx";

function route() {
  const q = new URLSearchParams(window.location.search);
  if (q.get("w")) return { kind: "edit", token: q.get("w") };
  if (q.get("c")) return { kind: "client", token: q.get("c") };
  if (q.get("s")) return { kind: "view", token: q.get("s") };
  if (q.get("v")) return { kind: "verify", token: q.get("v") };
  return { kind: "home" };
}

function ReadOnly({ data, token }) {
  const [active, setActive] = useState(null);
  const marks = useMemo(() => buildMarks(data.brief), [data.brief]);
  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4 md:p-6">
      <header>
        <a href="/" className="text-sm font-semibold text-brand-deep hover:underline">Scopeline</a>
        <h1 className="text-2xl font-extrabold tracking-tight md:text-3xl">{data.brief.title}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-soft">
          <Chip>Read-only</Chip>
          {data.signed_current && <Chip tone="green">Signed by the client</Chip>}
          <LinkButton href={api.pdfUrl(token)}>Download PDF</LinkButton>
        </p>
      </header>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Transcript messages={data.brief.messages} marks={marks} active={active} onSelect={setActive} className="lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:overflow-auto" />
        <BriefView brief={data.brief} active={active} onSelect={setActive} />
      </div>
    </div>
  );
}

export default function App() {
  const [where, setWhere] = useState(route);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [starter, setStarter] = useState(null);

  const token = where.token;

  const run = useCallback(async (work) => {
    setBusy(true);
    setError("");
    setStarter(null);
    try {
      const result = await work();
      setData(result);
      return true;
    } catch (e) {
      setError(e.message);
      setStarter(e.starter || null);
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    const onPop = () => setWhere(route());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    setData(null);
    setError("");
    if (["edit", "client", "view"].includes(where.kind)) run(() => api.getProject(where.token));
  }, [where, run]);

  useEffect(() => {
    if (where.kind === "edit" && data?.brief) remember(where.token, data.brief.title);
  }, [where, data]);

  const open = (kind, tok) => {
    window.history.pushState({}, "", `/?${kind}=${encodeURIComponent(tok)}`);
    setWhere(route());
  };

  async function create(type, messages) {
    setBusy(true);
    setError("");
    setStarter(null);
    try {
      const made = await api.analyze(type, messages);
      remember(made.tokens.edit, made.brief.title);
      window.history.pushState({}, "", `/?w=${encodeURIComponent(made.tokens.edit)}`);
      setData(made);
      setWhere(route());
    } catch (e) {
      setError(e.message);
      setStarter(e.starter || null);
    } finally {
      setBusy(false);
    }
  }

  const home = () => {
    window.history.pushState({}, "", "/");
    setWhere(route());
  };

  if (where.kind === "verify") return <Verify fingerprint={where.token} />;
  if (where.kind === "home") return <Landing busy={busy} error={error} starter={starter} onCreate={create} onOpen={(t) => open("w", t)} />;

  if (!data) {
    return (
      <main className="mx-auto max-w-xl p-8">
        {error ? <Alert>{error}</Alert> : <p role="status" className="animate-pulse">Opening…</p>}
        {error && <p className="mt-4"><a className="font-semibold text-brand-deep underline" href="/">Start a new brief</a></p>}
      </main>
    );
  }

  if (where.kind === "client") {
    return (
      <Client
        data={data}
        token={token}
        busy={busy}
        error={error}
        onSave={async (answers, decisions, comments) => {
          let ok = true;
          if (Object.keys(answers).length) ok = await run(() => api.saveAnswers(token, answers));
          if (ok && Object.keys(decisions).length) ok = await run(() => api.saveDecisions(token, decisions, comments));
          return ok;
        }}
        onSign={(name) => run(() => api.signOff(token, name))}
      />
    );
  }

  if (where.kind === "view") return <ReadOnly data={data} token={token} />;

  return (
    <Workspace
      data={data}
      busy={busy}
      error={error}
      onHome={home}
      onReply={(message) => run(() => api.sendReply(token, message))}
      onAnswers={(answers) => run(() => api.saveAnswers(token, answers))}
      onDecisions={(decisions) => run(() => api.saveDecisions(token, decisions))}
    />
  );
}
