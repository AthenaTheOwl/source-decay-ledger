# source-decay-ledger

<!-- night-shift -->
[![Scout. Who found the paper?](night-shift.png)](https://athena-site-six.vercel.app/labs/?q=source-decay-ledger)

A newsletter can earn credit for finding a paper while the paper earns the citation. [Trace the two records](https://github.com/AthenaTheOwl/source-decay-ledger/blob/c315eda663174ef6ab339bae3546e7ea13758567/README.md#L7) · [Project map](https://athena-site-six.vercel.app/labs/?q=source-decay-ledger)

<sub>Night Shift by Vignesh Gopalakrishnan · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Barlow Semi Condensed](https://github.com/google/fonts/tree/main/ofl/barlowsemicondensed) (OFL 1.1) · [Credits](night-shift.json)</sub>
<!-- /night-shift -->

Four of the six lead citations in the December 25 Field Brief are OpenAI or Anthropic writing about their own work. One is a research paper and one is METR's outside assessment. The [December 25 source review](decisions/citation-review/2026-W52.md) opens each original beside its issue line. Earlier reviews cover the [December 9 and 18 editions](decisions/citation-review/2026-W51.md) and the [five before them](decisions/citation-review/2026-W50.md).

## What it does

The ledger answers two questions. Which original source backs a published signal? The dated [citation reviews](decisions/citation-review) link each claim to its publisher. Which subscription first surfaced that item? When that attribution is available, the append-only discovery ledger counts each source’s 30-day and 90-day yield and produces a [scored memo](decisions/source-registry). Keeping those records separate lets a newsletter surface a story that an original paper verifies.

## Try it

Open the latest committed review offline. The December issue counts published citations. The June example exercises the separate discovery-yield scoring pipeline.

```bash
uv run sdl show
uv run sdl show --edition citations
uv run sdl show --edition scores --week 2026-W25
```

## Live demo

The dashboard opens the latest published citation review. Select the scored ledger to inspect the historical subscription verdicts or try the scoring model with your own inputs.

```bash
uv run --with streamlit streamlit run streamlit_app.py
```

## How it connects

- [ai-field-brief](https://github.com/AthenaTheOwl/ai-field-brief): the brief this
  ledger keeps honest. It gets a typed source-quality input instead of a flat
  subscription list.
- [brief-calibration](https://github.com/AthenaTheOwl/brief-calibration): uses the
  same provenance ledger as the ground-truth source layer behind its per-category
  Brier scoring.

The item-to-source graph the ledger builds is the part the others reuse: any
downstream brief app can ask where a claim came from and get a sourced edge back,
not a guess.

## Run the loop

```bash
uv sync

# 1. Validate the source registry
python -m source_decay_ledger validate

# 2. Append one brief-item-to-source row
python -m source_decay_ledger append \
  --week 2026-W25 \
  --source ai-daily-brief \
  --evidence-url https://example.com/brief-item \
  --published-on 2026-06-19

# 3. Verify the append-only invariant
python -m source_decay_ledger append-only-check

# 4. Score this week's sources
python -m source_decay_ledger score --week 2026-W25

# Reconstruct yield observed by an explicit cutoff during a brief backfill
python -m source_decay_ledger score --week 2026-W40 --as-of 2026-10-04T23:59:59Z

# 5. Write the weekly verdict memo
python -m source_decay_ledger memo --week 2026-W25
cat decisions/source-registry/2026-W25.md

# Or: dry-run the whole loop without touching disk
python -m source_decay_ledger --week 2026-W26 --dry-run
```

v0.1 ships the first end-to-end loop: registry, append-only ledger, weekly scoring,
and the KEEP/PROBATION/DROP memo, all from the CLI. 8 seed sources committed, 55
tests passing. OPML import and backfill land in spec 0003. See
`specs/0002-design/` for the v0.1 scope cuts.

`--week` labels the output; `score --as-of` sets the observation cutoff. Counts
use `appended_at`, including both window boundaries and excluding observations
after the cutoff. A late backfill retains its actual append time. Each score row
records its cutoff as `as_of`, and `memo`, `show`, and the Streamlit demo measure
source age against it; score files written before that field are aged at the end
of their ISO week (or now, if that week has not ended), so their day counts can
run up to six days later than a memo written mid-week. The current registry is still used, so historical source
membership requires a separate registry snapshot; a source whose `added_on` falls
after the cutoff gets no verdict. Existing ledger rows remain append-only. See
[DEC-SDL-002](decisions/DEC-SDL-002-as-of-observations.md).

```bash
uv run pytest -q
# expect: 60 passed

uv run ruff check src tests
# expect: All checks passed

python scripts/voice_lint.py decisions/ README.md
# expect: voice_lint: clean
```

## Layout

```
src/source_decay_ledger/
  registry.py    typed Source model + load/validate
  ledger.py      append-only writer + sha256 manifest
  score.py       per-source 90d / 30d counts
  memo.py        ranked yield + KEEP/PROBATION/DROP + diff vs prior week
  cli.py         argparse subcommands; composes the loop
data/
  sources.yaml   the registry (8 seed sources)
  ledger/        weekly JSONL files + .manifest.jsonl
  scores/        weekly per-source score files
decisions/
  DEC-SDL-001-yield-thresholds.md
  DEC-SDL-002-as-of-observations.md
  source-registry/YYYY-Wnn.md   the weekly memo
scripts/
  voice_lint.py  vendored minimum banlist
specs/
  0001-foundation/   the original 12 R-SDL-* requirements
  0002-design/       v0.1 narrowed scope (this is what shipped)
tests/               60 tests across 5 files
```

## License

MIT. See [LICENSE](LICENSE).
