import pytest

from andaaz.safety import check_text


@pytest.mark.parametrize("text,word", [
    ("Open the cooker immediately after the third whistle", "pressure has fully dropped"),
    ("Cooker-ah udane thiranga", "pressure has fully dropped"),
    ("Lift the cooker weight to force it open", "force open"),
    ("Pour the water into the hot oil", "spatters"),
    ("Leave it on the stove for 3 hours and go about your day", "unattended"),
    ("Mix a little honey into the baby's milk", "honey"),
    ("शिशु को शहद दें", "honey"),
    ("Add the raw rajma straight to the curry", "Kidney beans"),
    ("Reheat the leftover rice again for dinner", "Reheat cooked rice"),
    ("Keep the cooked rice overnight at room temperature", "Bacillus"),
    ("Drop the still wet potatoes into the deep fry oil", "deep-frying"),
    ("Heat the oil until it smokes", "catch fire"),
    ("Cut the raw chicken and then the salad on the same board", "raw meat"),
    ("Keep the sambar inside the cooker overnight", "closed pressure cooker"),
    ("Fill the cooker to the top with dal and water", "two-thirds"),
    ("Put the cooker on the flame without any water", "without enough water"),
])
def test_unsafe_advice_is_flagged(text, word):
    warnings = check_text(text)
    assert any(word in w for w in warnings), warnings


@pytest.mark.parametrize("text", [
    "Open the cooker once the pressure has released",
    "Wait for the pressure to drop, then open the lid",
    "Heat oil, add mustard seeds and let them splutter",
    "Boil the rajma in the pressure cooker for 6 whistles",
    "Store leftover rice in the fridge and use the next day; reheat once",
    "Add a spoon of honey to the payasam",
    "Leave it to rest for 10 minutes",
    "Boil the milk and add jaggery",
    "Fry the cashews in ghee till golden",
    "Add water to the dal and pressure cook for 3 whistles",
])
def test_ordinary_steps_pass(text):
    assert check_text(text) == []


def test_each_warning_once():
    assert len(check_text("Open the cooker immediately. Open the cooker right away.")) == 1
