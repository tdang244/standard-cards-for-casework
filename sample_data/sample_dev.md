# Dev data: 5 sample rows

Each dev row is one case (a window of notes) with the card made from the dev gold labels (Sonnet draft, Opus review, Opus tie-break, pattern sweeps). Dev is used for validation loss and for choosing methods.

Source: `data_pipeline/dev/dev_style2.jsonl` (20 rows in total; 5 drawn at random, one per client, seed 0). Target format: card style 2 (capped). The notes are synthetic and de-identified (`[NAME]`, `[ORG]` are placeholders).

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

## Sample 1: case 57, client 57, notes 0 to 4

### Input: case notes

```text
[0] Client [NAME] called by phone to keep working on replacement ID documents and sent pictures of what he has on hand to [EMAIL]. He reports his physical health is stable and he has not had any recent medical issues affecting his ability to get to offices. The main problem is still missing documents. He stated he does not have a current state ID and his prior one is expired, and he is also missing his Social Security card. Some documents are in email only. Case Manager opened the client's attachments during the call and compared them against the usual list needed for a state ID appointment, including birth certificate copy, Social Security card or SSA printout, and two pieces of mail. Noticed the birth certificate image was cut off at the bottom and asked client to resend a full picture, the seal was not visible. Client agreed and re-sent while on the phone. Connection dropped for a moment, then came back. The new image came through clearer. Case Manager saved it to [CASE] and noted it still appears to be an unofficial copy, not a certified certificate. Case Manager went over options for ordering a certified birth certificate through [ORG] and what information client will need ready, including parents names and city of birth. Client reports he does not have a debit card to pay online. Case Manager set up an in-person office appointment for Wednesday at 1030am for document ordering and to print out the forms. Also set up a separate appointment time slot with [ORG] for an ID application visit on Friday at 130pm, pending the certified birth certificate request being submitted. Case Manager reminded client to bring any mail he has with his name on it and any old ID cards, even if expired. Client remained cooperative and stayed on the phone until both appointments were confirmed in the system, some back and forth on dates, then confirmed Wednesday works.
[1] Client [NAME] calls about ongoing housing status. Case Manager set up referral with [ORG], pending
[2] Case Manager spoke with client [NAME] by phone on 06/29/2025 while client was at this office. Client reported housing and employment issues were resolved, including starting a new job and confirming a room rental plan. Set up next in-person meeting for Tuesday 07/01 at 1030am to bring pay stubs and lease paperwork.
[3] Spoke with client [NAME] by phone on 07/14/2025 about his housing waitlist status at [ORG]. [NAME] reports he is using again and declines treatment referral today, but agrees to check in next week. case Manager sets up a pick up time for resources. ONE 7-DAY BUS PASS AND ONE $10 [ORG] GIFT CARD PROVIDED. -[NAME]
[4] Client [NAME] called from home. Housing remains stable, still waiting on [ORG] waitlist update; Case Manager called [ORG] and set up a status check. ONE 7-DAY BUS PASS PROVIDED.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 0: "Case Manager set up an in-person office appointment for Wednesday at 1030am for document ordering" may show arranging a next appointment for document ordering
- Note 3: "about his housing waitlist status at [ORG]" may show talking with the client about his housing waitlist status
- Note 4: "still waiting on [ORG] waitlist update; Case Manager called [ORG]" may show checking on the waitlist mentioned in Note 3
Can't tell:
- Note 4: records still waiting on a waitlist update; it does not say whether this was the housing referral from Note 1
- Tries again after no contact: no missed contact is written in these notes
To talk about: How does the housing referral from Note 1 relate to the waitlist mentioned in later notes?
```

---

## Sample 2: case 64w2, client 64, notes 0 to 11

### Input: case notes

```text
[0] Client [NAME] came in to check on housing again, said "I been waiting months." Housing is still not lined up and client is staying couch to couch. Talked through what he has already tried, including calling properties that never call back. I checked on openings with [ORG] and went to their portal with him to see current intake steps. Client asked if he is on any list yet and wanted something in writing. I printed the order receipt from the referral submission and gave him a copy for his records. Spoke with [NAME] from [ORG] while client was present and got confirmation the referral is in queue, no timeline given. Client kept asking about RRH versus PSH and what would move faster. I encouraged [NAME] to keep answering unknown numbers this week and to check email daily, some of these screeners come from blocked lines. Also encouraged client to keep a short list of units he can get to by bus, so we can call together next time. Client reports no new barriers today, just same housing wait and, still no update from [ORG], it's frustrating.
[1] Client [NAME] came into the office to check on housing and paperwork status. [NAME] looked down and tired today, spoke quietly but stayed cooperative. We went to the front desk together and checked on the pending referral with [NAME], then I called [ORG] housing line while client waited. No new decision yet, but [NAME] confirmed the file is active and still in queue. This writer informed client that updates usually come by phone or email from [ORG]. HYGIENE KIT AND SNACKS PROVIDED. Next step is for client to return Tuesday at 1030am to call [ORG] again and update contact info with [NAME].
[2] Spoke with client by phone. Went to office closet, clothing set aside for pickup.
[3] Client [NAME] came in on 10/09/2025 to pick up the clothing set aside from last contact. i went to the front desk with [NAME] and checked on the application form, client completed and signed it before leaving.
[4] Client [NAME] came in to check in and asked for help staying on track with TX. [NAME] is currently approved for benefits and reports they are still active. I went to the front desk with [NAME] and checked on the application form from last visit, no new items were needed today. Client appeared to be in an acute episode in the lobby and was talking rapidly, I redirected him back to the main reason for the visit. He reported recent use and wanting to cut back, and asked about local detox options. I provided [ORG] and [ORG] walk-in hours and wrote them down for him. ONE 7-DAY BUS PASS AND CLOTHING PROVIDED. Client left the office without further requests.
[5] Called [NAME] to check on his [ORG] housing application already submitted. He reports still without housing and was resistant to signing the ROI sent by email. Went to schedule a phone appointment for Tuesday at 230pm to complete it.
[6] Client [NAME] checked on ongoing paperwork and referral status over video. Next check-in set for Tuesday 10am. ONE 7-DAY BUS PASS PROVIDED
[7] Client [NAME] emailed asking about housing. Checked on PSH/RRH referrals with [ORG]. Benefit status still active. Appointment card sent back to [EMAIL].
[8] Client [NAME] came into the office to check on ongoing housing referrals. He reported still staying unsheltered and waiting to hear back from [ORG] on PSH/RRH. I checked on the referral status in the [ORG] portal and confirmed they are still pending. Went to the supply closet and gave [NAME] a hygiene kit and two snacks for the day. He took all items offered and asked to return next week for another status check.
[9] Spoke with [NAME] by email about his SNAP and SSI status. He reports physical health is stable, still waiting on a benefits notice from [ORG]. I checked on his case with [NAME] and confirmed [ORG] has his CSR hours marked in progress. Client pushed back on signing a new ROI and said he will "handle it himself." I went to the front desk and arranged a replacement card. ONE $10 [ORG] GIFT CARD.
[10] Spoke with client [NAME] by phone at their home and checked on SNAP status, benefits were still active. Went to confirm with [NAME] (other case manager) that enrollment remains current, no other needs reported.
[11] Client [NAME] contacted me by video for follow-up. ongoing ID issue. State ID expired and client still missing SS card. Went to [ORG] website together. Located vital records order page and printed confirmation to PDF. Checked on housing leads. Emailed [ORG] for current availability list and income requirements. Next step: client to submit SS replacement online today, then send me receipt, check-in set for Thursday at 10am
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 1: "checked on the pending referral with [NAME]" may show following up on the referral checked in Note 0
- Note 6: "Next check-in set for Tuesday 10am." may show setting a next check-in
- Note 7: "Checked on PSH/RRH referrals with [ORG]" may show checking on the housing referrals from earlier notes
- Note 10: "checked on SNAP status, benefits were still active" may show checking the SNAP benefits status
- Note 11: "client to submit SS replacement online today, then send me receipt" may show assigning the SS replacement step to the client
Can't tell:
- Note 8: records the PSH/RRH referrals as still pending; it does not say whether this was the housing referral from Notes 0 and 1
- Note 3: records the client coming in to pick up the clothing set aside; the notes do not say whether the client received the clothing set aside
- Tries again after no contact: no missed contact is written in these notes
To talk about: Which of the housing referrals and applications mentioned across these notes are still pending at the end of the case?
```

---

## Sample 3: case 76w2, client 76, notes 29 to 40

### Input: case notes

```text
[29] Spoke with [NAME] by phone about major benefit problems and being stuck on the [ORG] waitlist. [NAME] reports chronic condition is managed, but the gap in benefits is impacting food and transportation. case manager helped complete a [ORG] referral form and confirmed copies of state ID and Social Security card are on file for the packet. ONE $10 [ORG] GIFT CARD, ONE 7-DAY BUS PASS, AND A CLOTHING VOUCHER PROVIDED.
[30] Client [NAME] came in from his apartment asking about benefits and money, said "my SNAP is still cut off." Case Manager helped him call [ORG] to check the recertification status and noted the missing proof of address. Helped [NAME] start an ID replacement request for court and set a plan to bring his lease and a utility bill.
[31] Case Manager spoke with client [NAME] at the office about his ongoing state ID replacement and the missing proof of address needed for the request, and helped him scan his lease and a utility bill to upload to the portal. Case Manager helped [NAME] search [ORG] listings and sent availability requests for two studios. Client was given a 7-day bus pass and a basic prepaid phone due to active use and increased agitation today.
[32] Case Manager emails [NAME] for a routine check-in and confirms current contact information and mailing address. Case Manager asks how things are going with shelter and any pending benefits paperwork, and offers to help if new issues come up. No barriers are identified during this contact.
[33] Client [NAME] came in about ongoing transportation issues while waiting to use his voucher. Helped schedule a ride and set his [ORG] lease signing for Thursday at 10am. Case Manager noted his chronic condition remains managed and no barriers came up today.
[34] Client [NAME] presents on 06/17/2025 for ongoing medical needs, collateral update, relationship obligations barrier. Case Manager completes intake and submits referral form.
[35] case Manager spoke with client [NAME] to check on the referral submitted 06/17. Client reports he is still waiting for a call back to schedule the first appointment. Case Manager helped set up a basic cell phone so [NAME] can receive calls and texts. BASIC CELL PHONE PROVIDED.
[36] Case Manager spoke with [NAME] in person after he presented to the office reporting he was released from jail yesterday. [NAME] said, "I just got out and I gotta get across town." Case Manager asked where he was staying tonight and if he had any court paperwork; client reported he did not have a set place and had no release papers with him. Affect was appropriate, speech clear, no threats made in office. Case Manager helped problem-solve transportation and provided ONE bus pass so client could get to his probation check-in and connect with family, case Manager encouraged client to bring booking number and any court dates next time so services can be coordinated.
[37] Case Manager spoke with [NAME] in the office after he came in asking for help with housing, benefits, and a medical issue. [NAME] said he is still without a stable place to stay and has been going between a relatives couch and outside when that falls through. Case Manager asked about last nights plan and whether he had any paperwork from release, client still does not have discharge papers and is unsure how to request them. Housing was the main focus today. Case Manager helped [NAME] call [ORG] Coordinated Entry line from the office phone to check whether he is active in the system and what documents are needed to move forward. Staff at [ORG] confirmed he will need a current photo ID and some proof of income, and that his record shows no recent assessment on file. Client was not ready to schedule Coordinated Assessment today and kept changing his mind about doing it this week, he said he wants to handle probation requirements first. Case Manager offered to set a time anyway, client declined and requested to come back when he has his schedule. Noted as a barrier since services are stalled until he is ready to complete the steps. Case Manager provided the [ORG] walk-in hours and wrote down what to bring next time. Conversation returned to benefits. [NAME] reported he thinks his cash assistance was stopped during incarceration and he has no current award letter. Case Manager helped him start a replacement benefits request through the [ORG] online portal on the lobby computer, but client did not want to submit without an address listed. He also reported he needs something in writing for probation showing he has income pending. Case Manager printed an award letter that was located in the benefits portal showing his last known approval amount and dates, and gave it to client for his records. Medical needs came up while working on the portal. [NAME] reported ongoing tooth pain and said he has not been seen since before custody. Case Manager offered a referral to [ORG] dental clinic and wrote down the intake phone number and bus directions from [ADDRESS]. Client stated he will call on his own but did not want Case Manager to schedule him today. He denied any substance use when asked. Client remained calm in office, appropriate affect, and stayed on task most of the visit, though he was back and forth on committing to next steps, and then trailed off about needing to find a phone that stays charged before he can follow through on calls,
[38] Client [NAME] came into the office and asked to talk about housing and ongoing anxiety. Client appeared tired and distracted, but stayed on topic. Case Manager asked where client slept last night and client reported being outside and moving around. Housing was the main focus for most of the visit. Client said he had not heard back from [ORG] and was worried his name dropped off the list. Case Manager checked the shared email account and [ORG] portal with client present. No new messages were located under clients name. Called [ORG] front desk line from the office phone to confirm client's Coordinated Entry status. [ORG] staff stated client's record was still active and showed "pending match" with no current unit offer. Case Manager wrote down the [ORG] call reference number on a sticky note and placed it in client's paper file. Client asked how long pending match usually takes and Case Manager gave general timelines and limits. Client reported he has missed calls before because his phone is off. Case Manager asked client for the best contact number today and client provided [PHONE]. Case Manager confirmed client's phone was not currently working by attempting a test call from the desk phone. Client said he checks messages using Wi-Fi when he can get it. Case Manager helped client set up a free voicemail greeting using a lobby phone line and client's handset once it powered on. Client was encouraged to check in at [ORG] in person twice weekly until his phone is stable. Client stated he could get to [ORG] on Mondays and Thursdays. Case Manager offered to schedule a standing check-in time at the office so staff can help call housing leads. Next office visit was set for Tuesday at 1030am. Spoke with [NAME] from the housing team in the hallway about client's pending match status. [NAME] confirmed there was no current RRH opening attached to the record. Client asked about shelter while waiting. Case Manager helped client call [ORG] shelter line to ask about bed availability for tonight. [ORG] reported they were full and advised client to arrive early in the evening for standby. Client said he has been turned away recently due to late arrival. Case Manager wrote down the standby time window and gave it to client on paper. Client asked about warming center options and Case Manager provided [ORG] address and hours for the week. Client asked if a motel voucher was possible today. Case Manager informed client there were no vouchers available through [ORG] at this time. Client asked about storage because he is carrying bags. Case Manager called [ORG] and confirmed they had limited locker space and required same-day sign up. Client planned to go there after leaving the office. Client shifted to mental health concerns and stated he has been having racing thoughts and poor sleep. Case Manager asked about current mental health care connections. Client reported he is not linked with a counselor right now. He reported no current medications. He reported no substance use and denied needing detox services. Case Manager asked if client had ever been seen at [ORG] behavioral health before. Client reported he had an intake in the past but did not keep going. Case Manager helped client complete a new request for services with [ORG] on a paper intake form. Case Manager called [ORG] to ask about next available intake slot. [ORG] offered two options later this week at their walk-in hours. Client stated mornings are easier due to safety concerns at night. Case Manager wrote down the walk-in window for Wednesday and the documents needed. Client stated he does not have an ID on him today. Case Manager asked whether client has any photo ID at all. Client reported his state ID was lost and he only has a worn copy of his Social Security card. Case Manager helped client plan a replacement ID step list tied to housing requirements. Case Manager provided directions to [ORG] for a birth certificate request and noted the fee amount discussed on the phone. Client said he may be able to pay if he can get day labor work. Case Manager helped client identify two day labor pickup locations near [ADDRESS]. Client asked if Case Manager could print anything for him today. Case Manager printed a one-page letter of engagement with [ORG] showing client is active in services. Case Manager placed a second copy in the chart. [NAME] from reception flagged that client had missed a prior meeting with [NAME] last month. Client stated he did not remember that date. Case Manager checked the calendar and confirmed it had been set for a Monday afternoon. Client asked for mornings only going forward. Case Manager rescheduled client's meeting with [NAME] for Thursday at 930am in the office. Case Manager wrote the date and time on a card and handed it to client. Client stated he loses papers when it rains. Case Manager put the card and resource sheet into a plastic sleeve. Client returned to housing questions and asked about PSH versus RRH. Case Manager explained the difference at a basic level and how placements happen through Coordinated Entry. Called [ORG] again to ask whether a new Vulnerability Index assessment was needed. [ORG] staff said the assessment was within the valid period, but updates can be added as an addendum. Case Manager asked client about any recent changes that should be documented. Client reported increased anxiety, poor sleep, and difficulty staying in crowded spaces. He also reported staying unsheltered most nights since early spring. Case Manager documented an addendum for the housing file noting these changes and current barriers to answering calls. Client asked if a letter from a counselor would help. Case Manager informed client that stable contact and follow-through often helps when matches occur, and clinical letters are handled by providers. Client stated he would attempt [ORG] walk-in intake this week. Case Manager asked about safety concerns in the community related to mental health symptoms. Client reported feeling overwhelmed in crowds but did not report being in immediate danger today. No crisis event was observed during the contact. Client stayed seated and followed directions during paperwork steps. Case Manager offered grounding options in the moment, including stepping outside or taking water, and client declined. Client requested something to eat before leaving because he had not had breakfast. HYGIENE KIT AND SNACKS PROVIDED. Gave client one hygiene kit from the supply cabinet and two granola bars. Provided a bottle of water from the lobby cooler. Client asked about transportation to make the housing and behavioral health stops today. Case Manager checked whether any bus passes were available for distribution and informed client they were out for the week. Case Manager provided directions that avoided transfers and wrote down two main bus routes. [NAME] from supervisory staff asked for an update on client's housing question while passing by the office door. Case Manager summarized that [ORG] showed pending match with no unit offer. [NAME] recommended documenting the phone instability in the housing notes so outreach does not close the file for non-response. Case Manager added a short note to the internal log about phone access issues and preferred contact times. Client brought up sleep again and stated he has been awake most nights. Case Manager asked about caffeine use and client reported heavy coffee intake when offered at meal sites. Case Manager encouraged client to mention sleep patterns during the [ORG] intake so it can be addressed appropriately. Client asked if there was a same-day mental health appointment available here. Case Manager informed client this office does not provide same-day clinical visits and provided [ORG] walk-in information again. Client stated he understood. Case Manager helped client map out the rest of his day in simple steps. Client planned to go first to [ORG] for locker sign-up attempt. He planned to check shelter standby later, then return to [ORG] walk-in on Wednesday morning. Case Manager asked client to return Tuesday at 1030am for office check-in and help making calls if his phone remains off. Client agreed to come back at that time if able. Client left with printed engagement letter, plastic sleeve with written times, hygiene kit, snacks, and directions sheet, still concerned but calm enough to follow through, and then exited the office toward [ADDRESS]
[39] Client [NAME] came in to the office requesting help with several urgent issues related to benefits and housing. [NAME] reported he has not received his [ORG] benefits this month and is behind on phone and storage payments. Case Manager helped [NAME] call [ORG] customer service and confirm his case was active but pending a document match. Case Manager also checked [ORG] system and saw no current housing referral on file, then helped [NAME] start a new Coordinated Assessment update and entered his current contact number and mailing address. [NAME] declined an offer to sign an ROI today for Case Manager to speak with his sister, [NAME]. Before leaving, Case Manager coordinated with supervisor [NAME] to schedule a longer office visit for Tuesday at 1030am to finish the assessment and upload documents.
[40] Client [NAME] seen in home visit. Reported moderate anxiety and trouble sleeping, ongoing since last office visit. Talked through options for counseling and medication support at [ORG]. Client not ready to start referrals today, asked to revisit next meeting
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 31: "his ongoing state ID replacement and the missing proof of address needed for the request" may show following up on the ID replacement request started in Note 30
- Note 33: "set his [ORG] lease signing for Thursday at 10am" may show setting a lease signing appointment
- Note 35: "to check on the referral submitted 06/17" may show checking on the referral submitted in Note 34
- Note 38: "Case Manager rescheduled client's meeting with [NAME] for Thursday at 930am in the office." may show moving a missed meeting to a morning time
- Note 39: "call [ORG] customer service and confirm his case was active but pending a document match" may show checking on the client's benefits case
Can't tell:
- Note 39: records a benefits case active but pending a document match; it does not say whether this was the SNAP recertification from Note 30
- Note 31: records the lease and utility bill scanned to upload to the portal; the notes do not say whether the scanned documents were accepted for the ID replacement request
To talk about: Where does the SNAP recertification stand across these notes?
```

---

## Sample 4: case 82w4, client 82, notes 277 to 288

### Input: case notes

```text
[277] Client [NAME] came to the office asking about his housing waitlist status. This writer checked the [ORG] portal and there are no new updates. Client is still unemployed and reports no income for move-in costs. This writer went over a basic move-in budget and local deposit assistance options through [ORG]. Client was hesitant to complete any new applications today and declined signing an ROI. This writer encouraged [NAME] to return with an ID and a working phone number. This writer scheduled a return visit for Tuesday at 10am.
[278] Client [NAME] presented. This writer contacted [ORG] housing authority, waitlist confirmed.
[279] This writer met with [NAME] in person on 12/14/2029 at [ORG]. Housing still ongoing, client reports still staying doubled up and needs a stable option. Benefits are pending, no decision letter yet. This writer checked [ORG] portal with client present and confirmed case still processing. This writer went to call [ORG] eligibility line and got a request for updated address and phone. This writer helped client complete the change form and submitted it from the office. This writer contacted [ORG] housing desk to ask about waitlist status and any openings tied to pending benefits. Client has been hard to reach and has missed prior f/u contacts, but accepted all help today.
[280] Client [NAME] meets this writer during community outreach near [ADDRESS]. [NAME] is irritated on arrival and says, "everybody keeps telling me to wait." This writer asks what is most urgent today and [NAME] focuses on getting back connected to TX and replacing a lost state ID. Client reports he missed his last intake at [ORG] and needs the walk-in hours again. This writer writes down [ORG] walk-in times and the bus route from where client is staying. Client wants to know if [ORG] can print an ID card the same day. This writer tells client what documents [ORG] usually asks for and where to request a birth certificate. This writer offers to call [ORG] together from clients phone, but client declines and says he will go tomorrow. Client stays engaged and keeps asking questions, still frustrated, pacing a bit. This writer gives client harm reduction supplies and a small snack bag. HYGIENE KIT AND SNACKS PROVIDED. This writer ends contact after confirming client has the address for [ORG], and client heads toward the bus stop, still talking about the missed intake,
[281] This writer met with client at [ORG] office for routine check-in. Client is anxious about ongoing stomach pain and missed a clinic visit, this writer went to [ORG] system and completed a medical intake application form. This writer provided one day bus pass and a $15 [ORG] food voucher. This writer scheduled next check-in for Thursday at 1030am.
[282] This writer calls [NAME] by phone after receiving lease and rent ledger by email. [NAME] reports eviction risk and active job search. This writer encourages [NAME] to contact the landlord today and send this writer the court notice if filed.
[283] Client [NAME] presented in person. This writer provided court ID printouts, set Tuesday 2pm, went to PES.
[284] Client [NAME] comes in about upcoming court date, waiting on application form processing. This writer provides transportation support. ONE BUS PASS AND ONE $10 [ORG] GIFT CARD.
[285] Called client [NAME] by phone on 01/09/2030 while this writer was in the office. [NAME] is still working on housing and said "I cant keep up with these deposits." This writer asked what rent range he is seeing and what he can put toward move-in costs. This writer referred [NAME] back to [ORG] for RRH screening and a current landlord list, and this writer gave [NAME] the direct line to [ORG] intake. [NAME] reports recovery is stable. ONE $10 [ORG] GIFT CARD.
[286] This writer met with [NAME] in office. This writer went over [ORG] RRH intake steps. [NAME] still unemployed.
[287] Client [NAME] came in. This writer completed intake, ROI signed, [ORG] confirmation number given. ONE 7-DAY BUS PASS PROVIDED. Next visit set for Tuesday 2pm.
[288] This writer met with [NAME] in person at the office. [NAME] reports housing is unstable and he is staying with a friend week to week. This writer asked what is needed to keep the room and avoid another move. [NAME] is job searching and wants work close to the bus line. This writer went to the computer lab with [NAME] and sent a referral to [ORG] Workforce for job leads and resume help. This writer provided a day bus pass for interviews and job search tasks. This writer set next contact for Wednesday at 10am.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 278: "This writer contacted [ORG] housing authority, waitlist confirmed." may show checking the waitlist noted in Note 277
- Note 279: "This writer checked [ORG] portal with client present and confirmed case still processing." may show checking on the pending benefits
- Note 281: "This writer scheduled next check-in for Thursday at 1030am." may show setting a next appointment
- Note 288: "This writer set next contact for Wednesday at 10am." may show setting a next appointment
Can't tell:
- Note 283: records a visit to PES; the notes do not say what happened at PES or what follow-up came from it
- Note 280: records the client working on replacing a lost state ID; it does not say whether this was the ID and working phone number from Note 277
- Note 279: records a call to ask about waitlist status; the notes do not say whether the client has been offered housing
To talk about: Which documents and contact details does the client still need for the housing and benefits steps in these notes?
```

---

## Sample 5: case 86w2, client 86, notes 108 to 119

### Input: case notes

```text
[108] Client [NAME] texts today from outside and reports still sleeping unsheltered. [NAME] is in an acute mental health episode and has trouble staying on one topic. case manager keeps the exchange focused and goes over immediate needs and safe places to go tonight. Case Manager sets up a plan for [NAME] to check in again later today by text. Case Manager also goes over the ID barrier from last contact and confirms the Social Security card and birth certificate are still missing. A referral form is completed based on worker observation and saved to [CASE], using the ROI on file for [ORG].
[109] In office. went over housing leads on [ORG] list, set up two calls to landlords; client remains unsheltered.
[110] Case Manager met with client in the office after [NAME] from [ORG] shared that client is still looking for work. Case Manager set up an email and helped submit two online applications (warehouse and dishwashing), then went over what to bring if called in. Case Manager also pulled up [ORG] listings and gave client contact numbers for two rooms for rent, client planned to call today and return if—
[111] Case Manager spoke with client by phone while client is currently hospitalized and not able to talk long. Case Manager contacted the clerk at [ORG] court to confirm the next hearing date and request the current docket number be sent to [EMAIL], case Manager set up a call back for Thursday at 130pm once client is available. ***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***
[112] Client [NAME] comes in about SNAP cash benefits delay. Case Manager goes over ID paperwork for [ORG] benefits office, gives ONE day bus pass and ONE $10 [ORG] card.
[113] Case Manager went over [NAME]s SNAP cash delay and gave $25 toward his court fee, still unsheltered. ONE PREPAID PHONE PROVIDED.
[114] Case manager went to client home, client appeared in acute mental health episode but calm. Income verification form went over and signed, case manager informed client CM will follow up. INCOME VERIFICATION COMPLETED.
[115] Case Manager emails [NAME] after housing update request. Contacts [ORG] to check application status, no new decision. Client in acute episode, irritable in messages.
[116] case Manager met [NAME] in the community near [ADDRESS] to check in on housing. Client [NAME] is still focused on the [ORG] application and says nothing has moved. Case Manager informed [NAME] that [ORG] has not issued a decision yet, same as last check. Client is in an acute episode today, thoughts jump around, hard to stay on one topic. Appropriate affect, but low follow through. Case Manager went over what documents [ORG] keeps asking for. State ID and Social Security card copy. Client reports his ID is expired and he doesnt have a current card. Case Manager set up a plan for replacement ID, wrote down the [ORG] ID clinic hours and what to bring. Also started a fee waiver request for the birth certificate, still in progress. Client asked for help with money for basics while waiting. Case Manager gave a one-time $25 [ORG] assistance toward food from the flexible fund log. Client took the receipt slip, then drifted off topic, kept circling back to housing.
[117] Spoke with [NAME] by phone after he emailed documents for the [ORG] housing file, client is agitated and said, "they keep asking for the same stuff." Case Manager went over what was still missing (current state ID and SS card copy) and set up a plan for [NAME] to go to the [ORG] ID clinic Tuesday at 10am, then email photos to Case Manager
[118] Client [NAME] came to office, went over [ORG] file needs, set up phone plan. CLOTHING AND PHONE PROVIDED.
[119] Case Manager spoke with client [NAME] at [ORG] transitional housing after he reported chest tightness and said "my meds ran out." Case Manager set up a same-day visit with [ORG] clinic and sent a referral for ongoing primary care. Case Manager contacted other case manager [NAME] to gather details on clients current benefits and recent ER visits.
```

### Target card

```text
Looked for: setting next steps, following up on earlier work, trying again after no contact, adapting plans when circumstances change, planning with the client, and saying who does what
Seen:
- Note 110: "gave client contact numbers for two rooms for rent, client planned to call today" may show a call about rooms for rent planned for today
- Note 111: "request the current docket number be sent to [EMAIL]" may show the worker asking the court clerk to send the current docket number by email
- Note 115: "Contacts [ORG] to check application status, no new decision." may show checking on the housing application
- Note 117: "Case Manager went over what was still missing (current state ID and SS card copy)" may show reviewing what the housing file still needs from earlier notes
- Note 119: "Case Manager set up a same-day visit with [ORG] clinic" may show arranging a same-day clinic visit
Can't tell:
- Note 108: records immediate needs and safe places to go that night gone over during an acute mental health episode; the notes do not say where the client stayed that night and whether the episode eased
- Note 116: records a plan for replacement ID; it does not say whether this was the ID replacement and missing documents from Note 108
- Note 117: records an ID clinic visit set for Tuesday at 10am, with the state ID still missing; the notes do not say whether a replacement ID was obtained
- Tries again after no contact: no missed contact is written in these notes
To talk about: What is known about where the client went that night after the safety discussion in Note 108?
```
