"""ツールのテスト（LLMもAPIキーも使わない）。"""

import json

from app import tools


def test_glossary_ids_are_unique_and_related_links_exist():
    terms = tools.load_glossary()
    ids = [t["id"] for t in terms]
    assert len(ids) == len(set(ids))
    for t in terms:
        for r in t["related"]:
            assert r in ids, f"{t['id']} の related に存在しない id: {r}"


def test_search_finds_term_by_name_and_alias():
    for query in ["LoRA", "lora", "Low-Rank Adaptation"]:
        hits = json.loads(tools.search_glossary(query))
        assert hits[0]["term"] == "LoRA", query


def test_search_finds_course_specific_term():
    hits = json.loads(tools.search_glossary("lecNN-start"))
    assert hits[0]["term"] == "lecNN-start タグ"


def test_search_limits_number_of_results():
    hits = json.loads(tools.search_glossary("エージェント"))
    assert 1 <= len(hits) <= tools.MAX_RESULTS


def test_search_reports_not_found():
    assert "見つかりませんでした" in tools.search_glossary("存在しない用語xyz")


def test_lecture_summary():
    assert "エージェント" in tools.get_lecture_summary(3)
    assert "まだありません" in tools.get_lecture_summary(99)


def test_make_quiz_returns_question_and_answer(monkeypatch):
    term = next(t for t in tools.load_glossary() if t["lecture"] == 2)
    monkeypatch.setattr(tools.random, "choice", lambda terms: terms[0])

    quiz = json.loads(tools.make_quiz(2))

    assert quiz == {
        "question": f"「{term['term']}」の意味は？",
        "answer": term["definition"],
    }


def test_make_quiz_rejects_lectures_outside_one_to_six():
    for lecture in (-1, 0, 7, 99):
        message = tools.make_quiz(lecture)

        assert message == "回数は1〜6の範囲で指定してください。"


def test_make_quiz_accepts_boundary_lectures():
    for lecture in (1, 6):
        assert json.loads(tools.make_quiz(lecture))["question"]


def test_make_quiz_reports_missing_lecture_even_within_numeric_bounds():
    message = tools.make_quiz(5)

    assert "第5回の用語が見つかりませんでした。" in message
    assert "クイズを作れる回:" in message


def test_default_question_of_lecture1_is_answerable_from_glossary():
    """第1回の既定の質問（app.ask）は、第3回のエージェントが用語集で正しく答えられること。"""
    from app.ask import DEFAULT_QUESTION

    assert "3レベル" in DEFAULT_QUESTION
    hits = json.loads(tools.search_glossary("3レベル"))
    assert hits[0]["term"] == "宿題の3レベル"
