import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from skills import extract_skills, all_skills, skill_category


def test_extracts_simple_skill():
    assert "Python" in extract_skills("We use Python daily.")


def test_word_boundary_rejects_substring_match():
    # "Pythonic" must not register as "Python" -- this is the exact class
    # of bug this taxonomy is designed to avoid (see the Go/R exclusions).
    assert "Python" not in extract_skills("We write Pythonic code.")


def test_multiword_skill_matches_with_normal_spacing():
    assert "Machine Learning" in extract_skills("Experience with Machine Learning required.")


def test_punctuated_skill_names_match():
    assert "C++" in extract_skills("Strong C++ background needed.")
    assert "Node.js" in extract_skills("Built with Node.js and Express.")


def test_case_insensitive():
    assert "SQL" in extract_skills("must know sql well")


def test_empty_text_returns_empty_list():
    assert extract_skills("") == []
    assert extract_skills(None) == []


def test_go_and_r_are_not_in_taxonomy():
    # Deliberately excluded: verified false-positive collision with the
    # common word "go" and the German gender-suffix "(r)" in real data.
    assert "Go" not in all_skills()
    assert "R" not in all_skills()


def test_skill_category_lookup():
    assert skill_category("Python") == "Languages"
    assert skill_category("Docker") == "Cloud/Infra"
    assert skill_category("totally-unknown-skill") == "Other"
