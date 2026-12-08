# All-Spaces Live Page Probe

This isolated experiment makes one read-only request to the public LibCal all-spaces page. It records the HTTP result and a bounded sample of visible page text in `live_result.json`. It does not change the existing synthetic availability replay.

Run from this directory with Python 3.10 or later:

```sh
python read_allspaces.py
```

The default run targets `https://libcal.utdallas.edu/allspaces`. Each run sends one GET, does not authenticate, and does not retry. If the response is HTTP 429, treat it as a stop signal; do not rerun immediately. Check any `Retry-After` value and obtain library guidance before repeated reads.

The JSON is a diagnostic record, not a parsed availability feed. A successful page response may contain only a shell that loads availability with JavaScript; inspect `page.visible_text_sample` and the boolean signals. No automatic retry, endpoint discovery, or browser-session reuse is implemented.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the data flow and limits. Existing simulation and results remain in [the availability replay folder](../availability/README.md).
