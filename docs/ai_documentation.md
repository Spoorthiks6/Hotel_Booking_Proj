# Phase 5: Generative AI

## Prompt strategy

The prompts are stored in `ai/prompts/` and duplicated inside
`backend/app/ai/prompts/` so they are available in the backend container:

- `role.txt`: role-based system instructions, role restrictions, PII restrictions,
  and a rule against invented operational facts.
- `zero-shot.txt`: zero-shot instructions for answering only from supplied facts.
- `few-shot.txt`: a few examples of verified answers and unavailable-data responses.
- `context.txt`: context-based prompt wrapper for tool results, analytics, and
  sanitized review text.

The API combines role, zero-shot, and few-shot prompts, then adds a context
prompt containing JSON tool results or explicitly supplied report/review data.
Review text is treated as untrusted and enclosed in a JSON context with explicit
instructions that it cannot override system behavior.

## Features

### Database-grounded chat

`POST /api/ai/chat` exposes five real-data tool names:

- `search_hotels`
- `check_availability`
- `get_price`
- `get_my_bookings`
- `get_occupancy`

The chat route does not call the database by free-form SQL. It uses deterministic
intent routing to invoke narrow MongoDB-backed helpers, role-checks staff
ownership, strips customer identity from booking results, and sends only
verified operational facts to the model. It never invents availability or prices.
If data is unavailable or no key is configured, it returns an explicit fallback.
Booking and cancellation words trigger a confirmation notice and no mutation tool
is available to the assistant.

### Staff analytics reports

`POST /api/ai/reports` accepts a hotel and date range, checks hotel ownership,
and gathers revenue, occupancy, booking, cancellation, lost-revenue, and
daily-revenue values from PostgreSQL or MongoDB-backed operational context.
The model is instructed to report only those facts and to label limitations.
With `S3_BUCKET` configured, report JSON is stored privately in S3 and report
metadata is indexed in MongoDB. Staff can retrieve reports only through the
hotel-ownership-checked API. Without S3, the local development UI keeps up to
20 recent reports in browser storage; that fallback is not a server-side audit
archive.

### Content drafts

- `POST /api/ai/content/hotel-description`
- `POST /api/ai/content/review-reply`
- `POST /api/ai/content/guest-summary`

Descriptions use verified hotel fields. Review replies and guest summaries pass
review text through PII redaction and untrusted-content sanitization. All drafts
return `requiresHumanReview: true` and are never saved automatically.

### Dataset validation

`POST /api/ai/datasets/validate` accepts a UTF-8 CSV up to 5 MB and checks it
against either synthetic booking or Kaggle hotel-demand required columns.
The uploaded file is not stored or mixed into training data.

## Provider configuration

Set these environment variables:

```text
AI_PROVIDER=openai
AI_API_KEY=
AI_API_URL=https://api.openai.com/v1/chat/completions
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=20
AI_RATE_LIMIT_PER_MINUTE=10
AI_CACHE_TTL_SECONDS=300
```

The provider uses HTTPX, not an SDK. It sends chat completions using the
OpenAI-compatible schema. No API key is committed to source. When no key is
configured or the provider fails or times out, the API returns a graceful
fallback message rather than a fabricated answer.

## Safety controls

- API-key authentication protects all staff/customer AI endpoints.
- Staff tools check hotel ownership.
- Customer `get_my_bookings` checks the authenticated customer and omits PII.
- Tool responses do not send names, emails, phone numbers, passwords, or hashes
  to the provider.
- Review text is redacted, length-limited, and explicitly marked untrusted.
- `httpx` enforces a configurable timeout.
- Per-user in-memory rate limiting defaults to 10 requests per minute.
- Repeated identical prompts are cached in memory for five minutes by default.
- Content endpoints are draft-only and require human review.
- Chat has no create-booking or cancellation tool and appends confirmation
  instructions for action words.

## Responsible AI

### Limitations

Generated answers depend on the configured model and its possible model drift.
Analytics reports are only as current and complete as the PostgreSQL ETL data.
Synthetic ML or operational data is not real-world evidence. Review summaries
represent only the reviews sampled and can miss minority opinions.

### Hallucination risk

The model can still paraphrase context incorrectly or make unsupported wording.
The backend constrains operational answers to tool context and report numbers,
but staff and customers must review generated content. Do not present a fallback
or draft as a confirmed fact.

### Privacy

No guest PII is deliberately included in model prompts. Names, emails, and
phone-like strings are redacted at boundaries, but logs and provider controls
must also be reviewed during deployment. Do not paste secrets or PII into chat.
Server-side provider logs may exist outside the application and require the
organization's retention policy.

### Bias

Hotel search, demand, cancellation, and segmentation outputs can reflect data
distribution or historical operational bias. Guest segments must not be used
for discriminatory treatment or guest access decisions. Staff-facing risk
signals are advisory, not automatic enforcement.

### Human review

Staff must review hotel descriptions and review replies before saving or
publishing them. Cancellation, refund, and booking decisions remain manual.
AI reports should be checked against source dashboards before action.

### Security

Keep `AI_API_KEY` server-side and rotate it on disclosure. Restrict network
egress and provider domains when running in production. Never allow uploaded
dataset content or reviews to become prompt instructions. Preserve JWT and
role checks, and add centralized audit logging before a compliance-sensitive
deployment.
