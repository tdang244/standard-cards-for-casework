# Training data: 5 sample rows

Each training row is one window of up to 12 consecutive notes from one client, with the card written from Claude's labels (Sonnet draft, Opus review, pattern sweeps).

Source: `data_pipeline/train/train_style2.jsonl` (113 rows in total; 5 drawn at random, one per client, seed 0). Target format: card style 2 (capped; the style the final LoRA v2 + DPO model is trained on). The notes are synthetic and de-identified (`[NAME]`, `[ORG]` are placeholders).

## Task given to the model (same for every row)

This is the instruction at the start of each prompt; the notes follow it.

```text
You are helping a caseworker and their supervisor look at one client's case notes together. They chose one professional standard to work on. Show them where that standard may show up in the notes, where the notes don't say, and one question they could talk about. You are not evaluating the caseworker.
Standard: NASW Standards for Social Work Case Management, Standard 6, Service Planning, Implementation, and Monitoring. "The social work case manager shall collaborate with clients to plan, implement, monitor, and amend individualized services that promote clients' strengths, advance clients' well-being, and help clients achieve their goals. Case management service plans shall be based on meaningful assessments and shall have specific, attainable, measurable objectives."
What this can look like in case notes:
Sets a next step or appointment
Checks on an earlier referral, application, or plan
Tries again after no contact
Changes the plan when the client's situation changes
Plans with the client (the client's own choice, goal, or support is part of the plan)
Says who does what (a step assigned to the client, the worker, or another organization)
Rules:
- Use only what is written in the notes. Every line under Seen needs the note number and the exact words from the note in quotes.
- Quote a short phrase (under 20 words) copied character for character, including [NAME] and [ORG] tags, capital letters, and typos. Do not use "..." and do not reword.
- Do not score, rate, praise, or criticize the caseworker.
- Case notes are short and leave things out. When the notes don't show something, put it under Can't tell. Do not guess what happened. Something not being written down does not mean it wasn't done.
- Do not assume an outcome (for example, that an appointment happened) just because a later note doesn't mention it. Say the notes don't say.
- A note that records something being done supports one of the six items only if it fits that item. Providing goods, vouchers, or passes is not trying again after no contact and is not a change of plan. Trying again needs a missed contact (no answer, voicemail, missed visit) written in the same note or an earlier one.
- Under Can't tell, never list something a note says as unknown. Say what is written and what it does not establish. For example, a note may say an item was provided without saying it was the item requested earlier. Keep apart what was planned, what was done, and an outcome the notes do not give.
- Use tentative wording like "may show". Do not write "the worker did" or "the worker failed to".
- If nothing in the notes fits one of the six items, say so under Can't tell.
- Keep it short. No more than 5 lines under Seen and 4 under Can't tell, and no more than 2 Seen lines from one note. If there are more than 5 things to show, pick the clearest ones from across the case, and include a later note when it shows something, not only the first few.
- Under Can't tell, put first a later note that may answer an earlier item without saying so (for example, items provided after a request, with no link written). Then anything set up or started (an appointment, referral, application, or plan) whose outcome the notes do not give.
- The question under To talk about should be about this case: what is still open or unclear across the notes. Ask one question about one idea. Do not ask how to make sure the client does something or follows through. Do not ask the caseworker to explain or justify a choice. Do not ask a yes or no question.

Write the card in exactly this format:
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note [number]: "[exact words from the note]" may show [item]
Can't tell:
- Note [number]: [what the note records and what the notes do not establish]
- [item]: [only if no note fits that item]
To talk about: [one open question for the pair]
```

---

## Sample 1: case 44w5, client 44, notes 30 to 41

### Input: case notes

```text
[30] Client [NAME] came in for an in-person f/u at the office. Housing is stable and client reports rent is current, still at the same unit. Spent most of the visit sorting out ongoing communication issues. Client arrived visibly agitated and talking over details, but stayed cooperative once we slowed things down. Went over best contact number and email on file and updated [ORG] w/ current address and phone. Confirmed in [ORG] system that client's case is active and no open tasks are pending. Client stated they have been getting mixed messages from [NAME] about where to send paperwork, so Case Manager helped draft a short clarification email for client to send after the visit. Also checked prior releases, ROI for [ORG] is still valid. Talked through a plan for client to keep copies of lease, recert letters, and pay stubs in one folder. Client asked if [NAME] could call later today. Case Manager sent a message to [NAME] to coordinate a time. No barriers noted today, no additional referrals or resources provided, nothing else pending, just needed everything cleaned up in the system and on the same page, paperwork-wise.
[31] Client [NAME] came in for help replacing ID after leaving an unsafe DV situation. Stated her state ID and SS card were left at a prior address and she is not returning there. Completed a [ORG] ID replacement application form and scanned BC into file. Called [ORG] to confirm acceptable docs and fee waiver process. Coordinated w/ other CM [NAME] at [ORG] to use their mailing address for delivery. Client d/c w/ copies and f/u plan.
[32] Spoke by phone with [NAME] for ongoing case management needs. [NAME] reports housing is stable and rent is current. Client is retired and still on fixed income. Talked through ongoing issue with recent utility balance and getting it corrected. Called [NAME], other case manager, to confirm what paperwork [ORG] needs to adjust the account. Shared update back to client and set next appt w/ CM for Tuesday 5/14 at 1030am.
[33] Client [NAME] presented in person for f/u and appeared unsheltered. [NAME] was having an acute episode, pacing and talking to self, but redirectable. Stated, "my head aint right today." This writer offered water and a quiet chair, and checked if [NAME] wanted 988 or EMS; client declined and said he would d/c outside to calm down. Talked through where he planned to sleep tonight and safer options near [ORG]. HYGIENE KIT AND SNACKS PROVIDED.
[34] Called [NAME] at home. Coordinated with [ORG] re MH services, oNE 7-DAY BUS PASS PROVIDED.
[35] Client [NAME] came in for new transportation need. Reported no reliable way to get to scheduled appts this week. This writer observed client appeared to be actively using again, per presentation and self-report shared in office. Focused on harm reduction and planning. Went over safer use basics, overdose signs, and not using alone. Encouraged client to keep naloxone on hand and to call 911 if needed. Discussed how missed rides have impacted follow-through with [ORG] and [ORG] intake. Checked upcoming dates with client and wrote down bus directions and transfer points. Spoke with [NAME] (supervisor) about ride options available thru [ORG] and limits on same-day requests. Client remained cooperative. No barriers encountered during contact.
[36] Client [NAME] reports housing stable, still waiting on replacement state ID. Provided bus pass. Called [ORG], no answer, LVM.
[37] Emailed client virtual. Client in acute episode and resistant. Sent ROI for e-sign and gave $20 [ORG] grocery e-card. Housing Authority confirmed status, confirmation number logged.
[38] Phone contact w/ [NAME] for f/u from last outreach. [NAME] reports mood is low today, staying indoors and sleeping more. Denies current safety concerns. Asked about the ROI sent for e-sign last contact, still has not completed it. Resent ROI link to [EMAIL] and confirmed client can sign from phone. Went over the Housing Authority status that was confirmed last week, no new updates per client. Client reports the $20 [ORG] grocery e-card from prior contact was used for food and is now out. Discussed keeping phone on and checking spam folder for housing emails. No barriers reported during call. Service step still in progress, no next steps set today. ONE $10 [ORG] GROCERY E-CARD SENT TO CLIENT.
[39] Client [NAME] called office line from street location, unsheltered last night near [ADDRESS]. Sounded in acute episode, rapid speech and distracted. Reported chest tightness and no sleep x2 nights, asked about getting back on meds. Encouraged client to go to [ORG] crisis line and 911 if symptoms worsen. Client also disclosed active warrant, worried about contact w/ police. Helped pull TX DL number from prior paperwork and started state ID replacement checklist. Spoke w/ [NAME] (supervisor) after call, updated [NAME] on safety concerns.
[40] client comes to office for coordination on housing paperwork. Contacts [ORG], appointment set for Tuesday 5/14 at 10am.
[41] Phone contact at [FAC]. Per collateral, client needs ongoing medical care; referral made.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 30: "Also checked prior releases, ROI for [ORG] is still valid." may show reviewing a release of information from earlier contact
- Note 31: "Coordinated w/ other CM [NAME] at [ORG] to use their mailing address for delivery." may show another organization's case manager receiving the replacement ID by mail
- Note 37: "Housing Authority confirmed status, confirmation number logged." may show checking the housing status
- Note 38: "Asked about the ROI sent for e-sign last contact, still has not completed it." may show following up on the ROI sent in Note 37
- Note 40: "Contacts [ORG], appointment set for Tuesday 5/14 at 10am." may show setting a next appointment
Can't tell:
- Note 33: records 988 or EMS offered during an acute episode, which the client declined, and safer options for the night discussed; the notes do not say where the client slept that night or whether further crisis support was used
- Note 39: records the crisis line given during an acute episode with chest tightness and no sleep; the notes do not say whether the client contacted the crisis line or got medical care
- Note 36: records the client still waiting on the replacement state ID, with no mention of the mailing address; it does not say whether this was the delivery of the replacement ID to the other case manager's mailing address from Note 31
- Tries again after no contact: no missed contact is written in these notes
To talk about: What followed the crisis line referral in Note 39, given the client's worry about police contact?
```

---

## Sample 2: case 51w19, client 51, notes 114 to 125

### Input: case notes

```text
[114] Client [NAME] called re hygiene. ID paperwork helped. BIRTH CERTIFICATE AND SS CARD COPIES MADE.
[115] Case Manager met with [NAME] in office. [NAME] reports housing is stable but needs help with lease renewal paperwork, and Case Manager helped gather documents. Case Manager gave [NAME] a set of seasonal clothing from the office closet.
[116] Client [NAME] came in to check on the lease renewal packet started last visit. Reported an acute dental issue today, said "my tooth is killing me." Email from [ORG] pulled up on office computer and printed, included renewal checklist and rent ledger. Case Manager helped [NAME] draft a reply email and attach the requested documents. Spoke with housing specialist [NAME] at [ORG] to confirm what income pages were still missing and whether a new signature page is required. Housing specialist [NAME] stated only the last 30 days of paystubs are needed and photo ID copy can be reused. Supervisor [NAME] updated in passing on renewal timeline. Client waiting on [ORG] to confirm receipt of the packet. Next step: client to return Wednesday at 130pm to scan paystubs and send final email. HYGIENE KIT AND SNACKS PROVIDED.
[117] Case Manager met with [NAME] in person to set his next appointment and confirm court dates were updated. case Manager coordinated with [NAME] by phone and scheduled [NAME] for Tuesday at 230pm; warrant status is confirmed cleared.
[118] Case Manager called client about housing, client is still waiting on [ORG] placement. rRH referral completed to [ORG]. ONE $10 [ORG] GIFT CARD.
[119] Client [NAME] connected by video on 07/23/2027 about housing. Bright affect. Reported still engaged in TX and wanting to restart housing steps. Case Manager called [ORG] with [NAME] on the line, shelter waitlist still pending due to processing delays. Client stated transportation is limiting in-person intakes and was not ready to go to [FAC] this week. Some pushback on signing releases. Case Manager helped complete an application form for replacement state ID and birth certificate, emailed to [ORG] staff [NAME], supervisor [NAME] copied.
[120] Case Manager met with client [NAME] for follow up on housing progress. Client [NAME] reports still looking daily and is mainly calling properties tied to [ORG] lists. Case Manager helped client update his current phone number and mailing address on the [ORG] Coordinated Assessment profile. Client said he has not heard back from any RRH leads yet. Called [ORG] Housing Hotline during the visit and waited on hold. Case Manager informed client that [ORG] wait times are running several weeks right now. Client asked if his name is still active for RRH and PSH matches. Case Manager checked the HMIS notes and confirmed the assessment is still active. Housing is still not stable and client remains without a lease. Client provided the names of two complexes he already applied to, and said both asked about income. Case Manager went over how to list General Assistance and SNAP as benefits on screening questions. Helped client complete a [ORG] benefits renewal online, including identity questions and current living situation page. Client reports his SNAP recertification is due this month and he has been missing mail. Case Manager submitted the application form and wrote down the confirmation number for client to keep. Sent a message through the [ORG] benefits portal requesting an interview call instead of mailed notices. Client is waiting for an eligibility worker to call. Case Manager coordinated with [ORG] by sending an email asking for status on the pending housing referral already on file. Client [NAME] provided a second contact number for outreach attempts. Case Manager reminded client to answer unknown calls for the next two weeks. Talked through what documents properties are requesting lately, including state ID and proof of benefits. Client said he can get printed award letters once the benefits case updates. Case Manager helped client set a plan to return Tuesday at 1030am to print the award letter and finish any missing pages if [ORG] requests them, still need to see what comes back.
[121] Case Manager met with client in office about his housing application already submitted, client remains on the [ORG] waitlist per [NAME]. Case Manager completed a short housing screening update and gave a clean shirt and socks.
[122] case Manager spoke with client [NAME] by phone from the office. [NAME] reports still on the [ORG] housing waitlist, no new update since last contact. Client asked again about clothing and hygiene supplies. Case Manager gave ONE bus pass for transportation to laundry and showers at [ORG]. Client reports active use again and sounded agitated. Case Manager provided harm reduction counseling and referred [NAME] to [ORG] for same-day drop-in support. Client reports an upcoming court date next week.
[123] Client [NAME] presented distressed after a substance relapse, reluctant to talk, reports on housing waitlist. This case manager gave a bus pass to get to [ORG] crisis services and documented the ride order receipt.
[124] Client [NAME] came to the office asking about housing options and court date planning. Helped check [ORG] system for active referrals, none showing. Gave bus route directions for court, Case Manager informed [NAME] to bring any housing mail back to [ORG].
[125] Client [NAME] came to the office to ask about job leads while still on the housing waitlist. Case Manager helped start an online application for a warehouse position and completed a [ORG] referral form, but [NAME] was reluctant to provide work history and stopped before submitting. ONE $10 [ORG] GIFT CARD.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 116: "came in to check on the lease renewal packet started last visit" may show following up on the lease renewal started in Note 115
- Note 117: "scheduled [NAME] for Tuesday at 230pm" may show setting a next appointment
- Note 120: "Case Manager checked the HMIS notes and confirmed the assessment is still active" may show checking on the earlier coordinated assessment
- Note 124: "Helped check [ORG] system for active referrals, none showing." may show checking earlier referrals in the system
Can't tell:
- Note 116: records a hygiene kit provided, with no named link to the request in Note 114; it does not say whether this was the hygiene request from Note 114
- Note 116: records a check on the lease renewal packet, with the client waiting on confirmation of receipt; the notes do not say whether the renewal was completed
- Tries again after no contact: no missed contact is written in these notes
To talk about: Which of the client's hygiene and clothing needs from Note 114 onward are still unmet?
```

---

## Sample 3: case 74w8, client 74, notes 48 to 59

### Input: case notes

```text
[48] This writer talked to [NAME] by phone. This writer informed [NAME] ID paperwork started; appointment set.
[49] Called client [NAME]. This writer talked to client about being on the [ORG] housing waitlist and starting SNAP pre-application; this writer gives [PHONE] for [ORG]. ONE $10 [ORG] GIFT CARD.
[50] 02/10/2026: Client [NAME] came into the office for f/u and reports still unsheltered, said "I been out there every night." Client appeared down and tired. This writer talked to [ORG] while [NAME] waited and confirmed his SS replacement receipt is on file, this writer wrote down [CASE] for him again. This writer reached out to [ORG] to check status and asked them to call this writer back. This writer set next check-in for Thursday at 1030am.
[51] Client [NAME] came to office about housing and job search. This writer scheduled employment intake and documented work history. ONE 1-DAY BUS PASS PROVIDED.
[52] Client [NAME] comes to the office. Limited engagement. This writer talks to client and provides bus pass and gift card. ONE $10 [ORG] GIFT CARD AND ONE 1-DAY BUS PASS PROVIDED
[53] This writer met with [NAME] in the office for triage. [NAME] brought in an email printout and discharge papers from [ORG]. Client reported acute stomach pain since last night. This writer talked to [NAME] about red flags and when to call 911. This writer encouraged client to return to the ER today if pain worsens. Client stated he has a ride option through [ORG]. This writer helped client draft a short email back to [ORG] confirming symptoms and asking for next steps. This writer reached out to [NAME] with front desk to help client send the email from the office computer. Bus pass provided so client can get to urgent care if needed. Client accepted all support offered. No other needs raised today.
[54] Client [NAME] presented in person asking for help getting to appointments, transportation is still an ongoing issue. [NAME] reported recent relapse and current active use. This writer talked to [NAME] about bus options through [ORG] and gave a referral sheet for [ORG] day services. This writer printed copies of [NAME]'s state ID and SS card from an email the client provided and placed them in an envelope. This writer provided a food box and one $10 [ORG] gift card. [NAME] will bring proof of address and birth certificate on Tuesday at 10am for additional ID paperwork.
[55] Client [NAME] checks in on housing search. This writer talked to [NAME] about current leads, this writer notes [NAME] is job searching, no new barriers.
[56] Client [NAME] came into the office with emailed documents and needed copies for a job application. This writer printed his TX ID and SS card page, and this writer helped him complete an online employment application on the office computer. This writer provided a day bus pass and one $15 [ORG] gift card for meals.
[57] This writer talked to client by phone. Client sounded in an acute mental health episode, but stayed cooperative and on the line. This writer arranged for client to pick up ONE $15 [ORG] gift card and ONE day bus pass at [FAC] front desk today. This writer reached out and set a check-in call for Thursday at 10am.
[58] This writer talked to [NAME] for follow up and addressed new transportation and medical needs. [NAME] reports mental health is stable today. This writer reached out to [ORG] and scheduled a primary care visit for Wednesday at 9am. This writer also set up a ride through [ORG] for pickup at [ADDRESS] at 8:15am. This writer completed crisis de-escalation in office and [NAME] was able to calm and plan for the visit. Confirmation number [ID_NUMBER] provided. This writer will follow up Friday at 1pm to confirm attendance and next steps.
[59] This writer met with [NAME] in person at the office after his primary care visit was scheduled last contact. [NAME] asked for housing updates and said, "I been waiting and nothing is moving." This writer completed an intake update for Coordinated Assessment and confirmed current sleeping location and contact number, this writer talked to [NAME] about employment goals and helped him list recent work history for a job search referral. This writer reached out to [ORG] to confirm hiring event dates and gave [NAME] the address and check-in time. This writer also screened benefits and noted SNAP is active but cash assistance is not, this writer provided a referral to [ORG] for a CA reapplication appointment.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 50: "confirmed his SS replacement receipt is on file" may show checking on the Social Security replacement request
- Note 53: "reached out to [NAME] with front desk to help client send the email" may show the worker asking front desk staff to help the client send the email to [ORG]
- Note 57: "This writer reached out and set a check-in call for Thursday at 10am." may show setting a next check-in call
- Note 58: "set up a ride through [ORG] for pickup at [ADDRESS] at 8:15am" may show arranging a ride to the visit
Can't tell:
- Note 58: records crisis de-escalation completed in the office; the notes do not say what follow-up there was for the crisis after the de-escalation
- Note 59: records work history listed for a job search referral; it does not say whether this was the employment intake from Note 51
- Note 59: records the visit as scheduled at last contact; the notes do not say whether the visit was attended
- Tries again after no contact: no missed contact is written in these notes
To talk about: What do the later notes show about the client's mental health after the crisis de-escalation in Note 58?
```

---

## Sample 4: case 80, client 80, notes 0 to 8

### Input: case notes

```text
[0] This writer reached out to [NAME]. This writer referred, awaiting response.
[1] Spoke with Client [NAME] in person. This writer provided copies of [NAME]s state ID.
[2] This writer talked to [NAME] in office. Collateral contact said ID copies were received, this writer reached out and sent referral in [ORG].
[3] This writer met with [NAME] in office. Transitional housing still in place, rent portion due next week. [NAME] asked about a primary care visit and ongoing back pain. This writer talked to [NAME] about using [ORG] clinic for a same-week appointment. This writer encouraged [NAME] to bring ID and current medication list. This writer reached out to [ORG] housing staff on site about unit transfer request. Application form completed and signed, submitted to [ORG].
[4] This writer reached out by phone from the office and talked to [NAME] (client) for housing f/u. Client reported still in transitional housing and trying to move into a market unit. This writer also talked to [NAME] from [ORG], who confirmed the unit required 3x rent and paystubs. This writer informed [NAME] that without income verification the application will likely be denied. Client asked about help covering the gap. This writer provided a $25 [ORG] grocery card for the week and noted client plans to bring recent paystubs once received.
[5] Client [NAME] came into the office and requested to talk in a private room. [NAME] reported an ongoing crisis and appeared to be in an acute mental health episode. This writer grounded the conversation and asked about immediate safety and supports. [NAME] denied having a plan to hurt self or anyone else, but stated thoughts were racing and sleep has been poor. This writer reached out to [ORG] crisis line with [NAME] present and got the intake number saved in client's phone. This writer talked to [NAME] about the pending market-rate unit and what the property needed. This writer reminded [NAME] to bring the last two paystubs and a photo ID for the application file. This writer encouraged [NAME] to return tomorrow to check in and continue housing steps once feeling more stable.
[6] This writer reached out by phone from the office after client reported a health emergency. This writer talked to client and referred client to 911 and [ORG] nurse line for immediate assessment.
[7] This writer reached out to [NAME] by phone at his home address. Client talked to this writer about ongoing need for clean clothes and hygiene items. Client reports his laundry access is limited and he is short on detergent and socks. This writer coordinated with [ORG] to confirm hours for their clothing closet and shower schedule. This writer helped client complete the online request form for [ORG] clothing assistance and wrote down the confirmation number [CONFIRMATION_NUMBER]. This writer provided a $25 food voucher through [ORG] and gave the redemption instructions over the phone. Client will follow up with [ORG] tomorrow morning to schedule a pick up time.
[8] Spoke with client [NAME] by phone on 09/15/2024 after [NAME] forwarded documents by email for an application. This writer talked to [NAME] about completing the [ORG] benefits application and confirmed household details and current mailing address. This writer informed [NAME] the application cannot be submitted without a signed signature page. Client reported a barrier today due to childcare and needing to coordinate with partner [NAME]. This writer reached out to [NAME] again and set an appt for Wednesday at 230pm to finish signatures. This writer arranged ONE $10 [ORG] gift card and ONE 7-day bus pass for pickup. Client reports no substance use.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 2: "Collateral contact said ID copies were received" may show a collateral contact reporting back on the ID copies from Note 1
- Note 4: "noted client plans to bring recent paystubs once received" may show the client being responsible for bringing paystubs
- Note 5: "This writer talked to [NAME] about the pending market-rate unit and what the property needed." may show following up on the market-unit application from Note 4
- Note 7: "Client will follow up with [ORG] tomorrow morning to schedule a pick up time." may show setting a next step with a time
- Note 8: "set an appt for Wednesday at 230pm to finish signatures" may show setting a next appointment
Can't tell:
- Note 5: records the crisis line contacted with the client present; the notes do not say whether the client used the crisis line
- Note 6: records the client referred to 911 and the nurse line after a health emergency; the notes do not say whether the client was assessed
- Note 5: records a market-rate unit application as pending; it does not say whether this was the housing application submitted to the organization from Note 3
- Tries again after no contact: no missed contact is written in these notes
To talk about: What support has the client had after the crisis visit in Note 5?
```

---

## Sample 5: case 110, client 110, notes 0 to 9

### Input: case notes

```text
[0] Client [NAME] came in on 04/27/2025 to talk about ongoing childcare needs for her kids while she stays engaged in MH treatment and is unable to work due to disability. Gave her a small supply bag for the family and discussed local drop-in options. HYGIENE KIT AND SNACKS PROVIDED.
[1] Client [NAME] emailed about childcare options for her kids. spoke with [ORG]; no openings this month, waitlist only. ***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***
[2] Client [NAME] emailed about housing waitlist status, still pending with [ORG], spoke with her by phone, she declined options offered, gave one day bus pass for next check-in.
[3] Spoke with [NAME] by phone on 05/10/2025 regarding [NAME]'s check-in and medication compliance. [NAME] is angry and irritable on the call, resistant to questions, and ends the conversation early. Encouraged [NAME] to contact prescribing provider at [ORG] if any medication issues come up, no barriers are identified during the call.
[4] Spoke with client [NAME] by video for follow-up on ongoing housing and benefits tasks. Client [NAME] discussed needing more time before moving forward with Coordinated Assessment updates and signing the ROI. I went over what documents are still needed, including state ID and Social Security card. Client accepted a $10 [ORG] gift card sent through the program for food today. Called [ORG] while on the visit to confirm intake hours for next week. Next appointment set for Tuesday at 1030am (virtual). ~[NAME]
[5] Client [NAME] came in to the office to follow up on replacing his state ID for employment paperwork. He reports recovery is stable and he is still attending TX groups at [ORG]. I referred him to [ORG] for a replacement ID voucher and gave him the checklist to request a birth certificate copy. ONE $10 [ORG] GIFT CARD.
[6] Client [NAME] emailed for f/u on housing and asked about getting into a room soon. He wrote, "I cant find my papers anywhere." I replied with current [ORG] openings and sent two landlord leads that take vouchers. We went back and forth on what he can afford and areas near the bus line. I also asked [NAME] to send a photo of his expired state ID and any SS card copy. Sent an application form for the [ORG] waitlist and attached ROI for signature. [NAME] reports anxiety is up at night but is still taking calls and checking email. Arranged for ONE 7-DAY BUS PASS pickup at [ADDRESS] tomorrow.
[7] Spoke with client [NAME] by video for follow up. [NAME] reports a new, moderate increase in substance use over the past couple weeks and asks for help getting connected to TX. I call [NAME], another case manager, and coordinate an intake request with [ORG], confirming next available slots and what documents [NAME] will need. Client remains unemployed and reports physical health is stable today. Client agrees to the plan and will watch for the intake call from [ORG].
[8] Client [NAME] came in on 5/30/2025 in crisis after missing the intake call from [ORG] and worrying he "messed it up." Spoke with [NAME] and called [ORG] together to confirm he can still be scheduled for TX intake, and coached [NAME] through grounding and a plan for the next callback window. Printed the [ORG] order receipt showing his phone was replaced and the number on file.
[9] Client [NAME] did not show for the scheduled office contact today. Called the number on file and there was no answer. Stopped by transitional housing front desk at [ORG] and staff [NAME] reported client had left earlier and had not returned. Prior contact notes indicate client has been in an acute mental health episode and can be euphoric, so no in-person outreach was completed beyond the lobby. Left TWO 7-DAY BUS PASSES and ONE $10 [ORG] GIFT CARD in an envelope for pickup. Next steps remain pending.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 2: "gave one day bus pass for next check-in" may show a next check-in with no date
- Note 6: "Arranged for ONE 7-DAY BUS PASS pickup at [ADDRESS] tomorrow." may show arranging a pickup for tomorrow
- Note 7: "asks for help getting connected to TX" may show the client's request shaping the intake plan
- Note 8: "called [ORG] together to confirm he can still be scheduled for TX intake" may show following up on the intake from Note 7
- Note 9: "Called the number on file and there was no answer." may show trying to reach the client after the missed office contact
Can't tell:
- Note 8: records the client coached through grounding while in crisis after missing the intake call; the notes do not say how the client was doing after the crisis visit
- Note 6: records a waitlist application form sent; it does not say whether this was the housing waitlist from Note 2
- Note 1: records a client request for childcare options, with [ORG] reporting no openings this month and a waitlist only; the notes do not say whether the client was placed on the childcare waitlist or found childcare
To talk about: What do the notes show about the client's state after the crisis visit in Note 8?
```
