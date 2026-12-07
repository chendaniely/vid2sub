"""local-ai's speech service for real (opt-in): VID2SUB_LIVE_SPEECH=1 on the Mac, with `make speech`
running on the Spark (Qwen3.6 unloaded) and local-ai's `make tunnel` started after pulling its
phase-2a. Qwen3-ASR with its forced aligner, through the endpoint engine and local-ai's how-to
config, answers the public-domain clip with timed words carrying the text's punctuation, and
detects its language (spec §22.8, S22). Its own opt-in, apart from VID2SUB_LIVE_SPARK=1, since
the service is up only while Dan runs it (Dan, Q&A item 71)."""

import os

import pytest
from helpers import SPEECH

from vid2sub.config import Config, Endpoint, ModelEntry
from vid2sub.engines import clients
from vid2sub.engines.base import Chunk
from vid2sub.engines.clients import KeyRing, RunPolicy
from vid2sub.engines.endpoint import EndpointEngine
from vid2sub.media.decode import encode_flac, read_wav
from vid2sub.media.tools import Tools

pytestmark = [pytest.mark.live, pytest.mark.skipif(os.environ.get("VID2SUB_LIVE_SPEECH") != "1",
                                                   reason="needs VID2SUB_LIVE_SPEECH=1")]
# local-ai's how-to config (website/how-to/speech-by-hand.md): no key, parser = "openai".
CONFIG = Config(
    endpoints={"spark-speech": Endpoint(base_url="http://127.0.0.1:58991/v1")},
    models={"spark-qwen": ModelEntry(catalog="qwen3-asr-1.7b", endpoint="spark-speech",
                                     model="qwen3-asr-1.7b", parser="openai", local=True)})


@pytest.fixture
def engine():
    e = EndpointEngine("spark-qwen", CONFIG.models["spark-qwen"], CONFIG, RunPolicy(), KeyRing())
    yield e
    e.close()


@pytest.fixture
def clip(tmp_path):
    return Chunk(0, read_wav(SPEECH), lambda s: encode_flac(s, Tools.find(), scratch=tmp_path))


def test_the_speech_service_lists_its_one_model():
    assert clients.list_models("spark-speech", CONFIG.endpoints["spark-speech"],
                               KeyRing()) == ["qwen3-asr-1.7b"]


def test_the_speech_service_returns_timed_words_with_the_texts_punctuation(engine, clip):
    parsed = engine.transcribe(clip, language="en", prompt="").parsed
    words = [w for s in parsed.segments for w in s.words]
    assert engine.name == "qwen3-asr" and parsed.language == "en"
    assert len(words) > 10 and all(w.timed and w.end_ms >= w.start_ms for w in words)
    assert any(w.text.rstrip()[-1] in ",." for w in words)


def test_the_speech_service_detects_the_clips_language(engine, clip):
    assert engine.detect_language(clip) == {"en": 1.0}
