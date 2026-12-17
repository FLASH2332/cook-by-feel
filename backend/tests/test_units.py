from andaaz.units import convert, fmt_metric


def test_liquid_volume_stays_ml():
    assert convert(1, 2, "tbsp", "ghee", "fat") == (15, 30, "ml")


def test_solid_volume_uses_ingredient_density():
    assert convert(1, 1, "cup", "rice", "staple") == (192, 192, "g")


def test_unknown_ingredient_uses_category_density():
    assert convert(1, 1, "tsp", None, "salt") == (6, 6, "g")


def test_mass_of_a_liquid_becomes_ml():
    assert convert(500, 500, "g", "water", "liquid") == (500, 500, "ml")


def test_kg_and_plural_units():
    assert convert(1, 1.5, "kgs", "rice", "staple") == (1000, 1500, "g")
    assert convert(2, 2, "Cups", "milk", "liquid") == (480, 480, "ml")


def test_pinch_of_salt():
    assert convert(1, 1, "pinch", "salt", "salt") == (0.38, 0.38, "g")


def test_count_with_a_piece_weight():
    assert convert(4, 4, "pods", "cardamom", "spice") == (0.8, 0.8, "g")


def test_count_without_a_piece_weight_is_not_converted():
    assert convert(2, 2, "pieces", "jaggery", "sweetener") == (None, None, None)


def test_unknown_unit_or_no_amount():
    assert convert(1, 1, "handful", "rice", "staple") == (None, None, None)
    assert convert(None, None, None, "rice", "staple") == (None, None, None)


def test_fmt_metric():
    assert fmt_metric(250, 250, "g") == "250 g"
    assert fmt_metric(200, 300, "ml") == "200–300 ml"
    assert fmt_metric(800, 1200, "g") == "0.8–1.2 kg"
    assert fmt_metric(1500, 1500, "ml") == "1.5 l"
    assert fmt_metric(None, None, None) == ""
