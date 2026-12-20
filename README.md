# PackFresh

Freshness and provenance receipts for agent knowledge packs, before you share them.

Packing knowledge for an agent is getting easy. Keeping that knowledge true is
the hard part. A verified digest only proves the file did not change. It does
not prove the price inside is still current, that anyone owns the claim, or
that a secret did not slip into a note. PackFresh audits a plain folder of
knowledge files and gives you a receipt: what is expired, what expires soon,
what has no owner or source, what looks secret, and a manifest digest you can
pin next to the pack.

It is original TechAura code, standard library only, and read-only. It never
modifies the folder it inspects and never calls the network.

## What it checks

- `review_by` (also `expires`, `valid_until`) dates: expired, expiring soon,
  missing, or unparseable
- Missing `owner` and missing `source` metadata
- Secret-like lines such as `api_key: ...` or `password = ...`
- Unfinished markers: TODO, FIXME, TBD
- Duplicate titles across files, a common sign of two competing versions
- A SHA-256 digest per file and one manifest digest for the whole pack
- A clean-file score from 0 to 100

Metadata can live in YAML style frontmatter or in plain `key: value` lines at
the top of a file. See `examples/prices.md`.

## Usage

```bash
python3 packfresh.py ./knowledge
python3 packfresh.py ./knowledge --json
python3 packfresh.py ./knowledge --warn-days 14
python3 packfresh.py ./knowledge --fail-on-expired   # exit 1 for CI
python3 packfresh.py ./knowledge --min-score 90      # exit 1 below 90
python3 packfresh.py ./knowledge --lang ur-roman     # Roman Urdu summary
```

Example output:

```text
PackFresh: 3 files, score 33/100, 1 expired, 1 expiring soon, 1 missing owner, 0 secret-like lines.
  offers/old-discount.md: expired
  prices.md: expiring-soon
  support/faq.md: missing-owner
  manifest sha256: 9f2c...
```

## Why

Example: a small business packs its prices, opening hours, and refund policy
for a WhatsApp agent. The pack verifies perfectly, but the discount page
expired last month and nobody owns the refund policy. The agent then quotes a
dead offer with total confidence. PackFresh flags both files before the pack
ships, so a human reviews them first.

Verification proves integrity. Freshness and ownership are separate questions,
and they need their own receipt.

## Tests

```bash
python3 -m unittest
```

## Licence

MIT, see [LICENSE](LICENSE). Built by [TechAura](https://techaurah.com).
