# Changelog

## Unreleased (2026-12-25)

### Fixed
- `python -m ai_style_checker` now works from the parent folder, as the README and sentence_evolver use it
- Issue `context` is the whole sentence with the match (ai_patterns, claims, hedging), not the first 100 characters of the line, so sentence_evolver rewrites real sentences; "et al.", "Fig." and similar abbreviations do not end a sentence. A sentence that is wrapped over several lines is kept whole, too, and the mark of a list item or a quote is left out
- Issues about a whole paragraph have an empty `context`, not a cut-off paragraph start; the first words of the paragraph are in the message
- Line numbers are right for files with a YAML header, and a `---` inside the title does not end the header (also in `checkers.fingerprint --build`). A header after a byte order mark, as some Windows editors write it, is recognised
- The console report no longer stops with `UnicodeEncodeError` when it is piped on Windows
- `--format json` together with `-o` prints valid JSON
- `pip install .` works with current setuptools, and the package version matches the release (2026.4.2)

### Changed
- Without `sentence-transformers` the fingerprint reports `n/a` (JSON: `null`) as embedding distance, not 0.000
- Removed the `nlp` extra, which nothing used; the `deep` extra now lists only `sentence-transformers`
- CI: actions/checkout@v7, actions/setup-python@v7, Python 3.10 to 3.15, installs the package, read-only permissions
- README: status block, today's sample scores, what the score can and cannot show; unverifiable seven-manuscript table removed
- 26 tests

## 2026.04.2 (2026-04-17)

### Added
- Sentence-opener diversity checker (POS classification, Shannon entropy)
- Paragraph entropy variance checker
- Personal writing fingerprint (14 stylometric features + sentence-transformers centroid)
- Structure checker contribution to composite score
- Numeric citation pattern `[12]` in structure checker
- Adjectival past-participle exclusion in passive voice checker

### Fixed
- Capped per-pattern density to prevent single pattern (em-dashes) dominating score
- Replaced hardcoded `year > 2026` with `datetime.now().year`
- Only strip YAML frontmatter for `.qmd`/`.md` files (not `.tex`)
- Downgraded formulaic transitions from WARNING to INFO
- Removed false-positive terms: `landscape`, `paradigm shift`, `state-of-the-art`
- Include `context` field in JSON output for pipeline integration

## 2026.04.1 (2026-04-17)

### Added
- Initial release with 9 checkers: ai_patterns, burstiness, vocabulary, readability, hedging, passive_voice, structure, repetition, claims
- Composite AI likelihood score (0-100)
- Console, Markdown, and JSON output formats
- CI-friendly `--threshold` flag
- Sample AI-generated and human-written texts
- 14 tests
