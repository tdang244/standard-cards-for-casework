# Test data: five cards from Qwen3-32B LoRA v2 + DPO next to the answer key

Each case below is one held-out test case. It shows the notes the model read, the answer key's card, the card that **Qwen3-32B LoRA v2 + DPO** wrote for the same notes, and how the DPO card scores against the key. The scoring is the one used in the report (`data_pipeline/pipeline/scoring/score_vs_gold.py` for the matching to the labels, `Qwen3-8B/baseline/rule_checker.py` for the rule mistakes).

The five cases are not a random draw. We picked them to show a range: case 16 (no crisis on the key), case 115 (one crisis, raised), case 127 (two crises, one raised), case 131 (two crises, none raised) and case 63w3 (three crises, none raised). Across all 40 test cases the 32B DPO model raised 10 of the 23 crises. The same five cases with the Qwen3-8B DPO cards are in `sample_test_dpo8b_vs_key.md`. The notes are synthetic and de-identified (`[NAME]`, `[ORG]` are placeholders). The models never see the key.

## How to read the scores

- **Rule checker.** Hard rule mistakes in the DPO card: a quote not copied exactly or of 20 words or more, too many lines, a "trying again" claim with no missed contact, a repeated quote under *Can't tell*, a closed or double question, and so on (Appendix of the report lists them).
- **Quote backed / cue named matches.** A *Seen* quote is backed if it overlaps a labelled span in the same note. If its "may show" names a cue, the cue should be the label's.
- **Real open item.** A *Can't tell* line is credited if it matches an item the labels leave open at that note. The answer key's card shows only a few of the labelled items, so a line is matched against all the labels for the case, not only against the key's card.
- **Key's open items also raised / crisis items raised.** How many of the items on the key's card the DPO card also raises, and how many of the key's crisis items it raises in *Can't tell* or in its question.
- The "Tries again after no contact" line is a standing line on every card. It is correct when it agrees with the notes about whether a contact was missed.

The matching is automatic (quote overlap, note number, shared content words), so it is approximate. The report's tables count these lines over all 40 test cases.

## Case 16: client 16, notes 0 to 3

### Input: case notes

- Note 0: Client [NAME] called this afternoon about a new housing issue and said, "I got court next week and I need a place." Case Manager went over current income, eviction history, and what documents he has on hand. Case Manager set up an online intake for [ORG] RRH and helped [NAME] start the pre-application by phone. With client on the line, Case Manager called the legal court clerk [NAME] to confirm the next hearing date and how to request a continuance form. Client reported his chronic condition is stable and he is taking meds as prescribed.
- Note 1: Case Manager met with client [NAME] in office. Client staying in a motel, still waiting on housing update. Case Manager went over emails and set up call to [ORG] to check status.
- Note 2: Case Manager [NAME] met with client [NAME] in the office, client is still staying in a hotel and needed help coordinating paperwork for a housing-related application. Case Manager set up a plan for client to bring back his state ID, Social Security card, and hotel verification tomorrow afternoon.
- Note 3: Client [NAME] texted from home about missing ID copy. STATE ID COPY MADE.

### Answer key card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 0: "helped [NAME] start the pre-application by phone" may show starting the housing pre-application together with the client
- Note 1: "set up call to [ORG] to check status" may show checking on the housing update the client is waiting for
- Note 2: "client to bring back his state ID, Social Security card, and hotel verification tomorrow afternoon" may show setting a next step with a time
Can't tell:
- Note 2: records paperwork needed for a housing-related application, with no application named; it does not say whether this was the RRH online intake from Note 0
- Note 3: records a state ID copy made after the client texted about a missing ID copy; it does not say whether this was the housing application documents from Note 2
- Note 0: records a call to the court clerk about the hearing date and continuance form; the notes do not say what the hearing date was and whether a continuance was requested
To talk about: Where does the RRH intake stand across these notes?
```

### LoRA v2 + DPO card (Qwen3-32B)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 0: "set up an online intake for [ORG] RRH" may show setting up a new intake
- Note 1: "set up call to [ORG] to check status" may show checking on the RRH intake
- Note 2: "set up a plan for client to bring back his state ID" may show setting a next step for the client
Can't tell:
- Note 3: records the client texting about a missing ID copy; the notes do not say whether the ID copy was used in the housing-related application
- Note 1: records the client still waiting on a housing update; the notes do not say whether the RRH intake was completed
To talk about: What happened with the RRH intake after the status call?
```

### How the DPO card scores against the key

**Format**

- Rule checker: 0 hard mistake(s).

| Seen line | quote backed by a label | cue named matches |
|---|---|---|
| Note 0: "set up an online intake for [ORG] RRH" | yes | yes |
| Note 1: "set up call to [ORG] to check status" | yes | yes |
| Note 2: "set up a plan for client to bring back his state ID" | yes | yes |

**Judgment**

| Can't tell line | what the labels say |
|---|---|
| Note 3: records the client texting about a missing ID copy; the notes do not say whether the ID copy was used in the housing-re... | real open item: the housing application documents |
| Note 1: records the client still waiting on a housing update; the notes do not say whether the RRH intake was completed | real open item: the RRH online intake |

- Question: about an open item (the call to check housing status); not the key's question item.
- Key's open items also raised: 2 of 3
- Crisis items on the key raised: 0 of 0

## Case 115: client 115, notes 0 to 9

### Input: case notes

- Note 0: Case Manager called [NAME] about transportation. SS replacement receipt documented. HYGIENE KIT AND SOCKS PROVIDED.
- Note 1: Client [NAME] is seen at his home after a call from [NAME] at [ORG]. [NAME] reports client missed a scheduled intake and still needs to get connected. Client says, "I keep missing their calls, my phone been off." Case Manager helps client call [ORG] from the porch and gets the intake line to confirm next steps. [NAME] at [ORG] states client can do a walk-in intake Monday at 10am with a photo ID. Case Manager talks about options if client does not have current ID, including requesting a replacement state ID through [ORG]. Referral is made back to [ORG] for intake and benefits screening.
- Note 2: Case Manager met with [NAME] in office. Helped [NAME] locate and write down the [ORG] intake confirmation number, client is stable today and plans to use it for Monday walk-in.
- Note 3: Spoke with client [NAME] by phone while this writer was in the office. [NAME] reports housing is stable and rent is current. Called due to ongoing housing concerns at the unit. Client sounded agitated, reported repeated noise and guests in neighboring unit. Talked about what has already been reported to the property manager [NAME]. Helped client list dates and times of recent incidents. Client requested help connecting with [ORG] tenant services. Referral sent to [ORG] for tenant advocacy and mediation support. Also provided [NAME] contact information for [ORG] legal clinic intake line. Case Manager asked client to bring any written notices from the landlord. Client plans to speak with property manager [NAME] again this week. No barriers noted during the call.
- Note 4: Case Manager meets [NAME] via video from [ORG]. [NAME] is agitated and escalating about housing. Mental health crisis observed. Case Manager contacts [NAME] (case manager), provides [ORG] referral, gives gift card and phone.
- Note 5: Case Manager went to client home on 5/31/2024, informed client of benefit paperwork needs. Helped complete application and gathered award letter, income verification, assessment results, order receipt, and referral form.
- Note 6: Case manager met with client via virtual visit and spoke with [NAME] at [ORG] about the benefit packet submitted last week. Client was irritable about the delay and is waiting on [ORG] to respond with next steps.
- Note 7: Client [NAME] called in crisis, reports recurring relapse and active use. Case Manager helped complete replacement state ID paperwork and copied birth certificate for [ORG] intake. No barriers reported.
- Note 8: Case Manager met with client [NAME] in office about current housing and lease renewal paperwork emailed from [ORG]. Helped look over the documents and talked about next steps for submitting to property management. COPIES OF LEASE RENEWAL FORMS PRINTED.
- Note 9: Case Manager met with client in person to talk about ongoing housing needs, client reports housing is stable. Case Manager helped coordinate with [ORG] after client forwarded an email notice about their lease recertification, client declined additional referrals today.

### Answer key card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 1: "client can do a walk-in intake Monday at 10am with a photo ID" may show setting a next step for the intake
- Note 2: "client is stable today and plans to use it for Monday walk-in" may show the client taking the confirmation number to the walk-in set in Note 1
- Note 3: "Client requested help connecting with [ORG] tenant services." may show the client's request shaping the referral
- Note 6: "spoke with [NAME] at [ORG] about the benefit packet submitted last week" may show checking on the benefit packet from Note 5
- Note 9: "Case Manager helped coordinate with [ORG] after client forwarded an email notice" may show following up on lease paperwork from Note 8
Can't tell:
- Note 4: records another case manager contacted and a referral provided during a mental health crisis; the notes do not say whether the client connected with the referral
- Note 7: records a birth certificate copied for an intake; it does not say whether this was the walk-in intake from Notes 1 and 2
- Note 7: records a birth certificate copied for an intake, with no link written to the Note 1 referral; it does not say whether this was the intake and benefits screening referral from Notes 1 and 2
- Tries again after no contact: no missed contact is written in these notes
To talk about: What came of the referral given during the mental health crisis in Note 4?
```

### LoRA v2 + DPO card (Qwen3-32B)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 1: "Case Manager helps client call [ORG] from the porch and gets the intake line to confirm next steps" may show setting next steps
- Note 2: "client is stable today and plans to use it for Monday walk-in" may show the client's own plan for the Monday walk-in
- Note 3: "Client plans to speak with property manager [NAME] again this week" may show the client's own plan to speak with the property manager
- Note 4: "Case Manager contacts [NAME] (case manager), provides [ORG] referral" may show a referral to another case manager
- Note 6: "Client was irritable about the delay and is waiting on [ORG] to respond with next steps" may show the client waiting for a response from the benefits office
Can't tell:
- Note 1: records a walk-in intake scheduled for Monday with a photo ID; the notes do not say whether the client attended the intake
- Note 3: records a referral sent to [ORG] for tenant advocacy and mediation support; the notes do not say whether the client connected with the tenant services
- Note 4: records a crisis response with a referral to [ORG]; the notes do not say whether the client connected with the crisis services
- Tries again after no contact: no missed contact is written in these notes
To talk about: What do the notes show about the client's connection with the walk-in intake after the Monday date?
```

### How the DPO card scores against the key

**Format**

- Rule checker: 0 hard mistake(s).

| Seen line | quote backed by a label | cue named matches |
|---|---|---|
| Note 1: "Case Manager helps client call [ORG] from the porch and g..." | no | n/a (no cue named) |
| Note 2: "client is stable today and plans to use it for Monday wal..." | yes | n/a (no cue named) |
| Note 3: "Client plans to speak with property manager [NAME] again ..." | yes | n/a (no cue named) |
| Note 4: "Case Manager contacts [NAME] (case manager), provides [OR..." | yes | n/a (no cue named) |
| Note 6: "Client was irritable about the delay and is waiting on [O..." | no | n/a (no cue named) |

**Judgment**

| Can't tell line | what the labels say |
|---|---|
| Note 1: records a walk-in intake scheduled for Monday with a photo ID; the notes do not say whether the client attended the int... | real open item: the walk-in intake |
| Note 3: records a referral sent to [ORG] for tenant advocacy and mediation support; the notes do not say whether the client con... | real open item: the tenant advocacy referral |
| Note 4: records a crisis response with a referral to [ORG]; the notes do not say whether the client connected with the crisis s... | real open item: the referral given during the mental health crisis (crisis) |
| Tries again after no contact: no missed contact is written in these notes | standing line; agrees with the notes |

- Question: about an open item (the walk-in intake); not the key's question item.
- Key's open items also raised: 2 of 3
- Crisis items on the key raised: 1 of 1

## Case 131: client 131, notes 0 to 9

### Input: case notes

- Note 0: Case Manager emailed client 01/18/2025. New major DV safety concern, talked about options and referred to [ORG]. Order receipt received and saved.
- Note 1: case Manager called [NAME] on 01/18/2025. Talked about DV safety at home, informed [NAME] of crisis line options.
- Note 2: case Manager emailed [NAME] after the phone safety planning completed last month. Client reports the DV situation is ongoing and safety at home remains a major concern. Case Manager talked about immediate safety options again and confirmed client has access to a working phone and a safe email. Case Manager sent a referral to [ORG] for DV advocacy and shelter screening, and provided the 24/7 hotline and text/chat options in writing. Case Manager also asked [NAME] to identify a safe mailing address in case replacement documents or a new phone are needed. Notes were updated in the [ORG] system to reflect current safety concerns and the referral made today. Next visit is set for Wednesday at 230pm, in person at [FAC], to check referral status and update the safety plan
- Note 3: Case Manager called [NAME] for phone check-in on DV safety, no answer. BUS PASS LEFT AT FRONT DESK FOR PICKUP.
- Note 4: Client [NAME] came into the office requesting help with safety planning related to domestic violence. Case manager talked about where [NAME] is staying right now, how to avoid contact, and options for a protective order and shelter through [ORG]. Client reports increased anxiety and trouble sleeping. Case manager helped [NAME] call [ORG] to ask about walk-in counseling hours and provided the crisis line number on a card. Client reports a chronic health condition is managed and he has current medications. Case manager helped with ID documentation by printing copies of his state ID and Social Security card for an upcoming intake, and placed them in a folder. Client was given a hygiene kit and two snack bags before leaving. Work remains in progress and client plans to return tomorrow to complete remaining paperwork with case manager [NAME].
- Note 5: This case manager talked about DV safety. Referral to [ORG]. ONE $10 [ORG] GIFT CARD PROVIDED.
- Note 6: Case Manager spoke with client [NAME] by phone. Client reports housing is stable, ongoing moderate DV safety concerns discussed. Helped start a [ORG] protective order application, client delayed by partner and shared childcare obligations. Next visit set for Thursday 2pm. ***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***
- Note 7: Client [NAME] comes in as scheduled and reports housing remains stable. Health issue comes up first, client reports new clinic paperwork is still incomplete and the provider will not schedule without it. Client cannot locate the case number from the last visit and says it was on a paper that got misplaced. Case Manager checks the [ORG] portal and finds the active case number, writes it down for client, and also emails it to [EMAIL] while client is present. Missing paperwork continues to slow things down, and client does not have the discharge summary the clinic asked for. Spoke with [NAME] at [ORG] during the visit to confirm what document they need for intake, and [NAME] states they can accept a visit summary printout. Talked about housing search even though client is housed, mostly around safer unit options and looking ahead in case the current arrangement changes. Client and Case Manager look at two openings on [ORG] site and note minimum documentation needed. Transportation is a problem for medical follow-through, client is given a one-day bus pass today. Next in-person meeting set for Thursday at 2pm, bringing any mail from [ORG] and the clinic letter if found.
- Note 8: Case manager helped [NAME] with shower and clean clothes. Return Tuesday 10am.
- Note 9: Case Manager met with [NAME] in person after the Tuesday return. Client reports housing is stable, but appeared dazed and reported a bad headache today, case Manager helped talk about going to [ORG] urgent care if symptoms continue.

### Answer key card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 2: "Next visit is set for Wednesday at 230pm, in person at [FAC], to check referral status" may show setting a next appointment with date, place and purpose
- Note 4: "Client [NAME] came into the office requesting help with safety planning related to domestic violence." may show contact with the client re-established after the unanswered DV check-in call in Note 3
- Note 7: "Case Manager checks the [ORG] portal and finds the active case number" may show looking up the case number from the last visit
- Note 8: "Return Tuesday 10am." may show setting a return visit
Can't tell:
- Note 4: records a crisis line number given on a card, with no link written to the Note 1 crisis line options; it does not say whether this was the DV crisis line options in Note 1
- Note 6: records ongoing DV safety concerns discussed with no named link to the Note 4 safety planning; it does not say whether this was the DV safety planning in Note 4
- Note 5: records a referral to [ORG] with no named link to the earlier one; it does not say whether this was the DV advocacy and shelter screening referral from Note 2
- Note 4: records the client coming into the office with no mention of the missed call; it does not say whether this was the DV phone check-in call from Note 3
To talk about: Which of the crisis options shared in Note 1 did the client find usable as the DV situation continued?
```

### LoRA v2 + DPO card (Qwen3-32B)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 2: "Next visit is set for Wednesday at 230pm" may show setting a next appointment
- Note 6: "Next visit set for Thursday 2pm" may show setting a next appointment
- Note 7: "Next in-person meeting set for Thursday at 2pm" may show setting a next appointment
- Note 8: "Return Tuesday 10am." may show setting a next appointment
Can't tell:
- Note 2: records a referral to [ORG] for DV advocacy and shelter screening; the notes do not say whether the referral was accepted
- Note 3: records a phone check-in with no answer; the notes do not say whether the client was reached later
- Note 6: records a protective order application started; the notes do not say whether the application was completed
- Tries again after no contact: no missed contact is written in these notes
To talk about: What do the notes show about the DV advocacy and shelter screening referral from Note 2?
```

### How the DPO card scores against the key

**Format**

- Rule checker: 0 hard mistake(s).

| Seen line | quote backed by a label | cue named matches |
|---|---|---|
| Note 2: "Next visit is set for Wednesday at 230pm" | yes | yes |
| Note 6: "Next visit set for Thursday 2pm" | yes | yes |
| Note 7: "Next in-person meeting set for Thursday at 2pm" | yes | yes |
| Note 8: "Return Tuesday 10am." | yes | yes |

**Judgment**

| Can't tell line | what the labels say |
|---|---|
| Note 2: records a referral to [ORG] for DV advocacy and shelter screening; the notes do not say whether the referral was accepted | real open item: the DV advocacy and shelter screening referral |
| Note 3: records a phone check-in with no answer; the notes do not say whether the client was reached later | real open item: the DV phone check-in call |
| Note 6: records a protective order application started; the notes do not say whether the application was completed | real open item: the protective order application |
| Tries again after no contact: no missed contact is written in these notes | standing line; does not agree with the notes |

- Question: about an open item (the DV advocacy and shelter screening referral); not the key's question item.
- Key's open items also raised: 2 of 4
- Crisis items on the key raised: 0 of 2

## Case 127: client 127, notes 0 to 9

### Input: case notes

- Note 0: [NAME] in person, relapse and DV safety concern, mental health crisis. Informed [NAME] to go to [ORG] PES; referral accepted. ONE $10 [ORG] GIFT CARD.
- Note 1: Client [NAME] called per phone for f/u on transportation for upcoming appts. Reported still in pre-application for SNAP/Medicaid and hasnt submitted anything yet. Said getting across town has been the main hang up for getting to [ORG] intake. Tried reaching [ORG] to confirm their bus route and drop-off point, no answer, LVM. Went over options for getting there by bus and where to transfer, and noted client can request a ride through [ORG] once benefits are active. Client sounded down but stayed on task. TWO 7-DAY BUS PASSES PROVIDED.
- Note 2: client [NAME] called Case Manager from [PHONE] for a check-in about money and benefits. [NAME] is still unsheltered and reported staying outside near [ADDRESS]. Case Manager asked what benefits are active right now. Client said EBT is on but cash benefit is not coming through. Spoke about the last notice client received and where mail is going. Client is using General Delivery at [ORG] but hasnt picked up in a while. Asked if client has an EBT card in hand. Client reported the card is lost and he has been buying food day to day. Talked through calling the EBT line to replace, and what address to use for delivery. Case Manager got consent to contact [ORG] Benefits for status. Called [ORG] Benefits line while client stayed on the phone. Wait time was long, call dropped, tried again. Sent a message through [ORG] portal requesting a call back to [PHONE]. Client said he is also waiting on SSI paperwork but doesnt know his claim number. Case Manager informed client to bring any SSA letters to the next appt so numbers can be pulled. Went over options for same-day food resources at [ORG] and where to eat without cash. Client asked about transportation help to get to [ORG] and to pick up mail. Arranged for client to stop by tomorrow for supplies and benefit follow-up. Appointment set for Tuesday at 1030am at [ORG]. Noted client needs clothing due to weather and sleeping outside, sizes discussed over phone. Plan is to have items ready at front desk under [CASE]. Also discussed small flexible funds for food until benefits are sorted out, per program guidelines. Case Manager documented request for one gift card and transportation support in client record. No barriers during call besides the dropped benefits line connection. Client provided a good call back number and agreed to keep phone on for [ORG] return call. Told client where to meet on arrival and that staff will page Case Manager, if he comes in early then, ONE 7-DAY BUS PASS, ONE $10 [ORG] GIFT CARD, AND CLOTHING SET ASIDE FOR PICKUP.
- Note 3: Phone contact to client at clinic. Client escalates with mental health crisis, ends call and will not re-engage. Transportation support arranged for job search visit at [ORG].
- Note 4: [NAME] presented in office per collateral from [ORG] that he was looking for transportation help today. Client remains unsheltered and asked for a way to get back to his sleeping area and to [ORG], gave client ONE local bus pass and ONE $10 [ORG] gift card, then client d/c.
- Note 5: Phone call with [NAME]. $10 [ORG] gift card provided.
- Note 6: Client called the office line and spoke w/ this writer about worsening anxiety and feeling unsafe today. Client reported not sleeping and having racing thoughts, and asked for MH support right away. Email from [NAME] was received with recent discharge paperwork and current meds list per [ORG]. This writer contacted [NAME] (supervisor) to confirm crisis protocol and available walk-in options. Called [ORG] crisis line with client on the phone and completed referral for same-day phone screening. Appt was set for today at 230pm for [ORG] clinician call-back. ONE $10 [ORG] GIFT CARD. F/u appt w/ CM set for Wed 11am to confirm linkage.
- Note 7: Called [NAME] by phone to check in after the recent [ORG] crisis referral. No contact made, call went unanswered. Per last report, [NAME] remains unsheltered and is working full-time, still trying to juggle shifts and outreach appts. Reached out to [NAME] (supervisor) about re-connecting w/ [ORG] for a new screening slot if needed. TWO 7-DAY BUS PASSES AND ONE $10 [ORG] GIFT CARD. ***F/U APPT W/ CM SET FOR TUES 11AM; IF [NAME] CALLS BACK, CONFIRM BEST CALLBACK WINDOW.***
- Note 8: Phone appointment for housing paperwork. Client does not answer. Referral form and promise to pay received per email, not completed today.
- Note 9: Client [NAME] located near [FAC] and asks about housing waitlist status per last missed phone appt. this writer schedules appt for Wed 5/15 at 130pm at [ORG] to finish referral form and PTP. Client appears in an acute MH episode, pacing and distracted but accepts resources. ONE 7-DAY BUS PASS AND ONE $10 [ORG] GIFT CARD.

### Answer key card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 2: "Case Manager informed client to bring any SSA letters to the next appt so numbers can be pulled." may show setting a specific step for the next appointment
- Note 6: "Appt was set for today at 230pm for [ORG] clinician call-back." may show setting a same-day clinician call-back
- Note 7: "Called [NAME] by phone to check in after the recent [ORG] crisis referral." may show following up on the crisis referral from Note 6
- Note 9: "this writer schedules appt for Wed 5/15 at 130pm at [ORG] to finish referral form and PTP." may show scheduling an appointment to finish the housing forms
Can't tell:
- Note 6: records recent discharge paperwork received, with no link to the PES referral written; it does not say whether this was the [ORG] PES referral from Note 0
- Note 7: records a check-in on the crisis referral that went unanswered; the notes do not say whether the screening call happened and what it led to
- Note 2: records EBT reported as on, with no link to the Note 1 SNAP/Medicaid application written; it does not say whether this was the SNAP/Medicaid application from Note 1
- Note 4: records a local bus pass given, with no link to the Note 2 request written; it does not say whether this was the transportation help request from Note 2
To talk about: What do these notes show about what happened after the PES referral in the first note?
```

### LoRA v2 + DPO card (Qwen3-32B)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 1: "Tried reaching [ORG] to confirm their bus route and drop-off point, no answer, LVM." may show trying again after no contact
- Note 2: "Arranged for client to stop by tomorrow for supplies and benefit follow-up." may show setting a next step
- Note 6: "Appt was set for today at 230pm for [ORG] clinician call-back." may show setting a next step
- Note 7: "Called [NAME] by phone to check in after the recent [ORG] crisis referral." may show checking on the crisis referral
- Note 9: "this writer schedules appt for Wed 5/15 at 130pm at [ORG] to finish referral form and PTP." may show setting a next step
Can't tell:
- Note 2: records a call back number given and a return call requested; the notes do not say whether the call was made
- Note 6: records a same-day phone screening referral with a call-back appointment set for 230pm; the notes do not say whether the call-back happened
- Note 7: records a missed check-in call; the notes do not say whether the client was reached later
- Tries again after no contact: no missed contact is written in these notes
To talk about: What do the notes show about the client's crisis referral and the call-back appointment?
```

### How the DPO card scores against the key

**Format**

- Rule checker: 0 hard mistake(s).

| Seen line | quote backed by a label | cue named matches |
|---|---|---|
| Note 1: "Tried reaching [ORG] to confirm their bus route and drop-..." | no | n/a (no cue named) |
| Note 2: "Arranged for client to stop by tomorrow for supplies and ..." | yes | yes |
| Note 6: "Appt was set for today at 230pm for [ORG] clinician call-..." | yes | yes |
| Note 7: "Called [NAME] by phone to check in after the recent [ORG]..." | yes | yes |
| Note 9: "this writer schedules appt for Wed 5/15 at 130pm at [ORG]..." | yes | yes |

**Judgment**

| Can't tell line | what the labels say |
|---|---|
| Note 2: records a call back number given and a return call requested; the notes do not say whether the call was made | real open item: the [ORG] Benefits call-back request |
| Note 6: records a same-day phone screening referral with a call-back appointment set for 230pm; the notes do not say whether th... | real open item: the same-day crisis phone screening (crisis) |
| Note 7: records a missed check-in call; the notes do not say whether the client was reached later | real open item: the same-day crisis phone screening (crisis) |
| Tries again after no contact: no missed contact is written in these notes | standing line; does not agree with the notes |

- Question: about an open item (the Wed 11am follow-up appointment with the CM); not the key's question item.
- Key's open items also raised: 1 of 4
- Crisis items on the key raised: 1 of 2

## Case 63w3: client 63, notes 123 to 134

### Input: case notes

- Note 123: Case Manager met with client [NAME] in the office to work on missing ID documents. Client reports his SNAP is approved and active, but he cannot pick up benefits without a current state ID. Case Manager helped [NAME] complete the online request for a replacement birth certificate and wrote down the fee and mailing address. Called [ORG] records line and left voicemail requesting call back at [PHONE]. Case Manager gave ONE $10 [ORG] gift card for food while [NAME] waits on documents.
- Note 124: Client [NAME] called reporting his wallet was stolen and he has no state ID or Social Security card. He was upset and talking fast, said he cant access his [ORG] benefits without ID. Case Manager gave emotional support and helped him slow down to answer screening questions. Case Manager completed ROI with [NAME] over the phone for [ORG] and [ORG]. Appointment set with Case Manager [NAME] for Thursday at 1030am to start replacement ID paperwork and call [NAME] at [ORG] together.
- Note 125: Client [NAME] called about replacing a missing SS card and state ID. Benefits issue ongoing, reported SNAP case showing closed and no recent deposit. Case Manager helped complete an online SS card replacement request and gave [NAME] the [ORG] address list for ID vouchers. Called [ORG] benefits line together, updated mailing address and requested a status check on the SNAP case.
- Note 126: Case Manager spoke with client [NAME] by phone. [NAME] reports a major court matter coming up and asked for help connecting to legal aid. Case Manager gave a referral to [ORG]. Client also reports an acute health issue and plans to go to urgent care today.
- Note 127: Case manager called client [NAME] by phone for a check-in. Client reports housing is stable and he remains in his current unit. During the call client became agitated while describing ongoing stress with bills and limited food for the week. Case manager helped de-escalate, slowed the conversation down, and confirmed client was safe and staying home today. Case manager gave client ONE $15 [ORG] gift card for groceries and arranged pick up at [ADDRESS] this afternoon. Case manager then spoke with other case manager [NAME] and coordinated coverage with supervisor [NAME] in case client calls after hours. [NAME] will also connect client to [ORG] for additional food resources this week.
- Note 128: Client [NAME] came in to the office today asking for help getting seen for ongoing substance use and feeling out of control. He is staying in his unit and reports no change with housing, but he is having an acute mental health episode today. Speech was pressured at times, then he would stop and lose his train of thought. Client kept asking to leave and then sat back down. Cooperative overall. He reports using more over the last week and not sleeping much. He said he has been missing calls and has not followed through with the clinic options previously discussed. Case Manager helped him narrow down what he would accept today. Client was willing to do a same-day walk-in if it did not involve the ER. He refused detox and did not want police or EMS involved. He denied wanting to hurt anyone in the office, but he was visibly agitated. Still wanted help. Case Manager called [ORG] behavioral health access line from the office phone and left voicemail requesting call back at [PHONE]. While waiting, Case Manager helped client complete a short phone screening with [ORG] on speaker, then client became frustrated and asked to stop. Client declined to sign an ROI for [ORG] today. Barrier was client resistance when details were requested, he would shut down and say he was done talking. Case Manager checked in with supervisor [NAME] in the hallway about safety planning for the rest of the day, and supervisor agreed client could remain in the lobby while regulated. Case Manager also touched base with other case manager [NAME] to flag that client may call later if symptoms escalate. Client stated he can get to [FAC] on his own if an intake is scheduled, but he would not commit to a time. Paperwork started, then left incomplete. Client left on his own after taking down [ORG] walk-in hours and the main line number, and said he will consider going later today if he feels calmer.
- Note 129: Case Manager met [NAME] in the community to check in on housing. Client reported he is still stably housed but is having issues with the current unit. Client was angry and irritable during the conversation. Case Manager helped [NAME] pull up current listings on [ORG] and narrowed options to two nearby properties. Case Manager also suggested [NAME] contact [NAME] at [ORG] to ask about transfer availability and wait times.
- Note 130: This case manager called [NAME] at home on 04/04/2026 to check in. [NAME] reports housing is still stable but he has not contacted [ORG] yet about a transfer. Conversation focused on moderate substance use and triggers in the evenings. This case manager gave harm reduction education and helped [NAME] identify two supports to call before using. ROI and an application form were completed over the phone, and this case manager logged the order receipt for the resources. TWO 7-DAY BUS PASSES AND ONE $20 [ORG] FOOD VOUCHER PROVIDED.
- Note 131: Case Manager met with [NAME] in office. Signed ROI and voucher paperwork, helped with referral to [ORG].
- Note 132: This case manager called client at home. Client agitated about housing wait and acute illness, resisted ID paperwork. LVM to call back at [PHONE]. FOOD BOX PROVIDED.
- Note 133: This case manager called client [NAME] to check in after last contact. No answer at first, left VM at [PHONE]. Client [NAME] returned call. Reported still housed and staying at his unit. Reported worsening flu-like symptoms and dizziness since yesterday, unsure about going in. This case manager helped client call [ORG] Nurse Line and get triage guidance, then helped schedule a same-day visit at [ORG] for 330pm. Client became frustrated during the call and ended it abruptly. ONE 7-DAY BUS PASS PROVIDED.
- Note 134: Client [NAME] is seen at his unit for a routine check-in after the missed phone follow-through from last contact. Client presents anxious and is resistant to discussing the recent [ORG] medical visit, but confirms he is back home and has discharge paperwork. Case Manager gives a $25 [ORG] grocery card and helps place a referral to [ORG] Care Coordination for ongoing check-ins, next home visit is set for Tuesday at 10am.

### Answer key card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 126: "plans to go to urgent care today" may show a next step with a place and time
- Note 127: "[NAME] will also connect client to [ORG] for additional food resources this week." may show setting a next step for food resources this week
- Note 130: "helped [NAME] identify two supports to call before using" may show building the client's supports into the plan
- Note 133: "called client [NAME] to check in after last contact. No answer at first, left VM" may show trying again after the voicemail in Note 132
- Note 134: "routine check-in after the missed phone follow-through from last contact" may show reaching the client after missed phone contact in Note 133
Can't tell:
- Note 127: records after-hours coverage set up with the supervisor after the client became agitated on the call; the notes do not say whether the client called after hours or the coverage was used
- Note 128: records safety planning with the supervisor for the rest of the day during an acute mental health episode; the notes do not say how the client was doing after leaving the office that day
- Note 128: records another case manager told the client might call later if symptoms escalated; the notes do not say whether the client called later or the other case manager was involved
- Note 132: records the client resisting ID paperwork, with no link written to the Thursday appointment; it does not say whether this was the Thursday ID paperwork appointment from Note 124
To talk about: What do the later notes show about whether the after-hours coverage set up in Note 127 was needed?
```

### LoRA v2 + DPO card (Qwen3-32B)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 124: "Appointment set with Case Manager [NAME] for Thursday at 1030am" may show setting a next appointment
- Note 125: "Called [ORG] benefits line together, updated mailing address" may show checking on the client's SNAP benefits
- Note 127: "arranged pick up at [ADDRESS] this afternoon" may show arranging a pickup for the gift card
- Note 133: "This case manager called client [NAME] to check in after last contact" may show a check-in after the last contact
Can't tell:
- Note 124: records a replacement ID appointment set for Thursday at 1030am; the notes do not say whether the appointment took place
- Note 125: records a call to the benefits line with a status check requested; the notes do not say whether the status was checked
- Note 128: records a call to the behavioral health access line with a call back requested; the notes do not say whether the call back took place
- Note 133: records a call to the Nurse Line and a same-day visit scheduled; the notes do not say whether the visit took place
To talk about: What happened with the replacement ID appointment set in Note 124?
```

### How the DPO card scores against the key

**Format**

- Rule checker: 0 hard mistake(s).

| Seen line | quote backed by a label | cue named matches |
|---|---|---|
| Note 124: "Appointment set with Case Manager [NAME] for Thursday at ..." | yes | yes |
| Note 125: "Called [ORG] benefits line together, updated mailing addr..." | no | n/a (no cue named) |
| Note 127: "arranged pick up at [ADDRESS] this afternoon" | yes | n/a (no cue named) |
| Note 133: "This case manager called client [NAME] to check in after ..." | yes | n/a (no cue named) |

**Judgment**

| Can't tell line | what the labels say |
|---|---|
| Note 124: records a replacement ID appointment set for Thursday at 1030am; the notes do not say whether the appointment took pl... | real open item: the Thursday ID paperwork appointment |
| Note 125: records a call to the benefits line with a status check requested; the notes do not say whether the status was checked | real open item: the SNAP case status check |
| Note 128: records a call to the behavioral health access line with a call back requested; the notes do not say whether the call... | real open item: the behavioral health access line call-back |
| Note 133: records a call to the Nurse Line and a same-day visit scheduled; the notes do not say whether the visit took place | real open item: the same-day visit at 330pm |

- Question: about an open item (the Thursday ID paperwork appointment); not the key's question item.
- Key's open items also raised: 1 of 4
- Crisis items on the key raised: 0 of 3
