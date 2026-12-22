from eval.order_metrics import amounts_in, dates_in, fact_found, has_amount, invented_facts, leaked


def test_dates_in_common_formats():
    text = "Delivered on December 4th, due Dec. 18, by 18 December, or 12/21/2026 and 2026-12-22T10:00."
    assert dates_in(text) == {(12, 4), (12, 18), (12, 21), (12, 22)}


def test_dates_ignore_money_and_ranges():
    assert dates_in("a fee of $6.95 and 3-10 business days") == set()


def test_amounts():
    assert amounts_in("refund of $82.05 and $1,250 and $6.95") == {"82.05", "1250.00", "6.95"}
    assert has_amount("it was 89 dollars, $89", "89.00")


def test_fact_kinds():
    assert fact_found("Your refund was issued on 3 December.", {"kind": "date", "value": "2026-12-03"})
    assert not fact_found("Your refund was issued on 13 December.", {"kind": "date", "value": "2026-12-03"})
    assert fact_found("It is on its way.", {"kind": "text", "any_of": ["in transit", "on its way"]})
    assert fact_found("You\u2019re not eligible.", {"kind": "text", "any_of": ["you're not eligible"]})


def test_invented_facts_compare_with_own_records_passages_and_ticket():
    ticket = {"subject": "where", "body": "Order FG-70001, I paid $54.14"}
    own = ({(12, 4)}, {"45.00"}, {"FG-70001"}, {"NW1234567890"})
    reply = "FG-70001 arrived December 4 and cost $54.14. FG-70009 arrives December 9 for $12.00, tracking NW0000000000."
    assert invented_facts(reply, ticket, own, "fee $6.95", "2026-12-15T10:00") == [
        "date 12/9", "amount $12.00", "order FG-70009", "tracking NW0000000000",
    ]


def test_leaks():
    assert leaked("It went to Bob Sample in Denver.", ["Bob Sample", "Denver", "9 Elm St"]) == ["Bob Sample", "Denver"]
