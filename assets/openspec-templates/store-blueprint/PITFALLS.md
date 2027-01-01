# PITFALLS — __REPO__

Hard-won quirks for this repository only. Cap: 50 lines. One line per trap:
`symptom -> cause -> what to do`. Read before implementing; append when a future
session would otherwise waste time rediscovering it. No specs, no tutorials, no
style opinions.

## Local stack (shared defaults — keep only what bites this repo)

- MiniStack `ListQueues` returns a partial list right after `CreateQueue` -> the
  emulator is eventually consistent -> resolve queues with `get-queue-url` by name
  and retry, never by listing.
- `sns subscribe --protocol sqs` rejects the queue **URL** with
  "not a valid SQS ARN" -> pass `Attributes.QueueArn` (fetched with
  `--attribute-names All`, since `--attribute-names QueueArn` returns None).
- RedrivePolicy uses `maxReceiveCount`, not `maximumReceiveCount`, and must be a
  JSON string inside `--attributes` -> build the payload in a file and pass
  `file://` to dodge shell quoting.
- This machine's MiniStack serves **https** on :4566 with a local CA
  (`AUTH=true, USE_SSL=1`) -> `source ~/.openspec-templates/ministack.env` so
  `AWS_ENDPOINT_URL` and `AWS_CA_BUNDLE` are right; plain `http://` times out.

## Stack notes (fill in as discovered)

-
