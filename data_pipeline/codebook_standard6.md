# Annotation rules v1.0: Standard 6 in case notes (train, dev and test)

**Standard:** NASW Standards for Social Work Case Management, Standard 6, *Service Planning, Implementation, and Monitoring*.
**Status:** draft for practitioner review. It replaces v0.3 (`../v1/codebook_standard6_annotation_v0.3.md`). What changed: Standard 6 only; the full text of the standard; two new cues (5 and 6); loops now record each later mention with a stage and a link; card-content rules (section 5); annotators correct a pre-filled draft instead of labelling from blank sheets. Every example quote is checked against `synthetic_notes.csv` by `pipeline/test_codebook.py`.

## 0. Rules that apply to every label

1. **Label what is written.** Do not infer from outcomes or from what a good case manager would do. Silence is not evidence either way.
2. **No quality judgments.** You mark where the standard may show up, not how well the worker did. Never write "good", "poor", "failed to".
3. **Spans are verbatim.** The shortest exact phrase (under 20 words) that shows the cue, copied character for character (keep `[NAME]`, `[ORG]`, typos), with its note number (`note_idx`).
4. **One span can carry several cues** (for example a step that also says who does it: Cue 1 and Cue 6). Give each cue its own strength: `clear` or `borderline`.
5. **Ignore template artifacts** (section 7) unless the rest of the note shows the cue.
6. **Correcting a draft:** the sheets come pre-filled by a model. Treat every pre-filled label as a suggestion. Check each one against the note, delete what is wrong, add what is missing, and mark the row `reviewed`. A few pre-filled labels are wrong on purpose (planted) to measure how many slip through; you are not told which.

## 1. What the Standard says and how it is coded

> "The social work case manager shall collaborate with clients to plan, implement, monitor, and amend individualized services that promote clients' strengths, advance clients' well-being, and help clients achieve their goals. Case management service plans shall be based on meaningful assessments and shall have specific, attainable, measurable objectives."

| Clause | Coded as |
|---|---|
| collaborate with clients | **Cue 5** plans with the client |
| plan, implement | **Cue 1** next step or appointment; **Cue 6** who does what |
| monitor | **Cue 2** checks on earlier work; **Cue 3** tries again after no contact |
| amend | **Cue 4** changes the plan when the situation changes |
| individualized services … help clients achieve their goals | **Cue 5**: the client's own goal, priority or choice tied to a plan |
| promote clients' strengths | **Cue 5** when a strength or support the client has (a person, a skill, a resource) is used in the plan; otherwise not coded |
| specific, attainable, measurable objectives | **Cue 1 strength test**: `clear` = what, plus when or who, so a later note could check it; vague = `borderline` |
| based on meaningful assessments | **comment** on a Cue 1 or Cue 4 span: `linked need: yes` when the same note records the need the step answers. Recorded, not scored |
| advance clients' well-being | not coded (an outcome, not a recorded action) |

**What the Interpretation adds, and what is coded.** The cues cover the parts of the Interpretation that describe planning, monitoring and amending as actions a case note can record:
- Cue 1: "the steps needed to attain those objectives".
- Cue 2: "ongoing monitoring and evaluation of the service plan", and the follow-up "to determine if the transition has proceeded as planned".
- Cue 3: the "continuity of services", and services "delivered or accessed in a timely, effective manner". This is our reading, since the text does not name retries after a missed contact; it is the weakest link to the text (question 1, section 9).
- Cue 4: monitoring that lets the case manager "respond promptly to changes in client needs and help the client alter services accordingly", and the schedule for "reassessing and modifying" the plan.
- Cue 5: collaboration so services "meet clients' identified priorities", plans "individualized to the client's needs and strengths", and "individual client strengths" as a resource.
- Cue 6: the "Delineation of the responsibilities of the social work case manager, the client, and other involved parties".

Not coded, by choice:
- **The input of "other members of the client system".** Family input on its own is not a cue. It counts under Cue 5 only when the client's own support is built into the plan.
- **The activities list** (referral, crisis intervention, counseling, advocacy, navigation and others). These are not cues of their own: they overlap with other NASW standards, Standard 8 above all. A referral or crisis response is still coded as a next step (Cue 1) when one is set, and as an open item (section 4).
- **Not recorded as actions in these notes:** a signed, written, plainly worded copy of the plan; costs and financing and informing clients of them; services being "clearly communicated" and fostering self-sufficiency; confidentiality; biopsychosocial assessment as such; continuity during transitions of care beyond what Cues 2 and 3 catch; and preparing for termination and follow-up after it.

A "can't tell" about any of these is not evidence that it was missing.

## 2. Unit of annotation

- **Span:** `(note_idx, quote, cue, strength)`. A note may have several spans or none.
- **Loop:** an item a note starts or leaves pending (section 4), with every later mention of the same item.
- **Train:** labels are made once per client over the whole history; the training cases (windows of 12 notes) are cut from them by `pipeline/derive_case.py`. **Dev and test:** labels are made per case (a whole history of 3 to 14 notes, or a window of 12 consecutive notes). Note numbers are always the original `note_idx`.
- **A case ends at its last note.** A loop opened in the last note is excluded (**terminal-note rule**), and a note outside the case cannot close a loop.

## 3. Cue definitions and decision tests

### Cue 1: Sets a next step or appointment
**Test:** does the note record a *specific future action or appointment*? This is where "specific, attainable, measurable" shows up in a note.
- `clear`: names what will happen **and** when, where or with whom, so a later note could say whether it happened.
- `borderline`: the future is vague ("next visit set" with no date, "encouraged follow-through").
- `none`: only a past action, a provision of goods, a completed task, or the template line.

| Strength | Example |
|---|---|
| clear | Client 24 [16]: "I scheduled a housing tour for Thursday at 230pm" |
| clear | Client 44 [40]: "appointment set for Tuesday 5/14 at 10am" |
| clear | Client 26 [45]: "set a phone appointment for Thursday at 130pm to revisit housing steps" |
| borderline | Client 44 [60]: "Next visit set." |
| borderline | Client 37 [15]: "confirmed next meeting is still Thursday at 1030am" (confirms an existing date; also borderline Cue 2) |
| none | Client 6 [29]: "bus pass given" (provision only) |
| none | Client 26 [35]: "completed benefits portal application" (completed, nothing ahead) |
| none | Client 6 [38]: "***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***" (template line) |

### Cue 2: Checks on an earlier referral, application, or plan
**Test:** the note refers back to something started earlier **and** records an action or status on it (a call, a system check, a question to the client, a review).
- `clear`: the earlier item is named or obvious, and a check is recorded.
- `borderline`: only the client reports back, or the item is mentioned without a check.
- `none`: starting something new.

| Strength | Example |
|---|---|
| clear | Client 38 [8]: "notes RRH referral still pending" |
| clear | Client 6 [27]: "confirmed his SS replacement request was still pending" |
| clear | Client 6 [76]: "finish an online TX ID replacement application started last visit" |
| clear | Client 44 [22]: "confirmed his housing application shows submitted and in queue" |
| borderline | Client 42 [38]: "following up on the [ORG] employment intake and [ORG] ID clinic referrals" (the client follows up; no worker check recorded) |
| borderline | Client 10 [2]: "after the clinic visit set up last time" (the client reports back; no worker check recorded) |
| none | Client 6 [45]: "I completed a referral form to [ORG]" (new) |

### Cue 3: Tries again after no contact
**Test:** a **no-contact event** (no answer, "LVM", missed appointment or call, unable to reach) exists in the same or an earlier note of the case. Then:
- `clear`: a later attempt is recorded (a second call in the same note, or a later note that reaches or tries again).
- `borderline`: only a plan to retry is recorded.
- `none`: a first attempt only (it opens a loop); the client declined (contact happened); goods provided.

| Strength | Example |
|---|---|
| clear | Client 105 [8]: "called twice to go over state ID paperwork and bus pass request, no contact made" |
| clear | Client 112 [8] "called client at his home number to check in, no answer", then [9]: "came in for a check-in after missed phone contact last week" |
| borderline | Client 102 [4]: "will try again tomorrow afternoon" |
| none | Client 27 [16]: "Called [NAME]; LVM." (first attempt only) |
| none | Client 10 [6]: "Provided clothing from closet." (goods; no earlier missed contact) |
| none | Client 51 [3]: "client declined to verify details and ended contact" (contact happened) |

### Cue 4: Changes the plan when the client's situation changes
**Test:** the note records **both** a change in the situation, barrier or readiness **and** a change to what is planned (paused, rescheduled, replaced, narrowed, made contingent).
- `clear`: both parts are written.
- `borderline`: a new plan with no earlier plan shown, or the change is implied.
- `none`: the situation is recorded and nothing in the plan changes.

| Strength | Example |
|---|---|
| clear | Client 61 [72]: "Housing appointment rescheduled, encouraged client to use [ORG] computer lab tomorrow 10am" (after "could not connect due to phone data issues") |
| clear | Client 42 [46]: "I can reschedule the [ORG] benefits interview ride once a release date is set" |
| clear | Client 26 [45]: "not ready to sign releases or contact landlords today" with "set a phone appointment for Thursday at 130pm to revisit housing steps" |
| borderline | Client 112 [9]: "set up a standing pick-up plan for days he cant get a ride" (no earlier plan shown) |
| borderline | Client 10 [10]: "went over shelter options and updated [ORG] notes" (new crisis recorded; no change to an earlier plan shown) |
| none | Client 37 [8]: "Client declined RRH referral." |

### Cue 5: Plans with the client (new in v1.0)
**Test:** the note records the client's **own** agreement, choice, goal, priority, or a strength or support the client has, **and** ties it to a plan or step. The standard's words: "collaborate with clients", "individualized", "promote clients' strengths", "help clients achieve their goals".
- `clear`: the client's choice or goal shapes what is planned, or a support the client names is built into the plan.
- `borderline`: agreement to the worker's plan with nothing specific ("agreed to follow through"); or the client's decision is recorded with only the client's own vague plan.
- `none`: a decision or refusal with no plan attached; the worker's plan with no sign of the client's view.

| Strength | Example |
|---|---|
| clear | Client 37 [31]: "client agreed to another connection to counseling, this time requesting something that can do phone intake" (the client's choice shapes the referral) |
| clear | Client 26 [49]: "client wants a 2BR and is checking listings on [ORG]" (the client's goal guides the search) |
| clear | Client 6 [19]: "Client agreed to bring his state ID, Social Security card, and current award letter" (also Cue 6) |
| clear | Client 44 [65]: "client wants sister [NAME] listed as alternate contact" (a support the client names, built into the contact plan) |
| borderline | Client 38 [17]: "client agreed to follow through and update Case Manager once he hears back" |
| borderline | Client 24 [20]: "declined setting a time, stating he would reach out when he feels up to it" |
| none | Client 37 [8]: "Client declined RRH referral." (decision only) |

### Cue 6: Says who does what (new in v1.0)
**Test:** a step is assigned to a **named party**: the client ("client will bring", "client to call"), the worker ("I will", "CM will") or another organization ("[ORG] will reach out"). From the standard's interpretation: "Delineation of the responsibilities of the social work case manager, the client, and other involved parties". A Cue 6 step **opens a loop**.
- `clear`: who **and** a concrete step (and often when).
- `borderline`: who, but the step is vague ("he will check in later").
- `none`: safety advice or instructions for an emergency ("call 911 if symptoms worsen"); a list of what to bring with nobody assigned.

| Strength | Example |
|---|---|
| clear | Client 5 [8]: "client will return Thursday at 10am with court paperwork for next steps" (also Cue 1) |
| clear | Client 42 [28]: "I will follow up with [ORG] and update client by Tuesday at 11am" |
| clear | Client 44 [52]: "client will bring DL/ID, SS card, and current motel receipt to appt Tues 5/14 at 1030am" |
| clear | Client 37 [33]: "[ORG] will reach out directly to schedule" (another organization) |
| borderline | Client 26 [2]: "states he will check in later" |
| none | Client 44 [35]: "Encouraged client to keep naloxone on hand and to call 911 if needed" (safety advice) |

## 4. Loops: planned, done, outcome

An **open loop** is an item a note starts or leaves pending that a later note could report on.
**Opens a loop:** a scheduled appointment, showing or call; a referral or application sent or started; a document, ride or pickup arranged; a call-back or retry planned; a step assigned to someone (Cue 6); a crisis response; a request the client makes that the note leaves unmet or pending (Client 83: asks for transportation to the Thursday visit; none is arranged).
**Does not open a loop:** a vague phrase with no object ("next visit set"), a provision of goods, the template line, anything in the last note of the case.

For each loop record the **opening** (note, quote, a short name of the item, its type) and **every later mention of the same item** as an event:

| Event field | Values |
|---|---|
| `stage` | `status`: still pending or waiting ("still pending", "in queue"). `done`: the action happened but the result is not stated ("application submitted", "attended intake"). `outcome`: the result is stated ("approved", "denied", "received", "no-show", "cancelled", "replaced") |
| `link` | `explicit`: the note names the same item ("the pickup request", "the RRH referral", the same date). `unclear`: a similar item with no link written |

**Same object:** same appointment, referral, application, request or document, matched by content, not wording. A later note on the same *topic* ("housing") is not enough; at most it is an `unclear` link.

**Provision is not fulfilment.** A later note that records goods or services provided (Client 10 [6] "Provided clothing from closet.") closes an earlier request only if it names the link. Otherwise the event is `link: unclear`.

**Planned, done, outcome are three different things.** "set up" is planned, "attended" is done, "approved" is an outcome. Record which one each note gives; do not upgrade one to the next.

**State at the end of the case** is derived by `pipeline/derive_case.py`, not annotated:
- `closed`: an `explicit` `outcome` event inside the case.
- `ambiguous`: an `unclear` event and no explicit outcome.
- `monitored-open`: only `status` or `done` events, all explicit.
- `silent-open`: no event inside the case.

| Example | State |
|---|---|
| Client 102 [2]: "I scheduled client for a housing navigation intake with [NAME] at [ORG] for Wednesday at 1030am"; [3] to [5] never mention it | silent-open |
| Client 112 [8]: "Asked client to call back to set up next phone check-in", closed by [9]: "came in for a check-in after missed phone contact last week" | closed |
| Client 38 [8]: "notes RRH referral still pending" | monitored-open |
| Client 10 [3] "Also submits a laundry voucher application"; [4] "Laundry voucher status still pending in [ORG] and will be monitored"; nothing later | monitored-open |
| Client 10 [3] "set up a pickup request for basic items"; [4] "confirm the clothing closet pickup request was in queue" (status, explicit); [6] "Provided clothing from closet." (done, unclear) | ambiguous |
| Client 102 [5]: "Referred to [ORG] crisis line." (opened in the last note) | excluded (terminal) |

## 5. What a good card shows (used by the renderer, the drafting prompt and the baseline prompts)

The card has four parts: **Looked for**, **Seen**, **Can't tell**, **To talk about**.

**Seen: a few useful observations across the whole case.** At most 5 lines and at most 2 from one note; at least one from each third of the case when one has a span; `clear` before `borderline`. Prefer spans that connect notes: a check on an earlier item, and **a later note that clarifies something uncertain earlier** ("may show following up on the request in Note 3"), over isolated next steps.

**Can't tell: what the notes do not establish, never what they say.** Each line says what is recorded and what is not established. Three kinds, in this order:
1. **Link not established** (an ambiguous loop): "Note 6: records clothing provided from the closet; it does not say whether this was the pickup request from Notes 3 and 4."
2. **Outcome not written** (a silent-open or monitored-open loop): "Note 4: records the laundry voucher as still pending; the notes do not say whether it was approved or received." Cite the last note that mentions the item.
3. **Cue not shown**: "Tries again after no contact: no missed contact is written in these notes."

Never list an item whose loop is `closed`. At most 4 lines, one per item.

**To talk about: one open question about this case.** It names something from these notes that is still open or unclear, asks one thing, and is not yes/no. No "how do we ensure / make sure", no "follow through", no asking the worker to justify a choice. Example: "As housing needs change across these notes, which earlier applications or referrals are still active?"

## 6. Output

- **Dev and test sheets** (`dev/sheets/`, `test/sheets/`), pre-filled by `pipeline/make_sheets.py --prefill`:
  - `*_notes_<annotator>.csv`: one row per note: `cueN_strength` and `cueN_quote` for N = 1 to 6 (several spans joined by ` || `), `terminal_note` (pre-filled), `reviewed`, `comment`.
  - `*_loops_<annotator>.csv`: one row per loop opening (`row = open`: `item`, `type`, `note_idx`, `quote`, `unknown` = what an outcome would say, `question`) and one row per later mention (`row = event`: `note_idx`, `quote`, `stage`, `link`, `recorded`). Rows of one loop share `loop_id`.
- **Train labels** (`train/labels/<client>.json`): the same content as JSON (`pipeline/schema.json`), reviewed through the audit sheets in `train/audit/`.

## 7. Shorthand and template artifacts in these notes

| Pattern | Count in the 3,433 notes | Rule |
|---|---|---|
| `***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***` | 42 notes in 20 clients | Conditional template line; **not** a next step on its own |
| `LVM`, "left a voicemail/message" | 123 notes | A no-contact event when the call was unanswered |
| "no answer", "did not answer", "unable to reach" | 79 notes | A no-contact event |
| ALL-CAPS provision lines ("ONE 7-DAY BUS PASS PROVIDED") | 321 notes | Provision of goods; no cue, no loop |
| `[NAME]`, `[ORG]`, `[PHONE]`, `[ADDRESS]` tags | throughout | Keep as written inside quotes |

## 8. Groups and test hygiene

- Groups are in `splits.json`: test 22 clients (26 cases), dev 10 clients (10 cases), train 77 clients, held out 8 clients (pilot 33, 10, 59; prompt examples 7, 13, 126, 112, 105). `pipeline/check_splits.py` fails if groups overlap or any test/dev note appears in training files, prompts or this codebook.
- The examples in this codebook come from training clients (5, 6, 24, 26, 27, 37, 38, 42, 44, 51, 61, 102) and the held-out clients 10, 105, 112. Calibration rounds use training clients.
- **Anchoring check:** on the 9 double-annotated test cases, annotator A1 corrects the draft and annotator A2 labels from a blank sheet. Scores are reported on both.

## 9. Questions for practitioners

1. Does Cue 3 belong under Standard 6? **Team decision: keep for now**; practitioners confirm or drop it in the calibration round. If dropped, ignore the Cue 3 columns.
2. Is a step assigned to the client a next step? **v1.0: it is Cue 6, and Cue 1 too when it is specific.** Please confirm.
3. Should a `monitored-open` loop appear under Can't tell when it is still pending at the end of the case? **v1.0: yes** (Client 10 laundry voucher).
4. Which note should a Can't tell line cite? **v1.0: the last note that mentions the item.**
5. Is the conditional line "IF CLIENT RETURNS…" ever a real next step in your agency's practice?
6. Does Cue 5 cover what you mean by collaboration, or should a client's refusal with no alternative count too?

## Version log
- v0.1–v0.3: see `../v1/codebook_standard6_annotation_v0.3.md`.
- v1.0 (revised): section 1 states which parts of the Interpretation are coded and which are not, and why; no cue changed.
- v1.0: Standard 6 only; full text of the standard and clause map; Cues 5 and 6; loop events with stage and link, state derived; card-content rules; pre-filled drafts corrected by annotators; anchoring check; questions 2–4 given working answers.
