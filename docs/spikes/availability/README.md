# Can the reader find a free slot in time?

This replay tests whether one reader can check every room within two minutes while tracking 200 active watches. It allows at most 20 requests per rolling minute, including confirmations.

## What the public pages showed

On 3 November 2026, the library index listed nine group rooms and eight smart rooms. The group calendar returned HTTP 429. The all-rooms page failed to load, and the smart-room page showed the calendar legend without dated slots in the text we retrieved. We used simulated openings for the replay.

[Library index](https://libcal.utdallas.edu/) · [Group rooms](https://libcal.utdallas.edu/spaces?gid=6673&lid=3972) · [Smart rooms](https://libcal.utdallas.edu/spaces?lid=4255) · [All rooms](https://libcal.utdallas.edu/allspaces)

## Reproduce the experiment

From this directory, run the replay with Python 3.10 or later. It uses only the standard library. Compare the JSON output with the [recorded run](result.json). A failed check raises an error.

```sh
python replay.py
```

Over one simulated day, 100 slots open in five groups of 20. Each slot fits one watch. A second watch requests the same time for a group too large for the room. One extra slot disappears between the first read and confirmation. The reader polls a room every six seconds and checks it again three seconds later if it finds new matches.

| Measurement | Observed in the replay |
| --- | ---: |
| Scheduled room polls / extra confirmation reads | 14,400 / 86 |
| Longest gap between consecutive polls of the same room | 102 s |
| Peak requests in any rolling 60 s, confirmations included | 20 |
| Watch and slot pairs that triggered alerts / withdrawn slots skipped | 100 / 1 |
| Time to simulated email acceptance with a 5 s delay | 100/100 within 180 s, p95 103 s, max 109 s |
| Time to simulated email acceptance with a 90 s delay | 87/100 within 180 s, p95 188 s, max 194 s |

Both runs used the same 100 openings. The 95th percentile includes the simulated email delay. Each recipient had one matching slot. In UC-02, one student can match several rooms in a cycle. If the first room matches, the app could wait another 96 seconds to check the last room before confirming the first match again.

## Decision for P3

Keep one reader and a shared request limit. On 11 November 2026, [McDermott Library declined automated checks](../../elicitation/library-q1-q2-q4.md), so the demo uses sample data.

In the P2 scenario, checking 17 rooms across seven dates separately would take 119 requests. The project limit allows only 40 in two minutes. To meet both limits, an approved source would need to cover several rooms or dates per request. Otherwise, the team would need to revise the requirements.

With a 90-second email delay, 87 of 100 alerts met the deadline. QR-01 requires at least 95. In a pilot, measure the time from each opening to acceptance at a test mailbox, including the wait for other rooms in the same cycle. Check daily message volume before choosing a provider.

As of 3 November 2026, Resend listed a free limit of 100 emails a day, exactly the 100 distinct recipients in this fixture. Firebase listed Cloud Messaging at no cost. Account eligibility, delivery to UTD addresses, handling of push subscriptions under QR-06 and real demand remain open for CON-03. [Resend pricing](https://resend.com/pricing) · [Firebase pricing](https://firebase.google.com/pricing)

## Independent rerun
8 November 2026 · Isaam Memon · Python 3.13.3 on Windows, fresh clone of main.
`python replay.py` completed with no failed checks, and its JSON output matched result.json exactly.
