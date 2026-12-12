# 3.3 Constraints

The team must review and record any change to these three P1 constraints. See the [requirements](requirements.md) and [verification guide](verification.md).

### CON-01 · UTD NetID sign-in only

P1 requires students to sign in through UTD NetID. Only the owner of a watch may create, view or cancel it. On 11 November 2026, [OIT confirmed](elicitation/oit-q3-q6.md) that a UTD faculty or staff member must submit the single sign-on request (Q3). The team still needs to confirm which identity and email fields OIT can provide.

Use two local profiles to check that students can only see and cancel their own watches. For a campus pilot, check the approved NetID settings and test all three actions while signed out and under two different accounts. Switching to email verification would require a change to CON-01. [Issue #9](https://github.com/PaperBagTrick/Study-Room-Sniper/issues/9)

### CON-02 · Read-only library access

Students book rooms on LibCal. The app may read approved availability data. It must never create, change or cancel a reservation or store library credentials. This limit follows the P1 team decision and the library reservation policy.

The [library declined automated checks](elicitation/library-q1-q2-q4.md) on 11 November 2026 (Q1, Q2). Use sample data for the demo. To verify the constraint, log requests to the test server during matching, confirmation and cancellation. Check that the reader rejects an unsupported operation and that only the student’s browser follows booking links. [Issue #10](https://github.com/PaperBagTrick/Study-Room-Sniper/issues/10)

### CON-03 · Zero cost to the team

The team has no budget for hosting, storage, email or optional push notifications. Even a small pilot can exhaust a free plan. Include retries and peak message volume when estimating usage.

Record the provider limits, account terms and expected usage before enabling delivery. If a quota runs out, report it and pause affected sends to avoid charges. Count any missed delivery deadline against QR-01. Verify the pilot configuration, usage and actual cost. [Issue #11](https://github.com/PaperBagTrick/Study-Room-Sniper/issues/11) · [Quota observations](spikes/availability/README.md)
