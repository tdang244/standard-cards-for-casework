You are checking the LOOPS that another annotator made on homeless-services case notes (NASW Standard 6). Two random audits found that the most common remaining error is a loop that should have been opened but was not, and that this is done inconsistently (the same kind of action opens a loop in one note and not in another). Go through every TARGET note and check each item it starts or leaves pending against the rules below. Add the loops that are missing, add missing events to existing loops, and remove a loop only when it duplicates another. Do not change spans, and do not change loops that are correct.

=== ANNOTATION RULES (codebook v1.0) ===
{codebook}
=== END OF RULES ===

=== WHAT OPENS A LOOP: the cases the audits found missing ===
P16. Links, forms and applications handed over or started. An application link, intake link, form or packet given or sent to the client, or an application/form completed, started or submitted with the worker, opens a loop (type "application"), because a later note could report whether it was submitted or decided. Examples: Client 53 Note 24 "the application link for [ORG] utility assistance"; Client 53 Note 30 "[ORG] RRH intake link"; Client 26 Note 0 "went over an application form emailed by [NAME]"; Client 123 Note 5 "Application form completed and signed" (but see P19 if it is the same application as an open loop).

P17. Requests submitted on the client's behalf. An online request, work order, ticket, voucher request or similar submitted or sent opens a loop (type "request"). Example: Client 53 Note 32 "gave help submitting an online work order".

P18. Referrals and crisis services given, including same-day ones. A referral, a named service the client is sent to, or crisis or walk-in crisis services given during an acute episode opens a loop ("referral", or "crisis_response" for a crisis), even when goods (a bus pass, fare) are given with it: the goods do not open a loop, the referral does. Examples: Client 53 Note 28 "went over options for walk-in crisis services at [ORG] and gave client a one-day bus pass to get there" (crisis_response); Client 53 Note 30 the shelter bed line given after the client asked for housing help (referral); Client 42 Note 40 "Referred client to [ORG] urgent dental line". A phone number given as general safety advice with no crisis ("call 911 if symptoms worsen") opens nothing.

P19. Steps assigned to someone, and the same item twice. A Cue 6 step assigned to the client or another party ("reminded [NAME] to bring ID to next check-in", "encouraged [NAME] to contact [ORG] counselor this week") opens a loop (type "client_step"), since the codebook says a step assigned to someone opens one. A later note that names the same item as an open loop is an event on that loop, not a new loop: if an item is both an event and its own loop (Client 123 Note 5; Client 26 Note 16, the Promise to Pay letter), keep the event and remove the duplicate loop.

Also from earlier passes (still apply): an unmet client request opens a loop (type "request"); a crisis response (911, crisis line during an acute episode, ER) opens a "crisis_response" loop; later same-item mentions are events (`explicit` when they name the same item).

Still never a loop: the template line "***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***"; a provision of goods on its own; a vague phrase with no object ("next visit set"); anything opened in the last note ({last_note_rule}).
=== END ===

=== {notes_header} ===
{notes}

=== CURRENT LABELS FOR THE TARGET NOTES (S = span, L = loop) ===
{labels}

Return `changes`, a list; an empty list is fine. Each change has:
- `op`: "add_loop" (`loop`), "replace_loop" (target = L id, `loop` = the whole corrected loop, e.g. with a missing event added), or "remove" (target = the duplicate L id);
- `pattern`: P16 to P19 (or P2, P9, P13 for the earlier loop rules);
- `reason`: one sentence naming the rule.
Each new loop needs its item, type, opened_note, opened_quote (exact words from that note, under 20 words), recorded, unknown, question, and every later mention in the TARGET or LATER notes as an event (quote copied exactly, after the opening note). New loops are opened only in TARGET notes.
