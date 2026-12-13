import { useMemo, useState } from "react";
import Ask from "./Ask.jsx";
import BriefView, { Readiness } from "./Brief.jsx";
import History from "./History.jsx";
import Proof from "./Proof.jsx";
import Transcript from "./Transcript.jsx";
import { pdfUrl } from "./api.js";
import { buildMarks } from "./marks.js";
import { Alert, Chip, LinkButton, cx } from "./ui.jsx";

const TABS = [["brief", "Brief"], ["ask", "Ask the client"], ["history", "History"], ["proof", "Proof"]];

function Steps({ data }) {
  const ev = data.events;
  const steps = [
    ["Brief drafted", true],
    ["Client opened the link", ev.some((e) => e.type === "client_opened")],
    ["Client responded", ev.some((e) => (e.type === "answers" || e.type === "assumptions") && e.by === "client")],
    ["Signed", data.signed_current],
  ];
  return (
    <ol className="flex flex-wrap gap-x-4 gap-y-1 text-sm" aria-label="Progress">
      {steps.map(([name, done]) => (
        <li key={name} className={cx("flex items-center gap-1.5", done ? "font-semibold text-green-ink" : "text-ink-soft")}>
          <span aria-hidden className={cx("inline-block h-2.5 w-2.5 rounded-full border", done ? "border-green-ink bg-green-ink" : "border-ink-soft")} />
          {name}
          <span className="sr-only">{done ? " (done)" : " (not yet)"}</span>
        </li>
      ))}
    </ol>
  );
}

export default function Workspace({ data, busy, error, onReply, onAnswers, onDecisions, onHome }) {
  const [tab, setTab] = useState("brief");
  const [active, setActive] = useState(null);
  const brief = data.brief;
  const marks = useMemo(() => buildMarks(brief), [brief]);
  const kind = data.project_type === "website" ? "Website" : "Web app";

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4 md:p-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <button type="button" onClick={onHome} className="text-sm font-semibold text-brand-deep hover:underline">Scopeline</button>
          <h1 className="text-2xl font-extrabold tracking-tight md:text-3xl">{brief.title}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-soft">
            <Chip tone="brand">{kind} brief</Chip>
            <span>Version {data.version}</span>
            {data.signed_current && <Chip tone="green">Signed by the client</Chip>}
          </p>
        </div>
        <LinkButton href={pdfUrl(data.tokens.edit)}>Download PDF</LinkButton>
      </header>

      <Steps data={data} />
      {error && <Alert>{error}</Alert>}
      {busy && <p role="status" className="animate-pulse text-sm font-medium">Working… the AI can take up to a minute.</p>}
      {brief.audit.mode !== "ai+rules" && brief.audit.ai_note && <Alert tone="amber">{brief.audit.ai_note}</Alert>}
      {data.scope_changes?.is_change_request && tab !== "history" && (
        <div className="rounded-2xl border border-amber-mark bg-amber-soft p-3 text-sm">
          <b className="text-amber-ink">Change request:</b> the client asked for something that was not in the signed brief.{" "}
          <button type="button" className="font-semibold underline" onClick={() => setTab("history")}>See it and copy the reply</button>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <aside className="lg:sticky lg:top-4 lg:self-start" aria-label="What the client wrote">
          <h2 className="mb-2 text-sm font-semibold text-ink-soft">What the client wrote. Tap a highlight to see what it became.</h2>
          <Transcript messages={brief.messages} marks={marks} active={active} onSelect={setActive} className="max-h-72 overflow-auto pr-1 lg:max-h-[calc(100vh-9rem)]" />
        </aside>

        <div className="min-w-0 space-y-4">
          <Readiness readiness={brief.readiness} />
          <div role="tablist" aria-label="Sections" className="flex flex-wrap gap-1 rounded-xl border border-line bg-white p-1">
            {TABS.map(([id, name]) => (
              <button
                key={id}
                role="tab"
                aria-selected={tab === id}
                type="button"
                onClick={() => setTab(id)}
                className={cx("rounded-lg px-4 py-2 text-sm font-semibold", tab === id ? "bg-brand text-white" : "text-ink-soft hover:bg-brand-soft")}
              >
                {name}
              </button>
            ))}
          </div>
          {tab === "brief" && (
            <BriefView
              brief={brief}
              active={active}
              onSelect={setActive}
              canReset
              onDecision={(id, state) => onDecisions({ [id]: state })}
            />
          )}
          {tab === "ask" && <Ask data={data} busy={busy} onAnswers={onAnswers} onReply={onReply} />}
          {tab === "history" && <History data={data} />}
          {tab === "proof" && <Proof brief={brief} />}
        </div>
      </div>
    </div>
  );
}
