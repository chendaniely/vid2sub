"""local-ai's speech service's answers, read by vid2sub's OpenAI parser (spec §9.2, §22.3, S22).

The service (Qwen3-ASR 1.7B with its forced aligner, on the Spark) answers in OpenAI's
`verbose_json`: an ISO language code, one segment per chunk, and top-level words that are literal
spans of the text. So `parse_openai` reads it unchanged, and vid2sub has no Qwen endpoint parser
(Phase 2 plan, Task 20; local-ai's design: "vid2sub's parser doesn't change"). The contract tests
run over every answer in `ANSWERS`; `tests/fixtures/speech-service/README.md` says how each was
made. A file is named `<clip>.<the language vid2sub should read>.json`.
"""

import json
from pathlib import Path

import pytest

from vid2sub.parse.openai import parse_openai

FIXTURES = Path(__file__).parent / "fixtures" / "speech-service"
ANSWERS = ["documented-shape.en.json", "jfk-14s.en.json"]


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def answer(text, words, *, language="en", duration=5.0):
    """An answer in the service's shape (its `answer_for`): one segment from the first word's
    start to the last word's end, or none when there are no words."""
    timed = [{"word": w, "start": s, "end": e} for w, s, e in words]
    segments = ([{"id": 0, "start": timed[0]["start"], "end": timed[-1]["end"], "text": text}]
                if timed else [])
    return {"language": language, "text": text, "duration": duration, "segments": segments,
            "words": timed}


@pytest.mark.parametrize("name", ANSWERS)
def test_an_answer_has_an_iso_language_one_segment_and_words_that_are_spans_of_its_text(name):
    data = load(name)
    assert set(data) == {"language", "text", "duration", "segments", "words"}
    assert data["language"] == name.rsplit(".", 2)[1]
    [seg] = data["segments"]
    assert seg["text"] == data["text"] and data["text"].strip()
    assert data["words"] and all(w["word"] in data["text"] for w in data["words"])
    assert all(isinstance(w["start"], int | float) and w["end"] >= w["start"]
               for w in data["words"])


@pytest.mark.parametrize("name", ANSWERS)
def test_every_word_of_an_answer_comes_back_timed_with_the_texts_punctuation(name):
    data = load(name)
    parsed = parse_openai(data)
    assert parsed.language == name.rsplit(".", 2)[1]
    assert parsed.language_probs == {parsed.language: 1.0}
    [seg] = parsed.segments
    assert seg.aligned and len(seg.words) == len(data["words"])
    assert all(w.timed and 0 <= w.start_ms <= w.end_ms for w in seg.words)
    assert [w.start_ms for w in seg.words] == sorted(w.start_ms for w in seg.words)
    assert "".join(w.text for w in seg.words) == seg.text == data["text"]


def test_the_documented_shape_gives_the_clips_words_with_their_commas_and_full_stops():
    seg = parse_openai(load("documented-shape.en.json")).segments[0]
    assert [w.text for w in seg.words[:6]] == ["be", " very", " brief.", " I", " am", " delighted"]
    assert seg.words[8].text == " here," and seg.words[19].text == " occasion."
    assert (seg.start_ms, seg.end_ms) == (320, 13_840)


def test_cantonese_comes_back_as_yue_with_its_chinese_punctuation_on_the_word_before():
    data = answer("我哋去飲茶，好唔好？",
                  [(ch, i * 0.2, i * 0.2 + 0.2) for i, ch in enumerate("我哋去飲茶好唔好")],
                  language="yue", duration=2.0)
    parsed = parse_openai(data)
    assert parsed.language == "yue"
    assert [w.text for w in parsed.segments[0].words] == [
        "我", "哋", "去", "飲", "茶，", "好", "唔", "好？"]


def test_punctuation_inside_a_word_and_a_spaced_dash_keep_the_chunks_timings():
    # Each word runs from its unit's first letter or digit to its last, so "3.5" stays whole, and
    # takes in all but the last space of the gap after it ("dollars -"), since attach_punctuation
    # rebuilds a gap from at most one space (local-ai's serve.py, literal_spans and fit_the_gaps).
    data = answer("It cost 3.5 dollars - A - B.",
                  [("It", 0.0, 0.25), ("cost", 0.3, 0.55), ("3.5", 0.6, 0.85),
                   ("dollars -", 0.9, 1.15), ("A -", 1.2, 1.45), ("B", 1.5, 1.75)], duration=3.0)
    [seg] = parse_openai(data).segments
    assert [w.text for w in seg.words] == ["It", " cost", " 3.5", " dollars -", " A -", " B."]
    assert seg.aligned and seg.text == "It cost 3.5 dollars - A - B."


def test_silence_or_music_is_an_answer_with_no_segments_and_no_words():
    # The service promises `segments: []` and `words: []` and nothing about `language` (its
    # `answer_for` sends the package's), so only that is asserted: a success, with nothing in it.
    parsed = parse_openai(answer("", [], language="en"))
    assert parsed.segments == ()


def test_a_chunk_the_aligner_couldnt_place_is_one_unaligned_segment_with_its_text():
    data = {"language": "en", "text": "Hello there.", "duration": 2.0,
            "segments": [{"id": 0, "start": 0.0, "end": 2.0, "text": "Hello there."}],
            "words": []}
    [seg] = parse_openai(data).segments
    assert seg.words == () and seg.text == "Hello there."
    assert (seg.start_ms, seg.end_ms) == (0, 2_000)


@pytest.mark.parametrize("code", ["zh", "yue", "en", "ja", "ko"])
def test_each_language_the_service_names_by_its_iso_code_is_read_as_that_code(code):
    parsed = parse_openai(answer("hi", [("hi", 0.0, 0.5)], language=code))
    assert parsed.language == code and parsed.language_probs == {code: 1.0}


def test_a_language_outside_the_five_is_read_as_none():
    # The service sends any other language as the package's own name, lower-cased.
    parsed = parse_openai(answer("bonjour", [("bonjour", 0.0, 0.5)], language="french"))
    assert parsed.language is None and parsed.language_probs == {}
