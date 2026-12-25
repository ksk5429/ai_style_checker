# AI Style Checker

> **Status, 25 December 2026:** paused since April 2026; the tool runs as described. Today the 26 tests pass, `python cli.py` and `python -m ai_style_checker` work, and the two samples score 78.8 (AI sample) and 15.6 (human sample). The score is a rule-based style score, not proof of who or what wrote a text.
> Checked by an AI agent on Windows with Python 3.10 to 3.15; not checked by a person. The embedding part of the fingerprint ran on one PC (Python 3.12, `sentence-transformers` 5.4.0).

Detect AI-generated writing patterns in academic manuscripts. 12 modular checkers including statistical analysis, personal writing fingerprinting, and sentence-opener diversity scoring.

## What It Detects

| Checker | What It Finds | Max points in score |
|---------|---------------|-----------------|
| **sentence_openers** | Monotonous sentence starters (The/This/It domination) | 15 |
| **burstiness** | Uniform sentence lengths (CV < 0.35) | 20 |
| **entropy** | Uniform paragraph information density | 15 |
| **ai_patterns** | Filler phrases, flowery verbs, promotional language | 25 |
| **vocabulary** | Low vocabulary diversity, uniform TTR across sections | 15 |
| **fingerprint** | Deviation from author's personal writing style | 0 (issues only) |
| **hedging** | Stacked hedges, epistemic overload | 15 |
| **repetition** | Repeated n-grams, conclusion restating introduction | 10 |
| **claims** | Unsupported quantitative claims, vague attributions | 10 |
| **structure** | Undefined acronyms, citation density, paragraph length | 10 |
| **passive_voice** | Excessive passive voice ratio (flags > 40%; > 50% adds points) | 5 |
| **readability** | Suspiciously uniform readability across sections | 0 (metrics only) |

The points come from `compute_ai_score()` in `report.py`; the total is capped at 100.

## Quick Start

```bash
# Get the code. Python 3.10+ is enough, nothing has to be installed.
git clone https://github.com/ksk5429/ai_style_checker
cd ai_style_checker

# Check a manuscript
python cli.py manuscript.qmd

# Check with Markdown report output
python cli.py manuscript.qmd -o report.md

# Check all .qmd files in a directory
python cli.py papers/ --glob "*.qmd"

# JSON output for CI integration
python cli.py manuscript.qmd --format json

# Fail CI if AI score exceeds threshold
python cli.py manuscript.qmd --threshold 30

# Run specific checkers only
python cli.py manuscript.qmd --checkers ai_patterns,sentence_openers,burstiness
```

`pip install .` adds the same tool as the command `ai-style-checker`.

In the JSON output, `context` is the sentence that holds the flagged phrase, as written in the source; `sentence_evolver` rewrites it. Simple rules for English find its start and end, so an initial such as "J. B. Hansen" can cut it short. Phrases are searched line by line, and one that is broken over two lines is not found: 4 of 73 hits were missing in a copy of the AI sample wrapped at 80 columns (same score).

## Personal Writing Fingerprint

Build a stylometric fingerprint from your published papers, then check new manuscripts against it:

```bash
# Build fingerprint from your known papers (one-time); each folder holds a manuscript.qmd
python -m checkers.fingerprint --build \
    --corpus-dir papers/paper1 papers/paper2 papers/paper3 \
    --output fingerprint.json

# Now every check automatically compares against your fingerprint
python cli.py new_manuscript.qmd
```

The fingerprint uses 14 stylometric features + sentence-transformers embedding centroid (384-dimensional). Paragraphs that deviate from your personal style are flagged -- whether AI-written or just inconsistent. Without `sentence-transformers` only the 14 features are compared, and the report shows `embed dist=n/a`.

The `fingerprint.json` in this repository was built from the author's own papers (4 files, 389 paragraphs), so by default every text is compared with the author's style. The fingerprint adds no points to the score. On 25 December 2026 both samples matched it closely (style similarity 0.99 for the AI sample, 0.98 for the human sample), so it did not tell them apart.

With `sentence-transformers` the mean embedding distance was 0.52 for the human sample and 0.98 for the AI sample. That is no proof of style either: the human sample is about foundations, like the author's papers, and the AI sample is about business, so the distance shows the subject. It flagged 14 and 15 of the 15 paragraphs. Loading the model makes every run about 45 seconds longer.

## AI Likelihood Score

Composite score (0-100) combining weighted signals from 10 of the 12 checkers (fingerprint and readability report but add no points):

| Score | Interpretation |
|-------|----------------|
| 0-20 | Very likely human-written |
| 20-40 | Mostly human, minor AI patterns |
| 40-60 | Mixed signals -- needs human review |
| 60-80 | Strong AI signals detected |
| 80-100 | Very likely AI-generated |

**What the score can and cannot show.** It counts style patterns with fixed rules and thresholds: filler phrases, uniform sentence lengths, uniform paragraphs, vague attributions and so on. A high score means the text has many of these patterns and deserves a careful human read. It is not proof that a text was written by an AI, and a low score is not proof that a person wrote it: careful human writers can score high, and edited AI text can score low. The thresholds were set by hand and have not been calibrated on a labelled corpus. All rules are for English: a text in another language gets a score, too, but it means nothing (60 Korean sentences scored 5.0).

## Samples, measured 25 December 2026

`python cli.py sample/<file>.md` with all 12 checkers, without `sentence-transformers`:

| Sample | Words | Score | Label | Points from | Burstiness CV | Noun-phrase openers |
|--------|-------|-------|-------|-------------|---------------|---------------------|
| `ai_generated.md` | 691 | 78.8 | Strong AI signals detected | ai_patterns 25, burstiness 20, entropy 15, claims 10, structure 5, hedging 2.2, repetition 1.7 | 0.193 | 28% |
| `human_written.md` | 649 | 15.6 | Very likely human-written | structure 5.5, burstiness 5, ai_patterns 4.6, hedging 0.4 | 0.470 | 26% |

On these two texts the filler patterns, sentence-length uniformity and paragraph uniformity separate the samples; sentence openers add no points to either. Two texts are an illustration, not a validation. An earlier version of this README reported scores for seven manuscripts and named sentence-opener diversity as the strongest discriminator; those manuscripts are not in this repository, so the claim could not be checked and was removed.

## Architecture

```
ai_style_checker/
├── cli.py                      # CLI entry point
├── report.py                   # Report generator (console + Markdown + JSON)
├── fingerprint.json            # Author's personal writing fingerprint
├── checkers/                   # 12 modular detectors
│   ├── base.py                 # Issue/CheckerResult dataclasses, Checker protocol
│   ├── sentence_openers.py     # Word-list opener classification + Shannon entropy
│   ├── entropy.py              # Paragraph-level information density variance
│   ├── fingerprint.py          # Personal writing style comparison
│   ├── ai_patterns.py          # 13 regex pattern banks (capped density)
│   ├── burstiness.py           # Sentence-length CV analysis
│   ├── vocabulary.py           # TTR, hapax ratio, section uniformity
│   ├── readability.py          # Flesch, Kincaid, Fog, Coleman-Liau
│   ├── hedging.py              # Hyland taxonomy + AI stacking patterns
│   ├── passive_voice.py        # Passive/active ratio + adjectival exclusion
│   ├── structure.py            # Acronyms, citations (numeric + author-year)
│   ├── repetition.py           # N-gram repetition, intro/conclusion similarity
│   └── claims.py               # Unsupported claims, vague attributions
├── tests/
│   └── test_checkers.py        # 26 tests
├── sample/
│   ├── ai_generated.md         # AI-style sample (scored 78.8 on 25 Dec 2026)
│   └── human_written.md        # Human-style sample (scored 15.6 on 25 Dec 2026)
└── pyproject.toml
```

## Key Design Decisions

1. **Zero core dependencies** -- base checkers run on Python 3.10+ stdlib only. Optional `sentence-transformers` for fingerprinting.

2. **12 modular checkers** -- each is independent. Add your own by implementing the `Checker` protocol (`check(text, lines=) -> CheckerResult`).

3. **Capped pattern density** -- each pattern type is capped at 5 occurrences for scoring, preventing technical terms (em-dashes, domain keywords) from dominating the score.

4. **Personal fingerprinting** -- not just "is this AI?" but "does this sound like YOU?" Built from your own corpus.

5. **CI-friendly** -- `--threshold` returns exit code 1 if score exceeds limit. `--format json` for programmatic consumption.

## Roadmap

- [x] Sentence-opener diversity (word-list opener classification, Shannon entropy)
- [x] Paragraph entropy variance
- [x] Personal writing fingerprint (sentence-transformers)
- [x] A/B scoring in sentence_evolver (its own heuristic check; it does not call this checker)
- [ ] GPT-2 perplexity scoring for deep detection
- [ ] Binoculars integration (zero-shot, model-based)
- [ ] DOCX input support (via python-docx)
- [x] GitHub Actions workflow for automated checking (tests and both samples on every push)

## Ecosystem

Part of the academic writing toolkit:

| Repo | Purpose |
|------|---------|
| **ai_style_checker** | Detect AI writing patterns (this repo) |
| [sentence_evolver](https://github.com/ksk5429/sentence_evolver) | Multi-agent sentence rewriting with 10 writer personas |
| [publishing_engine](https://github.com/ksk5429/publishing_engine) | .qmd to publication DOCX (7 document types) |
| [manuscript_pipeline](https://github.com/ksk5429/manuscript_pipeline) | Orchestrator chaining all engines |
| [pdf_search_engine](https://github.com/ksk5429/pdf_search_engine) | Multi-source academic PDF search and download |

## License

Apache 2.0
