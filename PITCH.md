# Round 2 demo guide

## What Round 2 judges want to see
A working prototype at a live link that does what your Round 1 plan promised. Show the plan items working (see the table in `README.md`) before the extras.

## The one sentence
Scopeline turns a messy client message into a brief the client **signs**, and nothing the AI invents can get into it.

## Why this beats "an AI summarises the message"
Most entries will paste a message into a language model and show three lists. They have one weakness: the model can make things up, and nobody can tell. You attack that weakness head-on.

| Their weakness | Your answer |
|---|---|
| AI invents requirements | Code proves every quote exists. "Try to fool it" lets a judge try |
| AI turns "we don't need payments" into a requirement | Two-key check: the AI and the code must agree on yes or no |
| AI marks "20k" or "before the sale" as an answer | Plain code decides budget and dates. They stay open with a sharper question |
| Breaks when the AI is down | Second reader with no AI. Same guarantees, fewer details |
| Ends at "here are your questions" | The client answers, approves and signs in their own link |
| Nothing after delivery | After sign-off, new asks become a change request with a ready message |

## 3-minute demo (rehearse this)

**0:00 Problem (20s).** "A client says: *I need a website for my bakery, budget around 20k, live before my anniversary sale.* The freelancer starts. Three weeks later: which payment? 20k what? Which date? Who writes the menu? That is where projects go wrong."

**0:20 Evidence (50s).** Open the bakery example. Click a green item: the client's exact words light up. Click the rose "before the sale": "Not a date, so it stays open, and the question quotes the client's own words." Point at **Don't quote yet**.

**1:10 Fool it (40s).** Proof tab. Type: client wrote *"We don't need online payments."*, claim *"wants online payments"*, quote *"online payments"*. Click Judge. **Blocked.** "The AI said yes, the code saw the no. This is the risk with every AI brief, and we show it failing safely."

**1:50 Close the loop (50s).** Ask tab: switch to Hinglish, Open in WhatsApp. Click **Preview as the client**: answer, approve, type a name, sign. Back to the developer view: fingerprint appears. "Paste a new request now" and read out the **Change request** message.

**2:40 Wrap (20s).** "The AI reads. Code proves. The client signs. And if the AI is down, the rule engine still works."

## Numbers you can say (and re-run on stage)

- `python -m pytest backend/tests` : 41 passed
- `python -m backend.tests.adversarial` : 416 fake AI claims, 0 reached Confirmed
- `python -m backend.tests.evaluate` : 0 false closures out of 80 questions that must stay open (development set, see honest limits)
- "Try to fool it" : 11 of 11 attacks blocked, run live

Say "on our own 30 test messages", never "in general".

## Questions judges are likely to ask

**"What if the AI misunderstands a quote that really exists?"** True, and we say so. The quote is always shown beside the claim and the client approves the brief, so a wrong reading is visible to two people before work starts.

**"What if the client's 'no' uses words you don't know?"** It would pass as confirmed. The word lists cover English and common Hinglish and are plain data in `verify.py`, so adding a phrase takes one line. Unknown words never *create* requirements.

**"Is the signature legal?"** No. It is a tamper-evident receipt: a typed name, a timestamp and a SHA-256 fingerprint anyone can recompute, including on our Verify page. Legal contracts are out of scope in our Round 1 plan.

**"Who can see my brief?"** Only people with a link. There are three links per project with different powers, enforced on the server.

**"Why not just prompt a better AI?"** Prompts reduce invention but cannot prove absence. A string match can. We use the AI only for the one thing it is good at, reading messy language.

**"How do you handle Hinglish?"** The AI reads it, the verifier knows common Hinglish hedges and "no" words, and questions can be sent in Hinglish. Devanagari input is read by the AI but not yet by the rule engine.

**"What breaks first at scale?"** The free AI quota, which is why there is an offline mode, and the free server sleeping, which is why there is a Postgres option.

## Before you present
- Open the link 2 minutes earlier so the free server is awake.
- Do the full demo once on the deployed link, on a phone.
- Have the bakery example ready as a fallback: it works with no AI.
