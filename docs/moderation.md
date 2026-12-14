# Week 9 moderation

The default post filter is `classifier` (`mshenoda/roberta-spam`) because it is
local, lightweight, and provides the lowest expected latency in the lab.
The quality, latency, and memory numbers below must be filled from the lab run
on this machine; the lab rerun is required before the demo:

- Lab posts quality: run `lab-09-two-spam-filters`
- Latency: run the two-filter benchmark
- Memory: record process RSS for the model

The active filter does not reject posts. If it fails, is missing, or returns
an invalid verdict, `/posts` and `PATCH /posts/{id}` create or update the post
with `spam_status: "unchecked"`. `/moderation/check` runs both filters and
returns `null` only for the filter that failed.

One known attack: obfuscated text, Unicode tricks, misspellings, or a post
written mostly as instructions can evade both statistical and structured-output
filters. Prompt text cannot change another post or a feed/search result because
both models receive only isolated text and post moderation only stores that
post's verdict.
