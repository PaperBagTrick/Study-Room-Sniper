# Elicitation record

The student survey covers how people search for rooms. The library and OIT questions cover the two services the project depends on.

| Source | Question to put to the source | Current evidence |
| --- | --- | --- |
| Enrolled UTD students | How often do room seekers have to check again? Which delay, watch cap and channel fit their workflow (Q5)? | [Pilot-ready survey](survey-draft.md). Pilot target: ten enrolled students. |
| McDermott Library reservations/systems staff | Is there a supported credential-free read? How many rooms/dates does a response cover? What cache rules, allowed rate and backoff apply? May an unofficial service alert students (Q1/Q2)? | [Public inventory observation and controlled experiment](../spikes/availability/README.md). On 11 November 2026 the library declined the project. It will not grant LibCal API access because that would expose confidential booking data, and it did not approve automated reads or alerts or offer a rate. The demo uses sample data and the stub. [Library reply](library-q1-q2-q4.md) |
| McDermott Library reservations staff | Which restrictions depend on the individual student, and which availability fields reliably describe capacity and bookable times (Q4)? | The library left Q4 unanswered on 11 November 2026, so P1's interim definition, which uses the library's free flag, stays. Actual eligibility is decided on the library booking page. [Library reply](library-q1-q2-q4.md) |
| UTD OIT and campus accessibility staff | Can this project register for NetID SSO? Which claims establish enrollment and supply email? Which accessibility standard applies? Can a watch retain a push subscription (Q3/Q6)? | On 11 November 2026 OIT said a UTD faculty or staff member must submit the NetID SSO request, so CON-01 in the [constraints](../constraints.md) depends on a faculty sponsor. OIT pointed to UTD's accessibility guidelines, which reference WCAG 2.1. QR-04's WCAG 2.2 AA target covers them. [OIT reply](oit-q3-q6.md) |

After each conversation, record the date, the stakeholder role, the question, a de-identified summary and its effect on the requirement IDs. The member who conducts the elicitation should commit the summary and link its review. Keep personal contact details and raw responses out of the public repository.
