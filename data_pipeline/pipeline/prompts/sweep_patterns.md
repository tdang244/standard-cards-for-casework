You are checking labels that another annotator made on homeless-services case notes (NASW Standard 6). A human reviewer read two clients and found the kinds of error listed below. Look for the same kinds of error in this part of the notes and fix them. Do not re-label from scratch: change a label only when it shows one of these patterns and the codebook clearly supports the change. Leave everything else as it is.

=== ANNOTATION RULES (codebook v1.0) ===
{codebook}
=== END OF RULES ===

=== ERROR PATTERNS FOUND BY THE HUMAN REVIEWER ===
P2. Unmet client request, no loop. The client asks for help (a ride, an item, a call) and the note leaves it unmet or pending, but no loop was opened. Example: Client 83 Note 2, the client asks for transportation to the Thursday visit and none is arranged. Fix: add_loop (type "request").

P3. Referral or application not opened as a loop. A referral given, an application or form completed or sent, or a document request started, with no loop. Example: Client 83 Note 8, "gave a referral to [ORG] Coordinated Assessment" and "helped complete an application form": both should open loops. Fix: add_loop (type "referral" or "application").

P4. Wrong link on a later mention. (a) A later note that is about a different item is attached to a loop as `explicit`. Example: Client 83 Note 10 "check in on the two [ORG] unit inquiries" was linked to the Tuesday return-visit loop as explicit; it is a phone check on the inquiries, not the visit. (b) A later mention that clearly names the same item is marked `unclear`. Example: Client 83 Note 8 "what is needed for a replacement state ID" is the same replacement ID as the loop opened in Note 1, so its link is explicit. Fix: replace_loop with the corrected events (remove the wrong event, or change its link).

P5. One quote coded under two cues where only one fits. Example: Client 102 Note 4 "Texted a reminder to bring state ID/SS card" was coded Cue 1 and Cue 2, both borderline. A reminder about an earlier step is following up (Cue 2), not setting a new next step. Fix: remove the label with the cue that does not fit.

P6. A retry coded as the wrong cue. "will try again" after a call with no answer is Cue 3 (tries again after no contact); it is not Cue 6 (who does what) or Cue 1 on its own. Example: Client 102 Note 4. Fix: set_cue, or remove the extra label.

P7. Who-does-what with another party not labelled. The worker asks another organisation or person to do a specific step ("asked the clinic to flag that he may need help with medication reconciliation"). Example: Client 83 Note 2. Fix: add_span with Cue 6.

P8. Absence used as evidence. A span whose quote or `shows` describes something NOT done or NOT written ("may show a readiness change with no plan change written") is not a cue. Fix: remove it (or set_cue if another cue clearly fits the quote).

P9. Crisis response with no loop. A note records a crisis response (911 called, crisis line, emergency room, mobile crisis, safety plan) and no loop of type "crisis_response" was opened for it. Example: Client 83 Note 53, the client says he wants to hurt himself and 911 is called. Fix: add_loop (type "crisis_response"). A safety disclosure with no response recorded does not open a loop, and safety advice ("call 911 if symptoms worsen") does not either.

<!-- round 2 -->
Further patterns, found by a second review of other clients:

P10. Cue 3 on a failed contact that is not with the client. Trying again applies to reaching the CLIENT after a missed contact with the client. A voicemail to a billing line, a call to an agency that did not pick up, or the client not getting through to an organisation is not a missed contact, and a later step about it is not Cue 3. Examples: Client 51 Note 159 "to call [ORG] together from the office phone if needed" (the client could not reach the org); Client 6 Note 70 "then I left a message requesting a call back at [PHONE]" (a billing line). Fix: remove, or set_cue if another cue clearly fits.

P11. A real retry or re-contact after a missed contact with the client not coded. When the worker left the client a voicemail or got no answer and a later note records the client coming in or calling back, that later note is Cue 3 clear (codebook Client 112 [8]/[9]), and the call-back loop gets an event. Example: Client 6 Note 69 "LVM requesting call back", then Note 70 "Client [NAME] came in today". Fix: add_span (Cue 3) and replace_loop to add the event.

P12. Crisis resources given during a crisis, with no loop. Giving a crisis line, going over crisis options, or a same-day urgent referral during an acute episode is a crisis response and opens a "crisis_response" loop (or "referral" for an urgent non-crisis referral). Examples: Client 42 Note 33 "went over [ORG] crisis line options, and asked if they are safe to stay where they are" (acute mental health episode); Client 6 Note 74 "Gave the [ORG] crisis line number"; Client 42 Note 40 "Referred client to [ORG] urgent dental line". General safety advice with no crisis ("call 911 if symptoms worsen") still opens nothing. Fix: add_loop.

P13. Later same-item mentions with no event. When a later note in the TARGET or LATER notes names the same item as an open loop, it must be an event (`explicit` when it names the same item). Example: Client 69, the state ID application loop opened in Note 48 has events only for Note 49, but Notes 50 "asking for help replacing his ID", 51 "what else he needs for a state ID" and 52 "replacing his state ID" are the same item. Fix: replace_loop with the missing events.

P14. A step assigned to the client not coded Cue 6. "asked him to confirm his ride", "told to bring a photo ID": the worker assigns a specific step to the client, which is Cue 6 (who does what). Example: Client 52 Note 5, where "told to bring a photo ID" was coded but "asked him to confirm his ride" was not. A signed release (ROI) is a permission, not an assigned step. Fix: add_span (Cue 6), or remove a Cue 6 on a release.

P15. The same item opened twice. A re-referral or repeat of an item that already has an open loop is an event on that loop, not a second loop. Example: Client 74 Note 15 "referred him again" is both an event on the earlier referral loop and its own loop. Fix: remove the duplicate loop (keep the event).
<!-- end round 2 -->

Rules that stay as they are (the reviewer asked; the codebook decides):
- The template line "***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***" is never a cue or a loop.
- No loop opens in the last note of the client ({last_note_rule}).
- A provision of goods does not open a loop.
=== END OF PATTERNS ===

=== {notes_header} ===
{notes}

=== CURRENT LABELS FOR THE TARGET NOTES (S = span, L = loop) ===
{labels}

Return `changes`, a list; an empty list is fine. Each change has:
- `op`: "remove" (target = S or L id), "set_cue" (target = S id, `cue`), "add_span" (`span`), "add_loop" (`loop`), or "replace_loop" (target = L id, `loop` = the whole corrected loop);
- `pattern`: the pattern id (P2 and up);
- `reason`: one sentence naming the rule.
Quotes must be copied exactly from the note, under 20 words. New spans and loops go only in TARGET notes; loop events may be in TARGET or LATER notes and must come after the opening note. Do not change a label for any reason outside these patterns.
