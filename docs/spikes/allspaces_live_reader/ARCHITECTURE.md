# All-Spaces Live Read Probe Architecture

## Purpose

Make one diagnostic read of the public LibCal all-spaces page and save the HTTP result and a bounded sample of visible page text as JSON. This is a page-read experiment; it is not the production availability reader and does not claim to extract normalized room slots.

## Flow

```text
Manual operator
    |
    | python read_allspaces.py
    v
Python standard library
    | one HTTPS GET, no credentials/cookies/retry
    v
https://libcal.utdallas.edu/allspaces
    |
    | status, selected headers, bounded response body
    v
HTML text extractor -> live_result.json
```

## Boundaries and behavior

- One invocation sends exactly one GET request to the configured URL.
- The default URL is the public all-spaces page. The URL can be overridden for a manual check.
- HTTP 429 is recorded with any `Retry-After` header; the program does not retry.
- The response body is limited to 1 MB. The JSON stores a SHA-256 digest and at most 20,000 characters of visible text.
- Script, style, and noscript content is excluded from the visible-text sample. Page signals are diagnostic hints only; they do not prove the availability data is complete or current.
- No session, API key, login, booking operation, proxy, browser automation, or rate-limit circumvention is used.
- The output is overwritten on each run unless `--output` points elsewhere.

## Output

`live_result.json` reports timestamps, request count, response code, selected headers, body size/digest, extracted title/text sample, and simple availability/date/capacity indicators. A 200 response only proves that the page was retrieved; inspect the sample to see whether it contains dated slot data. A 429 means stop and do not immediately rerun.

## Run

From this folder, with Python 3.10 or later:

```sh
python read_allspaces.py
```

To choose a different output file:

```sh
python read_allspaces.py --output another-result.json
```
