"""Tests for all checker modules.

Run: python -m pytest tests/ -v
Or:  python tests/test_checkers.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import checkers.fingerprint
from checkers.ai_patterns import AIPatternChecker
from checkers.burstiness import BurstinessChecker
from checkers.vocabulary import VocabularyChecker
from checkers.readability import ReadabilityChecker
from checkers.hedging import HedgingChecker
from checkers.passive_voice import PassiveVoiceChecker
from checkers.structure import StructureChecker
from checkers.repetition import RepetitionChecker
from checkers.claims import ClaimChecker
from checkers.base import Severity, blank_frontmatter, sentence_at
from cli import check_file
from report import compute_ai_score

ROOT = Path(__file__).resolve().parent.parent


# ── Fixtures ──────────────────────────────────────────────────────────

AI_TEXT = """
It is worth noting that digital transformation has become a pivotal aspect
of modern business operations. Furthermore, this study delves into the
multifaceted landscape of organizational change. Moreover, we leverage
comprehensive data to underscore the transformative potential of emerging
technologies. Additionally, the findings highlight the critical importance
of strategic alignment. Consequently, it is crucial to acknowledge that
organizations must harness cutting-edge approaches.

Studies have shown that approximately 25% of firms fail to achieve their
digital transformation goals. It is important to note that this represents
a significant challenge. Furthermore, many researchers have explored the
synergy between technology and outcomes. Moreover, it should be mentioned
that our approach could potentially lead to groundbreaking results.

In this context, the methodology leverages a mixed-methods design. The
framework endeavors to elucidate the complex interplay between variables.
To this end, we harness advanced analytical techniques to bolster our
understanding of the phenomena under investigation.

In conclusion, this study has demonstrated that digital transformation
represents a pivotal challenge. The findings highlight the critical
importance of strategic alignment and organizational culture. Furthermore,
it is worth noting that the results underscore the transformative potential.
"""

HUMAN_TEXT = """
We tested 14 model tripods at 100g in dry silica sand with relative densities
of 65% and 85%. Each tripod had three buckets of diameter 4 m and embedment
ratios from 0.5 to 2.0 at prototype scale.

Monotonic capacity normalised by unit weight times diameter cubed collapses
onto a single curve when plotted against embedment ratio. Relative density
had a secondary effect: capacity at 85% exceeded 65% by only 12%, while
doubling L/D from 0.5 to 1.0 increased capacity by 180%.

Cyclic tests at 0.6 times ultimate capacity showed two-phase behaviour. In
the first 200 cycles, stiffness increased as the sand densified. Beyond 200
cycles, stiffness degraded monotonically. Net capacity loss at 1000 cycles
was 18 plus or minus 3%.

At 0.4 times ultimate, no measurable degradation occurred. At 0.8 times
ultimate, rapid degradation led to failure at cycle 340 on average. Pore
pressure measurements confirmed drained conditions throughout.

The beam-on-nonlinear-Winkler-foundation model uses modified API p-y springs
with small-strain initial stiffness from finite element analysis. The model
predicts monotonic capacity within 7% and cyclic degradation within 11%.

Two findings matter. First, embedment ratio governs capacity more than soil
density. This contradicts the API assumption that capacity scales primarily
with soil strength. Second, cyclic degradation at moderate load levels is
gradual and predictable. The logarithmic law holds, which helps lifetime
predictions. But at 0.8 times ultimate, rapid failure suggests a threshold.
"""


# ── Test functions ────────────────────────────────────────────────────

def test_ai_patterns_detects_ai_text():
    checker = AIPatternChecker()
    result = checker.check(AI_TEXT)
    assert len(result.issues) > 15, f"Expected >15 AI patterns, got {len(result.issues)}"
    assert result.metrics["density_per_1k_words"] > 20

    # Should find specific patterns
    messages = [i.message for i in result.issues]
    assert any("filler phrase" in m.lower() for m in messages)
    assert any("transition" in m.lower() for m in messages)


def test_ai_patterns_low_on_human():
    checker = AIPatternChecker()
    result = checker.check(HUMAN_TEXT)
    assert result.metrics["density_per_1k_words"] < 10


def test_burstiness_flags_ai():
    checker = BurstinessChecker()
    result = checker.check(AI_TEXT)
    cv = result.metrics.get("cv_sentence_length")
    assert cv is not None
    assert cv < 0.45, f"AI text should have low CV, got {cv}"


def test_burstiness_human_is_higher():
    checker = BurstinessChecker()
    ai_result = checker.check(AI_TEXT)
    human_result = checker.check(HUMAN_TEXT)
    ai_cv = ai_result.metrics.get("cv_sentence_length", 0)
    human_cv = human_result.metrics.get("cv_sentence_length", 0)
    assert human_cv > ai_cv, f"Human CV ({human_cv}) should exceed AI CV ({ai_cv})"


def test_vocabulary_on_ai():
    checker = VocabularyChecker()
    result = checker.check(AI_TEXT)
    assert result.metrics["ttr"] > 0
    assert result.metrics["hapax_ratio"] > 0


def test_readability_on_both():
    checker = ReadabilityChecker()
    ai_result = checker.check(AI_TEXT)
    human_result = checker.check(HUMAN_TEXT)
    assert ai_result.metrics["flesch_reading_ease"] is not None
    assert human_result.metrics["flesch_reading_ease"] is not None
    assert ai_result.metrics["flesch_kincaid_grade"] > 0


def test_hedging_flags_high_density():
    checker = HedgingChecker()
    result = checker.check("The results could potentially suggest that this may possibly work.")
    # Even a short text with hedges should register non-zero
    assert result.metrics["total_hedges"] > 0
    # High density in a short sentence = flagged
    assert result.metrics["hedge_density_per_1k"] > 25


def test_hedging_low_on_human():
    checker = HedgingChecker()
    result = checker.check(HUMAN_TEXT)
    assert result.metrics["hedge_density_per_1k"] < 15


def test_passive_voice():
    checker = PassiveVoiceChecker()
    passive_text = (
        "The experiment was conducted by the team. "
        "The results were analyzed carefully. "
        "The data was collected over six months. "
        "The samples were prepared in the lab. "
        "The findings were presented at the conference. "
        "The hypothesis was supported by the evidence. "
        "The model was validated against field data. "
        "The parameters were calibrated iteratively. "
        "The boundary conditions were specified clearly. "
        "The mesh was refined until convergence. "
        "The simulation was run on a cluster. "
        "The output was post-processed in Python. "
    )
    result = checker.check(passive_text)
    assert result.metrics["passive_ratio"] > 0.3


def test_structure_abstract():
    checker = StructureChecker()
    text = "# Abstract\n\nShort.\n\n# Introduction\n\nSome intro text here with enough words."
    result = checker.check(text)
    has_short_abstract = any("abstract" in i.message.lower() and "short" in i.message.lower() for i in result.issues)
    assert has_short_abstract


def test_repetition_detects_restatement():
    checker = RepetitionChecker()
    text = (
        "# Introduction\n\n"
        "Digital transformation represents a pivotal challenge for modern organizations. "
        "The findings highlight the critical importance of strategic alignment.\n\n"
        "# Methods\n\nWe used surveys.\n\n"
        "# Conclusions\n\n"
        "Digital transformation represents a pivotal challenge for modern organizations. "
        "The findings highlight the critical importance of strategic alignment."
    )
    result = checker.check(text)
    assert result.metrics["intro_conclusion_similarity"] > 0.1


def test_claims_flags_vague():
    checker = ClaimChecker()
    text = "Studies have shown that 50% of buildings are at risk. Many researchers agree."
    result = checker.check(text)
    has_vague = any("vague" in i.message.lower() for i in result.issues)
    assert has_vague


def test_claims_flags_future_ref():
    checker = ClaimChecker()
    # Use format that matches the regex: (Author, Year) without "et al."
    text = "According to prior work (Smith, 2035), the results are compelling."
    result = checker.check(text)
    has_future = any("fabricated" in i.message.lower() or "future" in i.message.lower() for i in result.issues)
    assert has_future


def test_composite_score_ai_higher():
    checkers = [
        AIPatternChecker(), BurstinessChecker(), VocabularyChecker(),
        ReadabilityChecker(), HedgingChecker(), PassiveVoiceChecker(),
        StructureChecker(), RepetitionChecker(), ClaimChecker(),
    ]
    ai_results = [c.check(AI_TEXT) for c in checkers]
    human_results = [c.check(HUMAN_TEXT) for c in checkers]

    ai_score = compute_ai_score(ai_results)
    human_score = compute_ai_score(human_results)

    assert ai_score["score"] > human_score["score"], (
        f"AI score ({ai_score['score']}) should exceed human score ({human_score['score']})"
    )
    assert ai_score["score"] > 30, f"AI score should be > 30, got {ai_score['score']}"
    assert human_score["score"] < 30, f"Human score should be < 30, got {human_score['score']}"


_LONG_LINE = (
    "The tripod foundations were tested at three load levels in dense sand over two weeks. "
    "It is worth noting that the stiffness changed after the first cycles. "
    "Many researchers have studied this effect. "
    "The model may potentially explain the trend. Capacity fell by 18%."
)


def test_issue_context_is_the_whole_flagged_sentence():
    """sentence_evolver rewrites `context`: it must be the sentence with the match, not a cut line."""
    cases = [
        (AIPatternChecker(), "It is worth noting that", "It is worth noting that the stiffness changed after the first cycles."),
        (ClaimChecker(), "Many researchers", "Many researchers have studied this effect."),
        (HedgingChecker(), "may potentially", "The model may potentially explain the trend."),
    ]
    for checker, match, sentence in cases:
        hits = [i for i in checker.check(_LONG_LINE).issues if i.match.lower() == match.lower()]
        assert hits, f"{checker.name}: '{match}' not flagged"
        assert hits[0].context == sentence, f"{checker.name}: context={hits[0].context!r}"


def test_abbreviations_do_not_end_a_sentence():
    """Scientific text is full of "et al. (2024)" and "Fig. 3"."""
    line = ("The tests are described first. Kim et al. (2024) may potentially explain the trend in Fig. 3 "
            "and Eq. (4), e.g. Table 2. Capacity fell.")
    start = line.index("may potentially")
    assert sentence_at(line, start, start + 15) == (
        "Kim et al. (2024) may potentially explain the trend in Fig. 3 and Eq. (4), e.g. Table 2.")


def test_context_of_a_wrapped_sentence():
    """Many Markdown files are wrapped at 80 columns: the sentence goes on in the next line."""
    text = AI_TEXT + (
        "\n## Results\n"
        "Settlement grew, see Fig. 3 and Kim et al. (2024). The rest is\nnoise. It is worth noting that\n"
        "X holds. Nothing else.\n"
        "- It is important to note that a list\n  item can wrap. Notably, it ends.\n"
        "> 1. Moreover, a quote can hold a list.\n"
        "| never | 18% |\n"
    )
    issues = [i for checker in (AIPatternChecker(), HedgingChecker(), ClaimChecker())
              for i in checker.check(text).issues if i.line > 0]
    assert len(issues) > 30
    for i in issues:
        assert i.match in i.context, f"{i.match!r} not in {i.context!r}"
        assert i.context in text, f"not a part of the source: {i.context!r}"
    contexts = {i.context for i in issues}
    for sentence in ("It is worth noting that\nX holds.", "Notably, it ends.", "| never | 18% |",
                     "It is important to note that a list\n  item can wrap.",
                     "Moreover, a quote can hold a list."):
        assert sentence in contexts, sentence


def test_long_text_without_blank_lines():
    """The time must not grow with the square of the length: publishing_engine waits for 30 seconds."""
    text = "Furthermore, studies have shown that it could potentially hold.\n" * 1000
    start = time.perf_counter()
    assert len(AIPatternChecker().check(text).issues) >= 1000
    assert time.perf_counter() - start < 10


def test_paragraph_issues_have_no_context():
    """A paragraph is not a sentence to rewrite; its first words are in the message."""
    issues = StructureChecker().check("This is one short sentence. " * 12).issues
    hits = [i for i in issues if "Very long paragraph" in i.message]
    assert len(hits) == 1
    assert hits[0].context == ""
    assert "This is one short sentence." in hits[0].message


def test_python_m_from_parent_folder():
    """README and sentence_evolver: `python -m ai_style_checker` must work from the parent folder."""
    import subprocess
    repo = Path(__file__).resolve().parent.parent
    if repo.name != "ai_style_checker":
        return  # clone has another folder name; the command cannot apply
    out = subprocess.run(
        [sys.executable, "-m", "ai_style_checker", str(repo / "sample" / "human_written.md"),
         "--format", "json", "--checkers", "burstiness"],
        cwd=str(repo.parent), capture_output=True, text=True, timeout=300,
    )
    assert out.returncode == 0, out.stderr[-500:]
    assert '"ai_score"' in out.stdout


def test_frontmatter_keeps_line_numbers():
    text = '---\ntitle: "A --- B"\nauthor: X\n---\n\nIt is worth noting that this is line 6.\n'
    body = blank_frontmatter(text)
    assert "title" not in body and "author" not in body
    issue = AIPatternChecker().check(body).issues[0]
    assert text.split("\n")[issue.line - 1].startswith(issue.match)
    assert blank_frontmatter("No header.\n---\nText") == "No header.\n---\nText"


def test_fingerprint_leaves_out_the_whole_header():
    """The rest of a header behind a "---" in the title is not a paragraph of the author."""
    paragraph = "Every paragraph of this text has more than twenty words. " * 3
    original = checkers.fingerprint._get_embed_model
    checkers.fingerprint._get_embed_model = lambda: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manuscript.qmd"
            path.write_text(f'---\ntitle: "A --- B"\nabstract: {paragraph}\n---\n\n{paragraph}\n',
                            encoding="utf-8")
            assert checkers.fingerprint.build_fingerprint([path])["n_paragraphs"] == 1
    finally:
        checkers.fingerprint._get_embed_model = original


def test_header_after_a_byte_order_mark():
    """Windows editors can begin a file with this mark. The header is not text then, either."""
    header = '---\ntitle: "It is worth noting that piles move"\n---\n\n'
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "manuscript.qmd"
        path.write_text(header + "We measured the scour depth in sand.\n", encoding="utf-8-sig")
        results, _ = check_file(path, [AIPatternChecker()])
    assert not results[0].issues


def test_fingerprint_reports_no_distance_without_embeddings():
    original = checkers.fingerprint._get_embed_model
    checkers.fingerprint._get_embed_model = lambda: None
    try:
        result = checkers.fingerprint.FingerprintChecker(
            fingerprint_path=str(ROOT / "fingerprint.json")).check(HUMAN_TEXT)
    finally:
        checkers.fingerprint._get_embed_model = original
    assert result.metrics["mean_style_similarity"] > 0
    assert result.metrics["mean_embedding_distance"] is None
    assert "embed dist=n/a" in result.summary


def _run_cli(*args, **env):
    return subprocess.run([sys.executable, str(ROOT / "cli.py"), *args], capture_output=True,
                          env={**os.environ, **env},
                          timeout=300)  # sentence-transformers, if installed, loads for a minute


def test_cli_runs_on_a_legacy_code_page():
    """The console report holds characters that cp949 and other code pages lack."""
    result = _run_cli(str(ROOT / "sample/ai_generated.md"), PYTHONIOENCODING="cp949")
    assert result.returncode == 0, result.stderr.decode("cp949", "replace")
    assert b"AI Likelihood Score" in result.stdout


def test_json_output_stays_valid_with_a_report_file():
    with tempfile.TemporaryDirectory() as tmp:
        result = _run_cli(str(ROOT / "sample/human_written.md"),
                          "--format", "json", "-o", str(Path(tmp) / "report.md"))
        assert "ai_score" in json.loads(result.stdout)
        assert (Path(tmp) / "report.md").exists()


def test_each_file_of_a_folder_gets_its_own_report():
    """Papers often have one folder each, with the same file name in all of them."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("paper1", "paper2"):
            (Path(tmp) / "papers" / name).mkdir(parents=True)
            shutil.copy(ROOT / "sample/human_written.md", Path(tmp) / "papers" / name / "manuscript.md")
        _run_cli(str(Path(tmp) / "papers"), "--glob", "*.md", "-o", str(Path(tmp) / "report.md"))
        reports = sorted(p.name for p in Path(tmp).glob("*_report.md"))
        assert reports == ["paper1_manuscript_report.md", "paper2_manuscript_report.md"]


# ── Runner ────────────────────────────────────────────────────────────

def run_all():
    """Simple test runner without pytest dependency."""
    tests = [
        test_issue_context_is_the_whole_flagged_sentence,
        test_abbreviations_do_not_end_a_sentence,
        test_context_of_a_wrapped_sentence,
        test_long_text_without_blank_lines,
        test_paragraph_issues_have_no_context,
        test_frontmatter_keeps_line_numbers,
        test_fingerprint_leaves_out_the_whole_header,
        test_header_after_a_byte_order_mark,
        test_fingerprint_reports_no_distance_without_embeddings,
        test_cli_runs_on_a_legacy_code_page,
        test_json_output_stays_valid_with_a_report_file,
        test_each_file_of_a_folder_gets_its_own_report,
        test_python_m_from_parent_folder,
        test_ai_patterns_detects_ai_text,
        test_ai_patterns_low_on_human,
        test_burstiness_flags_ai,
        test_burstiness_human_is_higher,
        test_vocabulary_on_ai,
        test_readability_on_both,
        test_hedging_flags_high_density,
        test_hedging_low_on_human,
        test_passive_voice,
        test_structure_abstract,
        test_repetition_detects_restatement,
        test_claims_flags_vague,
        test_claims_flags_future_ref,
        test_composite_score_ai_higher,
    ]

    passed = 0
    failed = 0
    errors = []

    for test in tests:
        name = test.__name__
        try:
            test()
            passed += 1
            print(f"  PASS  {name}")
        except AssertionError as e:
            failed += 1
            errors.append((name, str(e)))
            print(f"  FAIL  {name}: {e}")
        except Exception as e:
            failed += 1
            errors.append((name, f"{type(e).__name__}: {e}"))
            print(f"  ERROR {name}: {type(e).__name__}: {e}")

    print(f"\n{passed} passed, {failed} failed out of {len(tests)} tests")

    if errors:
        print("\nFailures:")
        for name, msg in errors:
            print(f"  {name}: {msg}")

    return failed == 0


if __name__ == "__main__":
    print("Running ai_style_checker tests...\n")
    success = run_all()
    sys.exit(0 if success else 1)
