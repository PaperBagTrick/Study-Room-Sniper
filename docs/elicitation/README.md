# Elicitation record

McDermott Library and UTD's Office of Information Technology (OIT) replied on 11 November 2026. The team uses sample availability and local profiles for the class demo.

| Source | Question | What we learned |
| --- | --- | --- |
| Enrolled UTD students | How often do students check the calendar? How long can they wait for an alert, how many watches do they need and how do they want to hear about openings (Q5)? | The [survey pilot](survey-draft.md) targets ten enrolled students. |
| McDermott Library | Can the app check availability without signing in and alert students? How often can it check (Q1, Q2)? | The [library declined access](library-q1-q2-q4.md) because the API would also expose private booking details. It did not approve automated checks or alerts, or set a polling rate. The [offline replay](../spikes/availability/README.md) uses simulated openings. |
| McDermott Library | Which booking limits depend on the student? Can we rely on the published times and room capacities (Q4)? | The [library reply](library-q1-q2-q4.md) left Q4 open. The app treats a free slot as a possible match. LibCal checks whether the student can book it. |
| UTD OIT | Who can request NetID sign-in, and which student details can the app receive (Q3)? | [OIT requires a faculty or staff member to submit the request](oit-q3-q6.md). The team still needs confirmation of which account details it can receive. |
| UTD OIT | Which accessibility standard applies (Q6)? | [OIT](oit-q3-q6.md) pointed to UTD guidelines that reference WCAG 2.1. The project target remains WCAG 2.2 AA (QR-04). |

Before enabling browser push, resolve whether the app may store a student's push subscription under QR-06. See the [design decisions](../decisions.md).

After each conversation, record the date, the person's role and what you asked. Summarize the answer and list the requirements it affects. Commit the summary and link the review. Keep contact details and raw responses out of the public repository.
