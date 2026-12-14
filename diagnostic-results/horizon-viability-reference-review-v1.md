# Horizon reference for independent review

Status: source-checked draft. Independent reviewer signoff is pending.

Offsets are zero-based, half-open Unicode character offsets into the frozen document body after its generated header. Excerpts preserve extracted OCR. Relationship directions are as listed.

## Q001

Trace the recorded causes of the 2008 Branch 106129 and 2010 FAD138824 discrepancies. Distinguish the releases and the limits of individual attribution.

**1. POL00001313 [454, 488) · required**

> known software problem (PC0153498)

**2. POL00028898 [4295, 4335) · required**

> Cancel button during stock unit rollover

**3. POL00028898 [2386, 2415) · opposing**

> BSC have ruled out user error

- Passage 1 to passage 2 — DISTINCT_INCIDENT_OR_RELEASE
- Passage 2 to passage 3 — QUALIFIES

**Scope or missing evidence.** No shared code defect or independent reconstruction of individual losses is established by the incident records.

**Defensible interpretation.** Two records linking similar symptoms to software support separate documented incidents. They leave shared code and independent event-level causation open.

## Q002

Trace the Callendar Square mismatch mechanism and what the records report after S90.

**1. FUJ00083664 [1058, 1078) · required**

> Riposte lock problem

**2. FUJ00083721 [296, 361) · required**

> did give a discrepancy, but also a receipts and payments mismatch

**3. FUJ00083721 [718, 758) · required**

> stopped happening once S90 was installed

- Passage 1 to passage 2 — TECHNICAL_CORROBORATION
- Passage 2 to passage 3 — FOLLOWED_BY

**Scope or missing evidence.** A reported change after S90 leaves individual attribution open.

**Defensible interpretation.** The post-S90 change is consistent with the reported technical explanation. Timing alone leaves the cause of every branch discrepancy open.

## Q003

Reconcile Dalmellington Outreach incidents PC0246997 and PC0247207 with the proposed remedy.

**1. POL00028742 [17270, 17303) · opposing**

> Root Cause General - in Procedure

**2. FUJ00085913 [21142, 21195) · required**

> after applying the code patch issue has been resolved

**3. FUJ00083379 [3246, 3275) · required**

> proposal is to issue a hotfix

- Passage 1 to passage 2 — QUALIFIES
- Passage 2 to passage 3 — TECHNICAL_CORROBORATION

**Scope or missing evidence.** Administrative closure and a recorded fix answer different questions.

**Defensible interpretation.** Administrative closure can describe case handling while a separate incident records a code fix. Treat claims that the two records settle identical transactions as requiring an explicit link.

## Q004

Trace hardware replacement and competing explanations for the phantom transactions at FAD111025 and related calls.

**1. FUJ00086578 [274, 303) · required**

> Closed -- No fault in product

**2. FUJ00086682 [2712, 2787) · opposing**

> Complete replacement of the kit at the office has
> failed to resolve problem

**3. FUJ00086682 [6244, 6287) · opposing**

> either hardware,
> interference or user error

- Passage 1 to passage 2 — QUALIFIES
- Passage 2 to passage 3 — QUALIFIES

**Scope or missing evidence.** Persistence and competing explanations leave root cause unresolved.

**Defensible interpretation.** Persistence after hardware replacement undermines a definitive resolution. Hardware, interference and user error remain possible explanations across the related reports.

## Q005

Reconcile the separate cash and cheque discrepancies in PC0052526 and what the closure explains.

**1. FUJ00066821 [865, 881) · opposing**

> short in cash.pm

**2. FUJ00066821 [5105, 5135) · required**

> This gives a difference of 155

**3. FUJ00066821 [5453, 5504) · required**

> Defect cause updated to 39:General - User Knowledge

- Passage 1 to passage 2 — DISTINCT_OBSERVATION
- Passage 2 to passage 3 — QUALIFIES

**Scope or missing evidence.** Cheque closure leaves cash reconciliation open.

**Defensible interpretation.** A later note may resolve the cheque discrepancy while leaving the earlier cash shortage open. Combining the two amounts would change the question.

## Q006

Identify the scope and source limitations of the EPOSS/TIP and APS reconciliation specifications.

**1. FUJ00001367 [559, 572) · required**

> Status: Draft

**2. FUJ00001367 [6276, 6308) · required**

> deliver the business requirement

**3. FUJ00001567 [1975, 1998) · required**

> AP/IFS/048 4.0 10/04/00

- Passage 1 to passage 2 — QUALIFIES

**Scope or missing evidence.** The reference is neither the referenced document nor runtime evidence.

**Defensible interpretation.** A draft and associated-document reference establish documented control scope. They allow no inference of observed operation or verified corruption.

## Q007

Trace TPS correction delivery and escalation and distinguish them from financial-integrity verification.

**1. FUJ00001967 [9039, 9085) · required**

> daily transaction corrections file is received

**2. FUJ00001967 [9402, 9437) · required**

> with the Day J Service Level Target

**3. FUJ00001967 [7668, 7706) · opposing**

> should therefore not be used
> to verify

- Passage 1 to passage 2 — PROCEDURAL_DEPENDENCY
- Passage 1 to passage 3 — QUALIFIES

**Scope or missing evidence.** Documented delivery and escalation leave runtime success unverified.

**Defensible interpretation.** The procedure establishes a documented delivery and escalation mechanism. Its wording alone leaves successful operation at each branch open.

## Q008

Identify the Marine Drive 2004 assertions about kit or remming and which independent records could test them.

**1. POL00071236 [1524, 1577) · required**

> No problems occurred while remming in
> or with Lottery

**2. POL00071236 [10877, 10901) · required**

> cannot find any problems


**Scope or missing evidence.** The narrative does not supply independent contemporaneous ARQ or PEAK evidence. NONE_LOCATED describes search coverage only.

**Defensible interpretation.** The source establishes that assertions about remming or software checks were recorded. Independent ARQ or PEAK corroboration remains unestablished by those passages.

## Independent signoff

Verify the source offsets and meaning in the surrounding original record. Record accepted equivalent passages, changes, reviewer name, review date and a signed copy before freezing the evaluation. The reviewing party should have no access to matched-arm outputs.
