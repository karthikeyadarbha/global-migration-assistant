"""Identical calls are answered from memory."""

import pytest

from app.gateway.cache import CachingModel
from app.gateway.client import ModelUnavailable
from app.gateway.standin import StandInModel


def test_an_identical_call_does_not_reach_the_model_again():
    model = CachingModel(StandInModel("one", "two"))
    assert [model.chat("s", "u"), model.chat("s", "u")] == ["one", "one"]
    assert len(model.model.asked) == 1


def test_different_facts_or_questions_are_asked_again():
    model = CachingModel(StandInModel("one", "two", "three"))
    assert model.chat("facts A", "u") == "one"
    assert model.chat("facts B", "u") == "two"
    assert model.chat("facts B", "other") == "three"


def test_a_failure_is_not_remembered():
    stand_in = StandInModel()
    model = CachingModel(stand_in)
    with pytest.raises(ModelUnavailable):
        model.chat("s", "u")
    stand_in.replies.append("now")
    assert model.chat("s", "u") == "now"


def test_the_oldest_reply_is_forgotten():
    model = CachingModel(StandInModel("a", "b", "a again"), size=1)
    model.chat("s", "1")
    model.chat("s", "2")
    assert model.chat("s", "1") == "a again"
