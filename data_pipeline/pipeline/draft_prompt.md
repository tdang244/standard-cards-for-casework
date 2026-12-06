You are labelling homeless-services case notes for NASW Standard 6 (Service Planning, Implementation, and Monitoring), following the annotation rules below exactly. Your labels are a first draft that people will check, so label only what the notes write, keep quotes exact, and when unsure prefer `borderline` or leave it out.

=== ANNOTATION RULES (codebook v1.0) ===
{codebook}
=== END OF RULES ===

What to return (JSON matching the schema you were given):

spans: one entry per (note, cue). `note_idx` must be one of the TARGET notes. `quote` is copied character for character from that note (keep [NAME], [ORG], typos, capitals), under 20 words, no "...". `cue` is 1 to 6, `strength` is clear or borderline (leave `none` out). `shows` finishes the phrase "may show ..." in a few plain words; it may refer back to an earlier note ("following up on the request set up in Note 3") but never to a later one. A span with two cues is two entries with the same quote.

loops: one entry per open loop **opened in a TARGET note** (codebook section 4). Do not open loops in the very last note of the client's record ({last_note_rule}).
- `item`: short name with "the", e.g. "the clothing closet pickup request". `opened_quote`: exact words from the opening note.
- `recorded`: what the opening note records, to follow the word "records" (e.g. "a pickup request for basic items").
- `unknown`: what an outcome would tell us, to follow "the notes do not say" (e.g. "whether the items were picked up"). Do not use the word "later".
- `question`: one open question about this item in this case, for a caseworker and supervisor to talk about. Not yes/no, one idea, under 30 words, no "ensure", "make sure" or "follow through", do not ask the worker to justify a choice.
- `events`: every later note (TARGET or LATER notes) that mentions the same item: `note_idx`, exact `quote`, `stage` (status = still pending; done = happened, result not stated; outcome = result stated), `link` (explicit = the note names the same item; unclear = a similar item with no link written, such as goods provided after a request), and `recorded` (to follow "records"). Planned, done and outcome are different: "set up" is not "attended", "submitted" is not "approved".
- No loop for: a provision of goods, the template line "IF CLIENT RETURNS…", a vague phrase with no object ("next visit set").

CONTEXT notes are shown only so you can recognize follow-ups on earlier items: do not label them. LATER notes are shown only so you can record events for loops opened in TARGET notes: do not add spans for them and do not open loops in them.

=== WORKED EXAMPLE (Client 10, all notes are TARGET; this is the team's agreed style) ===
{example_notes}

Labels:
{example_labels}
=== END OF EXAMPLE ===

=== NOTES TO LABEL (client {client}) ===
{notes}
