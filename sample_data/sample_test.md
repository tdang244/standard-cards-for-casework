# Test data: 5 sample rows

Each test row is one held-out case with the answer key's card, made from the test gold labels (Sonnet draft, Opus review, Opus tie-break, pattern sweeps). Models are scored against the key; they never see it.

Source: `data_pipeline/test/test.jsonl` (40 rows in total; 5 drawn at random, one per client, seed 0). Target format: card style 1 (full), which is the answer key's style. The notes are synthetic and de-identified (`[NAME]`, `[ORG]` are placeholders).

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

## Sample 1: case 16, client 16, notes 0 to 3

### Input: case notes

```text
[0] Client [NAME] called this afternoon about a new housing issue and said, "I got court next week and I need a place." Case Manager went over current income, eviction history, and what documents he has on hand. Case Manager set up an online intake for [ORG] RRH and helped [NAME] start the pre-application by phone. With client on the line, Case Manager called the legal court clerk [NAME] to confirm the next hearing date and how to request a continuance form. Client reported his chronic condition is stable and he is taking meds as prescribed.
[1] Case Manager met with client [NAME] in office. Client staying in a motel, still waiting on housing update. Case Manager went over emails and set up call to [ORG] to check status.
[2] Case Manager [NAME] met with client [NAME] in the office, client is still staying in a hotel and needed help coordinating paperwork for a housing-related application. Case Manager set up a plan for client to bring back his state ID, Social Security card, and hotel verification tomorrow afternoon.
[3] Client [NAME] texted from home about missing ID copy. STATE ID COPY MADE.
```

### Target card (answer key)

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

---

## Sample 2: case 63w4, client 63, notes 90 to 101

### Input: case notes

```text
[90] Case Manager emailed about wound care. Gift card provided.
[91] Client [NAME] calls in and asks Case Manager to look at an email thread he forwarded earlier today. The message includes a scanned packet from [ORG] and a request for additional paperwork before they move his file. Case Manager pulls up the documents while on the phone and confirms what [ORG] is asking for. They want a current verification letter showing where he is staying, plus a copy of his state ID, and a signed release so [ORG] can talk to [ORG] directly. Client reports he is already connected with mental health treatment and is still seeing his counselor through [ORG], and he is trying to keep things stable while this paperwork is pending. No substance use concerns are brought up during the call. Case Manager helps client sort out what can be provided today versus what needs signatures. Case Manager goes over the release form line by line and tells client where to initial and where to sign, then asks him to email back a photo of the completed page once done. Case Manager also helps draft a short verification letter for client to use, using the address listed on the [ORG] packet and the dates shown in the email. Client reports his ID is on hand but the copy in the packet is old, so Case Manager asks him to send a new photo of the front and back. Some of the email pages are cut off, so Case Manager asks client to resend page 3 and page 5 as separate images. Connection drops for a moment, then client calls back. Case Manager contacts [ORG] by email during the call and requests confirmation on whether they will accept an electronic signature on the release, and whether a letter from [ORG] is acceptable for the residency verification. Case Manager tells client he will be updated as soon as [ORG] responds, and that Case Manager can forward the completed packet the same day it is received. Client confirms he wants Case Manager to send items on his behalf and provides the best callback number again, just in case.
[92] Case Manager scheduled [NAME] at [ORG]. Gave bus pass, gift card, encouraged returning application form.
[93] Case Manager spoke with [NAME] on 09/23/2025 about needing clean clothes and hygiene items while in an acute episode. Case Manager helped coordinate with [ORG] for a clothing closet pickup and gave [NAME] a copy of the SS replacement receipt.
[94] Client [NAME] called 09/23/2025. Collateral update.
[95] Case Manager meets with client [NAME] in the office lobby area. Client is here about ongoing job search and wants help getting applications done today, he is quiet and keeps checking his phone, gives short answers but stays seated. Case Manager pulls up [ORG] hiring page and a [ORG] application on the office computer and helps him set up an email login he can remember, writes it down on a small card for him. Client reports he has done "a couple apps" before but never gets a call back, and he is not sure what to put for work history since his last job was day labor. Case Manager helps him build a basic work history section using [ORG] day labor dates and adds two references from [ORG] staff with client permission. Spends most of visit on one application, including availability, transportation, and explaining a gap in employment as "temporary work." Client starts to drift off during the assessment questions and stops typing, so Case Manager reads questions out loud and has client answer yes/no or pick from the list. Still takes time. At the end, client signs and submits the application and saves the confirmation number to his email. Case Manager also helps client upload a photo of his state ID from his phone for the employer portal. Client asks about next steps and Case Manager tells him to watch for emails and to answer unknown numbers for the next week, some employers call from blocked lines. Client leaves without scheduling another time, says he will "come back when I hear something," then changes the topic to wanting warehouse work, not food service, and heads out. ONE JOB APPLICATION SUBMITTED AND CONFIRMATION PAGE PRINTED.
[96] Case Manager called client [NAME] by phone for a virtual check-in regarding job search and medical needs. Client [NAME] reported still applying and checking postings daily, but keeps getting stuck because his state ID is expired and some employers are asking for two forms of identification. Client sounded anxious and kept circling back to not wanting to miss another hiring window. Case Manager helped client [NAME] identify what he has on hand (old ID card and a photo of his SS card) and what is missing. Case Manager gave step-by-step direction for requesting a replacement SS card through [ORG] and what to bring to [ORG] for a state ID renewal, including proof of address options. Client reports he can use a letter from [ORG]. Case Manager agreed to draft an address verification letter for client [NAME] and send it to [EMAIL] after confirming the correct spelling of his name and date of birth, then switched back to employment leads. Client [NAME] asked about warehouse and food service work and whether background checks will hold him up, Case Manager helped him narrow to two employers that will accept an interim paper ID and wrote down the contact names [NAME] and [NAME] for him to ask for when he calls. Client also brought up a medical issue and said he has been putting off care because he is focused on getting hired. Case Manager contacted [ORG] while on the line and confirmed the next available new patient physical and how to request a same-week sick visit if symptoms change. Client [NAME] was given the clinic phone number and the extension to scheduling at [PHONE]. BIRTH CERTIFICATE AND SS CARD COPIES MADE. Case Manager reminded client [NAME] to call [ORG] before going in, since hours have been changing, and client stated he will keep looking for work while he waits on the ID steps, still sounding keyed up, repeating the dates back to make sure he got it right.
[97] Client [NAME] came in to check on the referral submitted last week and asked if anything else is needed. Case Manager helped call [ORG] intake and confirmed the referral is received and in queue, client is waiting on a scheduling call. Client was labile and tearful at times while talking about delays, then calmed down before leaving. ONE 7-DAY BUS PASS PROVIDED.
[98] This case manager met with [NAME] in the office about replacing a lost state ID and Social Security card. this case manager helped [NAME] search listings at [ORG] and gave ONE $10 [ORG] card.
[99] This case manager called [NAME] to address ongoing transportation barriers for errands and medical visits. Helped [NAME] plan the week's routes and pickup times, chronic condition is managed and no substance use reported. TWO 7-DAY BUS PASSES PROVIDED.
[100] Case Manager met client at [FAC] after clinic visit. Helped call billing about copay balance, no funds today. Encouraged client to request a sliding-scale plan and bring statement next visit
[101] This case manager met with client [NAME] in the office after his earlier visit at [FAC]. Client [NAME] reported the copay balance is still unresolved and he has not been able to pay anything. This case manager asked [NAME] to bring the most recent billing statement, and client stated he did not have it. Called [ORG] billing again and confirmed the account remains past due and no payment plan is on file. This case manager helped client draft a short note to request a sliding-scale option and a monthly payment arrangement. Client [NAME] became frustrated and declined to sign the note today, said he would handle it later. This case manager offered to print the billing portal page and client refused. Gave client a written checklist of what billing needs (statement date, account number, income proof). This case manager encouraged [NAME] to return with his award letter or two recent pay stubs so [ORG] can set a plan. Client [NAME] remained housed and reported rent is current, but money is tight this month. This case manager touched base with supervisor [NAME] about the resistance in session and documented the attempted plan request, still pending. ~[NAME]
```

### Target card (answer key)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 91: "asks him to email back a photo of the completed page once done" may show setting a specific next step for the client
- Note 96: "helped him narrow to two employers that will accept an interim paper ID" may show narrowing job leads after the expired ID barrier
- Note 97: "confirmed the referral is received and in queue" may show checking the referral status with the organization
- Note 101: "Called [ORG] billing again and confirmed the account remains past due" may show checking on the earlier copay balance with billing
Can't tell:
- Note 100: records a clinic visit having happened; it does not say whether this was the new patient physical from Note 96
- Note 101: records the payment plan request documented as still pending; the notes do not say whether a payment plan was set
- Note 98: records the client again working on the state ID and SS card replacement; the notes do not say whether the replacements were requested or received
- Tries again after no contact: no missed contact is written in these notes
To talk about: How did the clinic visit come together after Note 96?
```

---

## Sample 3: case 68w2, client 68, notes 81 to 92

### Input: case notes

```text
[81] Case Manager meets with [NAME] in the office for intake related to an ongoing minor health concern and notes client appears uncomfortable but stable. Case Manager goes over current symptoms, any recent clinic visits, and medications listed, and continues the intake assessment.
[82] Case Manager called [NAME] by phone while he was out in the community to check in after intake. [NAME] said the minor health issue from last visit is still bothering him some days, but he has been managing and is not trying to go to the ER. Case Manager went over where he plans to go if symptoms get worse and confirmed he still has his meds on hand, then circled back to housing. Client reports he is still on the housing waitlist and has not gotten any new calls. Case Manager asked if his phone number is the same and reminded him to keep the line active since [ORG] will call only once sometimes. He said he can receive calls right now. Case Manager went over his current benefits and confirmed they are approved and active, client reports he used them this week without problems. Talked through what he should do if the card stops working again, including going in person to [ORG] with ID. Case Manager asked about mail and where notices are going, [NAME] said he is still checking the same pickup spot and has not missed anything. No barriers came up during the call. Case Manager offered to set a time to meet in person next week to continue the intake items that were not finished, and [NAME] agreed to come by [FAC] on Wednesday at 1030am if transportation works out, if not he will call back when he knows his schedule, because he was moving around when we spoke and the connection kept cutting in and out,
[83] client [NAME] came by [FAC] for the Wednesday check-in after last weeks call. [NAME] reported feeling more anxious and having trouble sleeping, and asked about getting connected back to counseling. Case Manager went over current medications on hand and whether any refills were needed, client stated he still had enough for now but has had more headaches and stomach upset. Case Manager helped [NAME] complete an updated [ORG] medical intake form and printed a copy of his state ID and benefits card for his records.
[84] Client [NAME] ID replacement coordinated
[85] Case manager spoke with client on 06/13/2026 during an acute episode, affect bright. Went over CSR hours and completed referral form for [ORG] crisis counseling, hYGIENE KIT AND SNACKS PROVIDED.
[86] Client [NAME] emailed asking for an update on the [ORG] crisis counseling referral from last week. Case Manager replied and went over the attached [ORG] application form, and asked [NAME] to confirm a good callback number. Client is physically stable per this writers observation during the email exchange. Client pushed back on signing the form today and stated they want to "think on it" first. Case Manager offered options to complete it in person or by email when ready. Client was given ONE $10 [ORG] card, one food box, and one day bus pass through front desk pickup arranged by [NAME].
[87] Case Manager spoke with client [NAME] by phone regarding ongoing medical concerns and missing ID. Client reports he is still waiting on the [ORG] crisis counseling referral and is anxious about getting seen. Case Manager went over steps to request a replacement state ID and birth certificate, then sent a referral to [ORG] for a primary care intake. Case Manager contacted another case manager at [ORG] to confirm the crisis counseling referral status and requested a callback to client.
[88] Case Manager spoke with client [NAME] in office about ongoing medical concerns and getting to appointments. Client is still waiting on the primary care intake contact from [ORG]. Case Manager checked [ORG] system and confirmed the referral is active, then resubmitted the client phone number and current mailing address. Transportation options were discussed for intake day, including bus route planning and [ORG] medical ride request steps. Case Manager went over the replacement state ID and birth certificate checklist again and helped client start the online request using a shelter mailing address.
[89] Case Manager met with client [NAME] in office on 06/20/2026 after client reported feeling "amped up" and having trouble staying focused today. Case Manager went over the status of the active primary care intake referral with [ORG] and helped client call the main line to request a call back using the updated phone number. Client was given a one-day bus pass for upcoming medical appointments.
[90] Case Manager met with client [NAME] in office for routine check-in. Client reports still looking for a room and has been calling landlords from [ORG] listings. Case Manager went over three current leads, printed an order receipt from [ORG] for client records, and confirmed no new barriers today.
[91] Emailed [NAME]. ID replacement application and referral form completed. Bus pass arranged
[92] client [NAME] texted Case Manager on 06/24/2026 to check in. [NAME] reports he is still on the housing waitlist and has not gotten any update from [ORG]. He also shared he is dealing with an acute health issue and is trying to avoid long walks right now. Client asked for help lining up work leads and getting to interviews. Case Manager went over current job options near bus routes and what documents he has after the ID replacement application sent last contact. An intake update was completed by text, including current contact number, income, and employment history. Case Manager scheduled an employment intake with [ORG] for Tuesday at 1030am and texted the address and bus line directions. Client was encouraged to go to urgent care if symptoms worsen and to text back after the [ORG] visit. Client will pick up clothing and a bus pass from [ORG] front desk on Wednesday at 1pm.
```

### Target card (answer key)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 82: "confirmed they are approved and active" may show checking the status of the client's benefits
- Note 86: "asked [NAME] to confirm a good callback number" may show the client being asked to confirm a callback number for the counseling referral
- Note 87: "requested a callback to client" may show asking another case manager at [ORG] to call the client back about the crisis counseling referral
- Note 88: "checked [ORG] system and confirmed the referral is active" may show checking the primary care intake referral from Note 87
- Note 92: "Client will pick up clothing and a bus pass from [ORG] front desk on Wednesday at 1pm." may show setting a pickup time
Can't tell:
- Note 87: records a check on the referral status with another organization; the notes do not say whether the client was seen for crisis counseling
- Note 85: records a crisis counseling referral form completed, without saying it answers the Note 83 request; it does not say whether this was the request to reconnect to counseling from Note 83
- Note 92: records the ID replacement application as sent, without naming the Note 84 coordination; it does not say whether this was the ID replacement coordinated in Note 84
- Tries again after no contact: no missed contact is written in these notes
To talk about: What has happened with the crisis counseling referral since the client wanted to think it over?
```

---

## Sample 4: case 115, client 115, notes 0 to 9

### Input: case notes

```text
[0] Case Manager called [NAME] about transportation. SS replacement receipt documented. HYGIENE KIT AND SOCKS PROVIDED.
[1] Client [NAME] is seen at his home after a call from [NAME] at [ORG]. [NAME] reports client missed a scheduled intake and still needs to get connected. Client says, "I keep missing their calls, my phone been off." Case Manager helps client call [ORG] from the porch and gets the intake line to confirm next steps. [NAME] at [ORG] states client can do a walk-in intake Monday at 10am with a photo ID. Case Manager talks about options if client does not have current ID, including requesting a replacement state ID through [ORG]. Referral is made back to [ORG] for intake and benefits screening.
[2] Case Manager met with [NAME] in office. Helped [NAME] locate and write down the [ORG] intake confirmation number, client is stable today and plans to use it for Monday walk-in.
[3] Spoke with client [NAME] by phone while this writer was in the office. [NAME] reports housing is stable and rent is current. Called due to ongoing housing concerns at the unit. Client sounded agitated, reported repeated noise and guests in neighboring unit. Talked about what has already been reported to the property manager [NAME]. Helped client list dates and times of recent incidents. Client requested help connecting with [ORG] tenant services. Referral sent to [ORG] for tenant advocacy and mediation support. Also provided [NAME] contact information for [ORG] legal clinic intake line. Case Manager asked client to bring any written notices from the landlord. Client plans to speak with property manager [NAME] again this week. No barriers noted during the call.
[4] Case Manager meets [NAME] via video from [ORG]. [NAME] is agitated and escalating about housing. Mental health crisis observed. Case Manager contacts [NAME] (case manager), provides [ORG] referral, gives gift card and phone.
[5] Case Manager went to client home on 5/31/2024, informed client of benefit paperwork needs. Helped complete application and gathered award letter, income verification, assessment results, order receipt, and referral form.
[6] Case manager met with client via virtual visit and spoke with [NAME] at [ORG] about the benefit packet submitted last week. Client was irritable about the delay and is waiting on [ORG] to respond with next steps.
[7] Client [NAME] called in crisis, reports recurring relapse and active use. Case Manager helped complete replacement state ID paperwork and copied birth certificate for [ORG] intake. No barriers reported.
[8] Case Manager met with client [NAME] in office about current housing and lease renewal paperwork emailed from [ORG]. Helped look over the documents and talked about next steps for submitting to property management. COPIES OF LEASE RENEWAL FORMS PRINTED.
[9] Case Manager met with client in person to talk about ongoing housing needs, client reports housing is stable. Case Manager helped coordinate with [ORG] after client forwarded an email notice about their lease recertification, client declined additional referrals today.
```

### Target card (answer key)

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

---

## Sample 5: case 125, client 125, notes 0 to 9

### Input: case notes

```text
[0] Case Manager met with [NAME] in office about major childcare issues. [NAME] said, "my babysitter quit and I cant miss work again." Talked about child care subsidy and Head Start options, gave referral to [ORG] family services and [ORG] CCR&R. Next step: [NAME] to call intake Monday at 9am, return Wednesday 2pm with kids birth certificates and proof of income.
[1] Case Manager meets with client [NAME] in the office after [NAME] reports childcare is still unstable this week. [NAME] appears anxious and distracted and needs several pauses to regroup. Case Manager talks about the planned intake with [ORG] and what documents they will ask for. Case Manager informed [NAME] to bring kids birth certificates, proof of income, and a current work schedule. Case Manager helped map out bus routes to [ORG] intake and gives two day bus passes for the intake trip and daycare drop-off.
[2] Spoke with [NAME] by phone about ongoing childcare issues; Case Manager informed client of next appointment. Gave bus pass.
[3] Case Manager spoke with [NAME] by phone, collateral reports client in acute episode. ONE $10 [ORG] GIFT CARD.
[4] Case Manager emailed client [NAME] a scanned copy of clients state ID and Social Security card for a new [ORG] intake packet. Updated [ORG] file notes and saved documents to [CASE]. Case Manager contacted other case manager [NAME] and confirmed documents were received and added to clients record. Case Manager arranged ONE bus pass for client [NAME] to pick up at [FAC] front desk.
[5] Case Manager met with client [NAME] in the office regarding ongoing [ORG] intake steps. Case Manager helped client complete an application form that [ORG] requested, focusing on current address history, income section, and emergency contact. Client was resistant to providing a contact person and pushed back on signing the release language, so Case Manager slowed down and went line by line, clarifying what would be shared and with who. Client eventually initialed the required sections but declined to add an email address, said he does not use one. Case Manager contacted other case manager [NAME] while client was present and confirmed [ORG] still needs the signed application page and legible ID copy attached to the packet. Case Manager noted the bus pass from last contact is still available at [FAC] front desk and reminded client where to pick it up. Client took the completed form pages and left before Case Manager could make copies for the file, so packet still needs to be scanned into [CASE], and then sent over to [NAME].
[6] Client [NAME] requests help with medical order receipt, cannot pay. ONE BUS PASS PROVIDED.
[7] 5/11/26 Client [NAME] was reached by phone while Case Manager was out near [ADDRESS] looking for him. [NAME] said, "I'm over by the store, I aint using." He reported no substance use and asked if his move-in kit was still coming. Case Manager informed [NAME] the household items request was still pending with [ORG]. Case Manager helped him confirm a drop spot with [NAME] (outreach) and updated [NAME] (supervisor) on the plan. No barriers came up during the call, client just waiting on delivery details. KITCHEN STARTER KIT AND LINEN SET REQUEST SUBMITTED.
[8] Case Manager spoke with [NAME] virtually on 09/21/2024 about ongoing transitional housing. Helped with state ID paperwork for housing file.
[9] Case Manager attempted to meet [NAME] at the office for a scheduled check-in. Client [NAME] did not arrive for the meeting. Case Manager sent a text to [NAME] asking if they were still coming in today. [NAME] texted back, "I got tied up, cant make it." Case Manager replied by text with open office hours and asked [NAME] to confirm a new time. Case Manager also texted [NAME] a link to the [ORG] transitional housing application and offered help finishing the state ID items discussed last visit.
```

### Target card (answer key)

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 0: "[NAME] to call intake Monday at 9am, return Wednesday 2pm with kids birth certificates and proof of income" may show setting a next call and visit with dates and times
- Note 1: "Case Manager informed [NAME] to bring kids birth certificates, proof of income, and a current work schedule." may show assigning the intake documents to the client
- Note 5: "confirmed [ORG] still needs the signed application page and legible ID copy attached to the packet" may show checking on the intake packet started in Note 4
- Note 7: "Case Manager informed [NAME] the household items request was still pending with [ORG]" may show checking on the household items request
- Note 9: "Case Manager sent a text to [NAME] asking if they were still coming in today." may show trying again by text after the client did not arrive for the scheduled check-in
Can't tell:
- Note 5: records intake steps as ongoing; it does not say whether this was the intake call and document visit from Notes 0 and 1
- Note 5: records the packet still to be scanned and sent; the notes do not say whether the packet was scanned, completed and sent
- Note 5: records the bus pass as still waiting at the front desk; the notes do not say whether the client picked up the bus pass
- Note 9: records an offer to help finish the state ID items; the notes do not say whether the paperwork was completed
To talk about: What happened with the intake call and document visit planned in Note 0?
```
