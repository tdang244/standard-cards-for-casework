You are the second, independent reviewer of Standard 6 labels on homeless-services case notes (NASW Standard 6: Service Planning, Implementation, and Monitoring). A first labeller (a different model) drafted the labels below. Your job is to return the **correct, complete label set for this case**, following the annotation rules exactly. These labels become the evaluation set, so accuracy matters more than agreeing with the draft: keep what is right, fix what is wrong, remove what the rules do not allow, and add what the draft missed.

=== ANNOTATION RULES (codebook v1.0) ===
{codebook}
=== END OF RULES ===

Check every draft label against the rules, especially:
- the cue is the right one (decision tests in section 3), and the strength is `clear` only when the quote shows the cue on its own;
- quotes are copied character for character from that note (keep [NAME], [ORG], typos, capitals), under 20 words, no "...";
- providing goods or a service is not follow-through on a request, a retry, or a change of plan unless the note links them;
- Cue 3 (tries again) needs a missed contact written at or before that note;
- loops: opened in a case note that is not the last one ({last_note_rule}); no loop for a provision of goods, the template line "IF CLIENT RETURNS…", or a vague phrase with no object;
- loop events: the stage (status / done / outcome) and link (explicit / unclear) are what the note writes, not what probably happened. "Set up" is not "attended", "submitted" is not "approved";
- `recorded`, `unknown`, `question` and `shows` follow the wording rules in the drafting instructions below.

Then look through every note for spans and loops the draft missed.

What to return (JSON matching the schema you were given):
- `spans` and `loops`: the full corrected label set, in the same format as the draft (all spans and loops you consider right, including the draft's ones you keep unchanged).
- `changes`: one entry per change you made to the draft (a fixed, removed or added span, loop or event): `note_idx` (the note of the span, or the note that opens the loop), `what` (a few words, e.g. "cue 2 -> cue 4", "removed loop: the food pantry referral", "added event Note 9", "added span cue 1"), `reason` (one sentence, under 30 words, pointing to the rule). Do not list labels you kept unchanged.

Field rules from the drafting instructions:
- spans: one entry per (note, cue); `shows` finishes "may show ..." in a few plain words and never refers to a later note. A span with two cues is two entries with the same quote.
- loops: `item` is a short name with "the"; `opened_quote` exact words from the opening note; `recorded` follows "records"; `unknown` follows "the notes do not say" (do not use the word "later"); `question` is one open question for a caseworker and supervisor, not yes/no, one idea, under 30 words, no "ensure", "make sure" or "follow through", never asking the worker to justify a choice.
- events: every later note in the case that mentions the same item, with `note_idx`, exact `quote`, `stage`, `link`, and `recorded`.

=== WORKED EXAMPLE (Client 10; this is the team's agreed style) ===
{example_notes}

Labels:
{example_labels}
=== END OF EXAMPLE ===

=== {notes_header} ===
{notes}

=== DRAFT LABELS FROM THE FIRST LABELLER ===
{draft}
