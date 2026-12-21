from saidit.notes import find_owner, parse

NOTES = """# Weekly launch sync

**Attendees:** Ana Rojas, Ben Cole, Carla Diaz
Date: 2026-03-02

## Summary
The team reviewed the launch plan. Pricing will stay at $49 per month.

## Decisions
- Launch moves to March 12.

## Action items
- [ ] Ben: finish the pricing page by Friday
- Carla to send the press kit to the agency
- Update the FAQ (owner: Ana)
- @dan will check the analytics
"""

PEOPLE = ["Ana Rojas", "Ben Cole", "Carla Diaz", "Dan Park"]


def test_sections_set_the_kind():
    claims = parse(NOTES, PEOPLE)
    kinds = [(c.kind, c.text) for c in claims]
    assert ("statement", "The team reviewed the launch plan.") in kinds
    assert ("decision", "Launch moves to March 12.") in kinds
    assert sum(1 for c in claims if c.kind == "action") == 4


def test_attendees_and_meta_lines_are_skipped():
    texts = " ".join(c.text for c in parse(NOTES, PEOPLE))
    assert "Attendees" not in texts and "2026-03-02" not in texts


def test_owner_due_and_numbers():
    claims = {c.text: c for c in parse(NOTES, PEOPLE)}
    ben = claims["Ben: finish the pricing page by Friday"]
    assert ben.owner == "Ben Cole" and ben.dates == {"fri"}
    assert claims["Carla to send the press kit to the agency"].owner == "Carla Diaz"
    assert claims["Update the FAQ (owner: Ana)"].owner == "Ana"
    assert claims["@dan will check the analytics"].owner in ("dan", "Dan Park")
    assert claims["Pricing will stay at $49 per month."].numbers == {49.0}


def test_paragraph_split_into_sentences():
    claims = parse("We agreed to drop the beta. Marta will draft the email next week.", [])
    assert [c.kind for c in claims] == ["decision", "action"]
    assert claims[1].owner == "Marta" and claims[1].dates == {"next-week"}


def test_spanish_notes():
    notes = "## Acuerdos\n- Se aprueba el presupuesto de 3 millones\n## Tareas\n- Pedro enviará la minuta el viernes\n"
    claims = parse(notes, ["Pedro Soto"])
    assert claims[0].kind == "decision"
    assert claims[1].kind == "action" and claims[1].owner == "Pedro Soto" and claims[1].dates == {"fri"}


def test_owner_without_known_people():
    assert find_owner("Lucia will call the client", []) == "Lucia"
    assert find_owner("We will call the client", []) is None
    assert find_owner("Call the client", []) is None
