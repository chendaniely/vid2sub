import numpy as np
from fakes import FakeEngine, FakeServer, closed_port_url

from vid2sub import detect as d
from vid2sub.catalog import Candidate, suggest
from vid2sub.config import Config, Endpoint, ModelEntry, load_config
from vid2sub.engines.clients import KeyRing

SAMPLES = np.zeros(16 * 200_000, dtype=np.int16)
SPEECH = [(0, 60_000), (120_000, 180_000)]


def run(engine):
    return d.detect(engine, SAMPLES, SPEECH, 200_000, encode=lambda s: b"")


def test_windows_are_taken_from_speech_at_three_points():
    assert d.sample_windows(SPEECH, 200_000) == [(12_000, 32_000), (60_000, 80_000),
                                                 (156_000, 176_000)]
    assert d.sample_windows([], 200_000) == []


def test_three_agreeing_samples_give_a_confident_language():
    result = run(FakeEngine(detect={"ja": 0.9, "zh": 0.05}))
    assert (result.language, result.confidence, result.uncertain) == ("ja", 0.9, False)


def test_whisper_hearing_chinese_asks_mandarin_or_cantonese():
    result = run(FakeEngine(detect={"zh": 0.9}))
    assert result.ambiguous_zh_yue and result.uncertain
    assert "Mandarin or Cantonese" in result.reason()
    assert not run(FakeEngine(name="qwen3-asr", detect={"zh": 0.9})).ambiguous_zh_yue


def test_disagreeing_samples_are_flagged_as_mixed():
    result = run(FakeEngine(detect=[{"ja": 0.9}, {"en": 0.9}, {"ja": 0.9}]))
    assert result.language == "ja" and result.mixed and result.uncertain


def config(url):
    return Config(
        endpoints={"spark": Endpoint(base_url=url, key_env="SPARK_API_KEY"),
                   "openai": Endpoint(base_url="https://api.openai.com/v1",
                                      key_env="OPENAI_API_KEY")},
        models={"turbo": ModelEntry(catalog="whisper-large-v3-turbo", endpoint="spark",
                                    model="whisper-large-v3-turbo", parser="whisper.cpp",
                                    local=True),
                "missing": ModelEntry(catalog="whisper-large-v3", endpoint="spark",
                                      model="whisper-large-v3", parser="whisper.cpp",
                                      local=True),
                "w1": ModelEntry(catalog="openai-whisper-1", endpoint="openai",
                                 model="whisper-1", parser="openai"),
                "mac": ModelEntry(catalog="qwen3-asr-1.7b", engine="mlx-qwen3-asr")})


def test_candidates_know_what_the_spark_serves_and_what_is_missing(monkeypatch):
    monkeypatch.setattr(d, "mlx_available", lambda: False)
    models = {"object": "list", "data": [{"id": "whisper-large-v3-turbo", "object": "model",
                                          "created": 0, "owned_by": "spark"}]}
    with FakeServer([(200, models, {})]) as srv:
        cands = {c.name: c for c in d.candidates(config(srv.url),
                                                 KeyRing(environ={"SPARK_API_KEY": "k"}))}
    assert cands["turbo"].available
    assert not cands["missing"].available and "doesn't list" in cands["missing"].reason
    assert not cands["w1"].available and "OPENAI_API_KEY" in cands["w1"].reason
    assert cands["w1"].cloud
    assert not cands["mac"].available and "vid2sub[mac]" in cands["mac"].reason


def test_an_unreachable_spark_marks_its_models_unavailable_with_the_tunnel_hint(monkeypatch):
    monkeypatch.setattr(d, "mlx_available", lambda: True)
    cands = {c.name: c for c in d.candidates(config(closed_port_url()),
                                             KeyRing(environ={"SPARK_API_KEY": "k"}))}
    assert not cands["turbo"].available and "make tunnel" in cands["turbo"].reason
    assert cands["mac"].available


def test_detection_takes_the_sparks_whisper_before_the_macs_qwen3_asr():
    qwen = Candidate("mac", "qwen3-asr-1.7b", "in-process", True)
    turbo = Candidate("turbo", "whisper-large-v3-turbo", "endpoint", True)
    assert d.choose_detector([turbo, qwen], allow_cloud=False) == "turbo"


def test_detection_takes_the_macs_qwen3_asr_when_the_sparks_models_are_unusable():
    qwen = Candidate("mac", "qwen3-asr-1.7b", "in-process", True)
    turbo = Candidate("turbo", "whisper-large-v3-turbo", "endpoint", False, "not listed")
    assert d.choose_detector([turbo, qwen], allow_cloud=False) == "mac"


def test_detection_prefers_qwen3_asr_to_whisper_within_a_group():
    qwen = Candidate("spark-qwen", "qwen3-asr-1.7b", "endpoint", True)
    turbo = Candidate("turbo", "whisper-large-v3-turbo", "endpoint", True)
    assert d.choose_detector([turbo, qwen], allow_cloud=False) == "spark-qwen"


def test_detection_uses_the_cloud_only_with_allow_cloud_and_after_both_local_groups():
    qwen = Candidate("mac", "qwen3-asr-1.7b", "in-process", True)
    turbo = Candidate("turbo", "whisper-large-v3-turbo", "endpoint", True)
    cloud = Candidate("w1", "openai-whisper-1", "endpoint", True, cloud=True)
    assert d.choose_detector([cloud, turbo], allow_cloud=False) == "turbo"
    assert d.choose_detector([cloud, turbo, qwen], allow_cloud=True) == "turbo"
    assert d.choose_detector([cloud, qwen], allow_cloud=True) == "mac"
    assert d.choose_detector([cloud], allow_cloud=False) is None
    assert d.choose_detector([cloud], allow_cloud=True) == "w1"


def test_a_cloud_catalog_entry_is_treated_as_cloud_even_when_the_candidate_says_otherwise():
    cand = Candidate("w1", "openai-whisper-1", "endpoint", True, cloud=False)
    assert d.choose_detector([cand], allow_cloud=False) is None
    assert d.choose_detector([cand], allow_cloud=True) == "w1"


def test_unsorted_speech_gives_the_same_windows_as_sorted_speech():
    assert d.sample_windows(list(reversed(SPEECH)), 200_000) == d.sample_windows(SPEECH, 200_000)


def test_an_empty_detection_is_a_none_vote_and_the_rest_still_decide():
    result = run(FakeEngine(detect=[{}, {"ja": 0.9}, {"ja": 0.9}]))
    assert result.language == "ja" and result.votes == (None, "ja", "ja")
    assert result.confidence == 0.6


def test_a_cloud_endpoint_is_never_contacted_while_listing_models(monkeypatch):
    monkeypatch.setattr(d, "mlx_available", lambda: False)
    contacted = []
    real = d.clients.list_models

    def recording(name, endpoint, keys, **kwargs):
        contacted.append(name)
        return real(name, endpoint, keys, **kwargs)

    monkeypatch.setattr(d.clients, "list_models", recording)
    models = {"object": "list", "data": [{"id": "whisper-large-v3-turbo", "object": "model",
                                          "created": 0, "owned_by": "spark"}]}
    with FakeServer([(200, models, {})]) as srv:
        cands = {c.name: c for c in d.candidates(
            config(srv.url), KeyRing(environ={"OPENAI_API_KEY": "k", "SPARK_API_KEY": "k"}))}
    assert contacted == ["spark"]
    assert cands["w1"].available and cands["w1"].cloud


# Phase 2, Task 20: a model routing and detection choose only for a run that names it (Q&A 68)


def test_detection_passes_over_a_model_used_only_when_named_unless_the_run_names_it():
    qwen = Candidate("spark-qwen", "qwen3-asr-1.7b", "endpoint", True, auto=False)
    turbo = Candidate("turbo", "whisper-large-v3-turbo", "endpoint", True)
    assert d.choose_detector([turbo, qwen], allow_cloud=False) == "turbo"
    assert d.choose_detector([turbo, qwen], allow_cloud=False, named="spark-qwen") == "spark-qwen"
    assert d.choose_detector([qwen], allow_cloud=False) is None


def test_vid2sub_tomls_auto_reaches_routing_and_detection_through_the_candidates(tmp_path,
                                                                                 monkeypatch):
    monkeypatch.setattr(d, "mlx_available", lambda: True)
    served = {"object": "list", "data": [{"id": i, "object": "model", "created": 0,
                                          "owned_by": "spark"}
                                         for i in ("whisper-large-v3-turbo", "qwen3-asr-1.7b")]}
    path = tmp_path / "vid2sub.toml"
    with FakeServer(responder=lambda req: (200, served, {})) as srv:
        text = (f'[endpoints.spark]\nbase_url = "{srv.url}"\n'
                f'[endpoints.spark-speech]\nbase_url = "{srv.url}"\n'
                '[models.turbo]\ncatalog = "whisper-large-v3-turbo"\nendpoint = "spark"\n'
                'model = "whisper-large-v3-turbo"\nparser = "whisper.cpp"\nlocal = true\n'
                '[models.mac]\ncatalog = "qwen3-asr-1.7b"\nengine = "mlx-qwen3-asr"\n'
                '[models.spark-qwen]\ncatalog = "qwen3-asr-1.7b"\nendpoint = "spark-speech"\n'
                'model = "qwen3-asr-1.7b"\nparser = "openai"\nlocal = true\n')
        path.write_text(text, encoding="utf-8")
        named_only = d.candidates(load_config(path), KeyRing(environ={}))
        path.write_text(text + "auto = true\n", encoding="utf-8")
        chosen = d.candidates(load_config(path), KeyRing(environ={}))
    assert [(x.name, x.available, x.auto) for x in named_only] == [
        ("turbo", True, True), ("mac", True, True), ("spark-qwen", True, False)]
    assert d.choose_detector(named_only, allow_cloud=False) == "turbo"
    assert suggest("yue", named_only, "transcribe", allow_cloud=False).model == "turbo"
    assert [x.auto for x in chosen] == [True, True, True]
    assert d.choose_detector(chosen, allow_cloud=False) == "spark-qwen"
    assert suggest("yue", chosen, "transcribe", allow_cloud=False).model == "spark-qwen"


def test_an_unreachable_speech_service_says_to_start_make_speech_and_the_front_the_tunnel(
        monkeypatch):
    monkeypatch.setattr(d, "mlx_available", lambda: False)
    url = closed_port_url()
    cfg = Config(endpoints={"spark": Endpoint(base_url=url),
                            "spark-speech": Endpoint(base_url=url)},
                 models={"turbo": ModelEntry(catalog="whisper-large-v3-turbo", endpoint="spark",
                                             model="whisper-large-v3-turbo", parser="whisper.cpp",
                                             local=True),
                         "spark-qwen": ModelEntry(catalog="qwen3-asr-1.7b",
                                                  endpoint="spark-speech", model="qwen3-asr-1.7b",
                                                  parser="openai", local=True)})
    cands = {c.name: c for c in d.candidates(cfg, KeyRing(environ={}))}
    assert cands["spark-qwen"].unreachable and "make speech" in cands["spark-qwen"].reason
    assert cands["turbo"].unreachable and "make tunnel" in cands["turbo"].reason
    assert "make speech" not in cands["turbo"].reason
