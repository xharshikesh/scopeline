import { useEffect, useState } from "react";
import { analyze, getExamples, getStatus } from "./api.js";
import FoolIt from "./FoolIt.jsx";
import Transcript from "./Transcript.jsx";
import { Alert, Button, Card, Chip, CopyButton, cx, when } from "./ui.jsx";

const SPECIMEN =
  "Hi! I need a website for my bakery. Should look modern and clean, and customers should be able to order online. I need it live before my shop's anniversary sale. Budget is around 20k.";
const SPECIMEN_MARKS = [
  ["website for my bakery", "green"], ["modern and clean", "green"], ["order online", "green"],
  ["before my shop's anniversary sale", "rose"], ["around 20k", "rose"],
].map(([phrase, tone], n) => {
  const start = SPECIMEN.indexOf(phrase);
  return { id: `s${n}`, message: 0, start, end: start + phrase.length, tone };
});

const field = "w-full rounded-lg border border-line bg-white p-3";

export function recent() {
  try {
    return JSON.parse(localStorage.getItem("scopeline.recent") || "[]");
  } catch {
    return [];
  }
}
export function remember(token, title) {
  try {
    const list = [{ token, title, at: new Date().toISOString() }, ...recent().filter((r) => r.token !== token)].slice(0, 8);
    localStorage.setItem("scopeline.recent", JSON.stringify(list));
  } catch {
    /* private mode: skip */
  }
}

export default function Landing({ busy, error, starter, onCreate, onOpen }) {
  const [type, setType] = useState("website");
  const [text, setText] = useState("");
  const [examples, setExamples] = useState([]);
  const [ai, setAi] = useState(null);
  const past = recent();

  useEffect(() => {
    getExamples().then(setExamples).catch(() => {});
    getStatus().then((s) => setAi(s.ai)).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-6xl space-y-12 p-4 md:p-8">
      <header className="flex items-center justify-between">
        <p className="text-xl font-extrabold tracking-tight">Scopeline</p>
        {ai !== null && (
          <Chip tone={ai ? "green" : "amber"} title={ai ? "The AI reads messages; code proves the result" : "No AI key is set. The rule engine does the reading."}>
            {ai ? "AI on" : "Rule engine only"}
          </Chip>
        )}
      </header>

      <section className="grid items-start gap-8 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <div className="space-y-5">
          <h1 className="text-4xl font-extrabold leading-[1.05] tracking-tight md:text-5xl">
            Turn “make me a website” into a brief your client signs.
          </h1>
          <p className="max-w-xl text-lg text-ink-soft">
            Paste the client’s message. Scopeline separates what they said, what you are guessing and what is missing. Every confirmed line points to the client’s own words.
          </p>

          <Card className="space-y-3">
            <label htmlFor="msg" className="font-semibold">The client’s message</label>
            <textarea id="msg" className={cx(field, "font-serif")} rows={6} maxLength={8000} placeholder="Paste the client's message or chat here…" value={text} onChange={(e) => setText(e.target.value)} />
            <div className="flex flex-wrap items-center gap-3">
              <div role="group" aria-label="Project type" className="inline-flex rounded-lg border border-line bg-paper p-0.5">
                {[["website", "Website"], ["webapp", "Web app"]].map(([v, n]) => (
                  <button key={v} type="button" aria-pressed={type === v} onClick={() => setType(v)} className={cx("rounded-md px-3 py-1.5 text-sm font-semibold", type === v ? "bg-white text-brand-deep shadow-sm" : "text-ink-soft")}>{n}</button>
                ))}
              </div>
              <Button disabled={busy || !text.trim()} onClick={() => onCreate(type, [text])}>Create the brief</Button>
            </div>
            <p className="text-xs text-ink-soft">Demo tool: messages go to an AI service and are stored so links work. Please do not paste private details.</p>
          </Card>

          {examples.length > 0 && (
            <div>
              <p className="mb-2 text-sm font-semibold">Or start from an example (works with or without AI)</p>
              <div className="flex flex-wrap gap-2">
                {examples.map((e) => (
                  <Button key={e.id} variant="quiet" disabled={busy} onClick={() => onCreate(e.type, e.messages)}>{e.label}</Button>
                ))}
              </div>
            </div>
          )}

          {busy && <p role="status" className="animate-pulse font-medium">Reading the message… the AI can take up to a minute.</p>}
          {error && (
            <div className="space-y-2">
              <Alert>{error}</Alert>
              {starter && (
                <Card>
                  <p className="mb-2 font-semibold">Send the client these first:</p>
                  <ol className="list-decimal space-y-1 pl-5">{starter.map((q) => <li key={q}>{q}</li>)}</ol>
                  <div className="mt-3"><CopyButton label="Copy questions" text={starter.map((q, i) => `${i + 1}. ${q}`).join("\n")} /></div>
                </Card>
              )}
            </div>
          )}
        </div>

        <figure className="space-y-3 lg:pt-6">
          <Transcript messages={[SPECIMEN]} marks={SPECIMEN_MARKS} />
          <figcaption className="text-sm text-ink-soft">
            <span className="mark" data-tone="green">Green</span> the client clearly said it.{" "}
            <span className="mark" data-tone="rose">Rose</span> they said it, but not enough to start: no date, no currency.
          </figcaption>
        </figure>
      </section>

      <section className="grid gap-6 md:grid-cols-3">
        {[
          ["Only the client’s own words can be confirmed", "Code, not the AI, checks that every quote really exists. It also catches “don’t need”, “maybe” and “later”, in English and Hinglish."],
          ["It still works when the AI doesn’t", "A second reader with no AI cross-checks the first. If the free quota runs out mid-demo, you still get a brief."],
          ["The client signs, and you can prove it", "The client answers and approves in their own link. The approval gets a fingerprint anyone can check, and later requests are flagged as change requests."],
        ].map(([h, p]) => (
          <div key={h}>
            <h2 className="text-lg font-bold">{h}</h2>
            <p className="mt-1 text-ink-soft">{p}</p>
          </div>
        ))}
      </section>

      {past.length > 0 && (
        <section>
          <h2 className="mb-2 text-lg font-bold">Your recent briefs</h2>
          <ul className="grid gap-2 sm:grid-cols-2">
            {past.map((r) => (
              <li key={r.token}>
                <button type="button" onClick={() => onOpen(r.token)} className="w-full rounded-xl border border-line bg-white p-3 text-left hover:bg-brand-soft">
                  <span className="block font-semibold">{r.title}</span>
                  <span className="text-sm text-ink-soft">{when(r.at)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="text-2xl font-extrabold tracking-tight">Try to fool it</h2>
        <p className="mb-4 max-w-2xl text-ink-soft">The risk with AI briefs is invented requirements. Here is the guard, in the open. Attack it.</p>
        <FoolIt />
      </section>
    </div>
  );
}
