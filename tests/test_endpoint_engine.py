import json
from email import policy
from email.parser import BytesParser
from pathlib import Path

import numpy as np
import pytest
from fakes import FakeServer, closed_port_url

from vid2sub import detect
from vid2sub.config import Config, Endpoint, ModelEntry
from vid2sub.engines.base import Chunk, EngineError
from vid2sub.engines.clients import KeyRing, RunPolicy
from vid2sub.engines.endpoint import EndpointEngine

SECRET = "spark-secret-123"
WHISPER = {"language": "japanese", "segments": [{"text": "こんにちは", "start": 0.0, "end": 1.0,
           "words": [{"word": "こん", "start": 0.0, "end": 0.5, "t_dtw": -1, "probability": 0.9},
                     {"word": "にちは", "start": 0.5, "end": 1.0, "t_dtw": -1,
                      "probability": 0.8}]}],
           "language_probabilities": {"ja": 0.97, "zh": 0.02}}


def engine(url, model="whisper-large-v3-turbo", extra=None):
    cfg = Config(endpoints={"spark": Endpoint(base_url=url, key_env="SPARK_API_KEY")},
                 models={"turbo": ModelEntry(catalog="whisper-large-v3-turbo", endpoint="spark",
                                             model=model, parser="whisper.cpp", local=True,
                                             request_extra=extra or {})})
    return EndpointEngine("turbo", cfg.models["turbo"], cfg, RunPolicy(),
                          KeyRing(environ={"SPARK_API_KEY": SECRET}))


def chunk():
    return Chunk(index=3, samples=np.zeros(16_000, dtype=np.int16),
                 encode=lambda s: b"fLaC-fake")


def test_a_chunk_is_uploaded_with_a_neutral_name_the_key_and_the_settings():
    with FakeServer([(200, WHISPER, {})]) as srv:
        result = engine(srv.url).transcribe(chunk(), language="ja", prompt="工藤新一.")
    req = srv.requests[0]
    assert req.path == "/v1/audio/transcriptions"
    assert req.headers["authorization"] == f"Bearer {SECRET}"
    form = req.form()
    assert form["file"] == ("chunk-0003.flac", b"fLaC-fake")
    assert form["model"][1] == b"whisper-large-v3-turbo"
    assert form["language"][1] == b"ja"
    assert form["prompt"][1] == "工藤新一.".encode()
    assert form["response_format"][1] == b"verbose_json"
    assert [w.text for w in result.parsed.segments[0].words] == ["こん", "にちは"]


def test_the_entrys_request_extra_goes_with_each_chunk_beside_vid2subs_own_fields():
    with FakeServer([(200, WHISPER, {})] * 3) as srv:
        with_extra = engine(srv.url, extra={"max_context": 0})
        with_extra.transcribe(chunk(), language="zh", prompt="")
        with_extra.transcribe(chunk(), language="zh", prompt="")
        engine(srv.url).transcribe(chunk(), language="zh", prompt="")
    for req in srv.requests[:2]:
        form = req.form()
        assert form["max_context"][1] == b"0"
        assert form["model"][1] == b"whisper-large-v3-turbo"
        assert form["language"][1] == b"zh"
        assert form["response_format"][1] == b"verbose_json"
    assert "max_context" not in srv.requests[2].form()


def test_language_detection_returns_the_servers_probabilities():
    with FakeServer([(200, WHISPER, {})]) as srv:
        assert engine(srv.url).detect_language(chunk())["ja"] == 0.97
        assert "language" not in srv.requests[0].form()


def test_a_401_names_the_variable_to_export_and_never_shows_the_key():
    with FakeServer([(401, {"error": {"message": f"bad key {SECRET}"}}, {})]) as srv, \
            pytest.raises(EngineError) as err:
        engine(srv.url).transcribe(chunk(), language="ja", prompt="")
    assert err.value.kind == "auth" and "SPARK_API_KEY" in err.value.hint
    assert SECRET not in str(err.value) and SECRET not in err.value.hint


def test_a_redirect_is_never_followed():
    with FakeServer([(200, WHISPER, {})]) as target, \
            FakeServer([(307, b"", {"location": target.url + "/audio/transcriptions"})]) as srv, \
            pytest.raises(EngineError) as err:
        engine(srv.url).transcribe(chunk(), language="ja", prompt="")
    assert target.requests == []
    assert err.value.kind == "bad_response"


@pytest.mark.parametrize("status, payload, headers, kind, retry", [
    (413, {"error": {"message": "too big"}}, {}, "too_large", None),
    (429, {"error": {"message": "busy"}}, {"retry-after": "7"}, "refused", 7.0),
    (409, {"error": {"code": "no_fit", "message": "doesn't fit"}, "retry_after_s": 30}, {},
     "refused", 30.0),
    (500, {"error": {"message": "boom"}}, {}, "server", None),
])
def test_server_answers_become_error_kinds(status, payload, headers, kind, retry):
    with FakeServer([(status, payload, headers)]) as srv, \
            pytest.raises(EngineError) as err:
        engine(srv.url).transcribe(chunk(), language="ja", prompt="")
    assert err.value.kind == kind and err.value.retry_after == retry


def test_an_unreachable_server_suggests_the_tunnel():
    with pytest.raises(EngineError) as err:
        engine(closed_port_url()).transcribe(chunk(), language="ja", prompt="")
    assert err.value.kind == "connection" and "make tunnel" in err.value.hint


def test_a_substitute_model_is_refused():
    with FakeServer([(200, WHISPER, {"x-spark-model": "some-other-model"})]) as srv, \
            pytest.raises(EngineError, match="some-other-model"):
        engine(srv.url).transcribe(chunk(), language="ja", prompt="")


def test_the_engine_takes_its_chunk_limit_from_the_catalog():
    e = engine("http://127.0.0.1:9/v1")
    assert e.max_chunk_s == 300 and e.name == "whisper.cpp"
    assert e.stamp().label == "whisper-large-v3-turbo@unknown"


OPENAI = {"language": "english",
          "segments": [{"start": 0, "end": 2, "text": " Hello, world."}],
          "words": [{"word": "Hello", "start": 0.1, "end": 0.5},
                    {"word": "world", "start": 0.6, "end": 1.0}]}


def openai_engine(url):
    cfg = Config(endpoints={"spark": Endpoint(base_url=url, key_env="SPARK_API_KEY")},
                 models={"oa": ModelEntry(endpoint="spark", model="whisper-1", parser="openai",
                                          local=True)})
    return EndpointEngine("oa", cfg.models["oa"], cfg, RunPolicy(),
                          KeyRing(environ={"SPARK_API_KEY": SECRET}))


def field_values(req, name):
    message = BytesParser(policy=policy.HTTP).parsebytes(
        b"Content-Type: " + req.headers["content-type"].encode() + b"\r\n\r\n" + req.body)
    return [part.get_payload(decode=True) for part in message.iter_parts()
            if part.get_param("name", header="content-disposition") == name]


def test_an_openai_entry_asks_for_word_and_segment_times_and_parses_openai_json():
    with FakeServer([(200, OPENAI, {})]) as srv:
        engine = openai_engine(srv.url)
        result = engine.transcribe(chunk(), language=None, prompt="")
    req = srv.requests[0]
    assert engine.name == "openai"
    assert req.form()["response_format"][1] == b"verbose_json"
    assert sorted(field_values(req, "timestamp_granularities[]")) == [b"segment", b"word"]
    assert [w.text for w in result.parsed.segments[0].words] == [" Hello,", " world."]


def test_a_malformed_answer_is_a_bad_response_not_a_raw_exception():
    bad = {"language": "english",
           "segments": [{"text": "a", "start": 0, "end": 1, "avg_logprob": "abc"}]}
    with FakeServer([(200, bad, {})]) as srv, \
            pytest.raises(EngineError) as err:
        engine(srv.url).transcribe(chunk(), language="ja", prompt="")
    assert err.value.kind == "bad_response"


def test_whisper_cpp_detection_without_probabilities_knows_nothing():
    no_probs = {k: v for k, v in WHISPER.items() if k != "language_probabilities"}
    with FakeServer([(200, no_probs, {})]) as srv:
        assert engine(srv.url).detect_language(chunk()) == {}


def test_openai_detection_reports_the_language_it_decoded_in():
    with FakeServer([(200, {"language": "japanese", "segments": []}, {})]) as srv:
        assert openai_engine(srv.url).detect_language(chunk()) == {"ja": 1.0}


# Phase 2, Task 20: local-ai's speech service, Qwen3-ASR with its forced aligner (S22)

SPEECH_ANSWER = json.loads((Path(__file__).parent / "fixtures" / "speech-service"
                            / "documented-shape.en.json").read_text(encoding="utf-8"))
ZH_ANSWER = {"language": "zh", "text": "我们走吧。", "duration": 2.0,
             "segments": [{"id": 0, "start": 0.1, "end": 0.9, "text": "我们走吧。"}],
             "words": [{"word": ch, "start": 0.1 + i * 0.2, "end": 0.3 + i * 0.2}
                       for i, ch in enumerate("我们走吧")]}


def speech_engine(url):
    """local-ai's how-to config for its speech service (no key, `parser = "openai"`), beside the
    Spark's front, whose key must never reach it."""
    cfg = Config(endpoints={"spark": Endpoint(base_url=url, key_env="SPARK_API_KEY"),
                            "spark-speech": Endpoint(base_url=url)},
                 models={"spark-qwen": ModelEntry(catalog="qwen3-asr-1.7b",
                                                  endpoint="spark-speech", model="qwen3-asr-1.7b",
                                                  parser="openai", local=True)})
    return EndpointEngine("spark-qwen", cfg.models["spark-qwen"], cfg, RunPolicy(),
                          KeyRing(environ={"SPARK_API_KEY": SECRET}))


def test_a_qwen3_asr_model_is_named_qwen3_asr_whatever_its_parser_and_takes_qwens_chunk_limit():
    e = speech_engine("http://127.0.0.1:9/v1")
    assert e.name == "qwen3-asr" and e.max_chunk_s == 180
    assert e.stamp().engine == "qwen3-asr" and e.stamp().label == "qwen3-asr-1.7b@unknown"


def test_the_speech_service_gets_vid2subs_own_codes_and_no_key_and_its_words_come_back_timed():
    with FakeServer([(200, SPEECH_ANSWER, {})]) as srv:
        result = speech_engine(srv.url).transcribe(chunk(), language="yue", prompt="")
    req = srv.requests[0]
    form = req.form()
    assert req.path == "/v1/audio/transcriptions"
    assert form["file"] == ("chunk-0003.flac", b"fLaC-fake")
    assert form["model"][1] == b"qwen3-asr-1.7b" and form["language"][1] == b"yue"
    assert SECRET not in json.dumps(req.headers)
    words = result.parsed.segments[0].words
    assert [w.text for w in words[:3]] == ["be", " very", " brief."]
    assert all(w.timed for w in words) and result.parsed.language == "en"


def test_chinese_the_speech_service_hears_is_mandarin_not_whispers_ambiguous_zh():
    samples = np.zeros(16 * 60_000, dtype=np.int16)
    with FakeServer(responder=lambda req: (200, ZH_ANSWER, {})) as srv:
        found = detect.detect(speech_engine(srv.url), samples, [(0, 60_000)], 60_000,
                              encode=lambda s: b"fLaC-fake")
    assert len(srv.requests) == 3 and all("language" not in r.form() for r in srv.requests)
    assert (found.language, found.ambiguous_zh_yue, found.uncertain) == ("zh", False, False)
    assert found.detector == "qwen3-asr"


def test_the_speech_service_down_says_to_start_make_speech_and_a_tunnel_from_phase_2a():
    with pytest.raises(EngineError) as err:
        speech_engine(closed_port_url()).transcribe(chunk(), language="yue", prompt="")
    assert err.value.kind == "connection"
    assert "make speech" in err.value.hint and "phase-2a" in err.value.hint
