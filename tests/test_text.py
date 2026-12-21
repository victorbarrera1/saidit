from saidit.text import dates, fold, numbers, stem, tokens


def test_fold_strips_accents():
    assert fold("Miércoles ÑANDÚ") == "miercoles nandu"


def test_stem_matches_word_forms():
    assert stem("shipping") == stem("ships") == stem("shipped")
    assert stem("enviando") == "envi"


def test_tokens_drop_stopwords_and_filler():
    assert tokens("Um, so we will ship the pricing page") == ["ship", "pric", "pag"]


def test_numbers_written_and_spoken():
    assert numbers("Budget is $5,000 and 20% more") == {5000.0, 20.0}
    assert numbers("about 5k users") == {5000.0}
    assert numbers("twenty five people") == {25.0}
    assert numbers("tres mil pesos") == {3000.0}
    assert numbers("1.500,50 CLP") == {1500.5}


def test_numbers_ignore_times_and_dates():
    assert numbers("meet at 10:30 on 12/03") == set()


def test_one_is_not_a_quantity():
    assert numbers("one of us should do it") == set()


def test_dates_weekdays_months_relative():
    assert dates("Ben will send it by Friday") == {"fri"}
    assert dates("para el viernes o la próxima semana") == {"fri", "next-week"}
    assert dates("launch on March 3") == {"month-3"}
    assert dates("we may ship") == set()
    assert dates("due 12/03") == {"date-12-3"}
    assert dates("send it tomorrow") == {"tomorrow"}
