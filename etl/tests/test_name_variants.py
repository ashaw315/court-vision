"""Finding #14: same-surname teammates are written with a first-name prefix.

The 2025-26 league run (Dec 2026) excluded half or more of the games for OKC, LAL, MIL,
DEN, WAS and POR. Every exclusion traced to substitutions the pipeline could not place,
all reported as "unknown" (never "ambiguous"). The play-by-play does not write those
players as a bare surname. When two teammates share a surname it prefixes the first
name, sometimes with more than one letter:

    L. James / B. James                       (LAL)
    G. / T. / A. Antetokounmpo                (MIL)
    Jal. Williams / Jay. Williams / K. Williams / J. Williams   (OKC)
    S. / T. / C. Jones                        (DEN)
    T. Johnson / A. Johnson                   (WAS)

and POR's "Hansen" is a player whose given and family names the boxscore stores in the
other order.

The resolution stays deterministic. A prefix is matched against the boxscore first
name; a prefix that still fits two players (OKC's "J. Williams") is settled only by
facts, never by preference: the incoming substitute must have played in the period and
must be off the floor, and an assister must be on the floor and is not the shooter.
Anything still ambiguous is refused as before.
"""

from transforms.assister import Roster, resolve_assister
from transforms.lineup_intervals import _apply_sub, _seed_opening_five
from transforms.shot_events import build_shot_events

LEBRON, BRONNY = 2544, 1642355
JALEN, JAYLIN, KENRICH = 1631114, 1631116, 1628379
GIANNIS, THANASIS, ALEX = 203507, 1628961, 1630688
HANSEN = 1642905

LAL = Roster(
    {LEBRON: "James", BRONNY: "James", 1: "Reaves", 2: "Hachimura", 3: "Ayton"},
    first_names={LEBRON: "LeBron", BRONNY: "Bronny", 1: "Austin", 2: "Rui", 3: "Deandre"},
)

OKC = Roster(
    {
        JALEN: "Williams",
        JAYLIN: "Williams",
        KENRICH: "Williams",
        1: "Gilgeous-Alexander",
        2: "Holmgren",
        3: "Dort",
        4: "Hartenstein",
    },
    first_names={
        JALEN: "Jalen",
        JAYLIN: "Jaylin",
        KENRICH: "Kenrich",
        1: "Shai",
        2: "Chet",
        3: "Luguentz",
        4: "Isaiah",
    },
)


class TestPrefixedNames:
    def test_single_letter_prefix_picks_the_matching_first_name(self):
        assert LAL.candidates("L. James") == [LEBRON]
        assert LAL.candidates("B. James") == [BRONNY]

    def test_multi_letter_prefix_separates_jalen_and_jaylin(self):
        assert OKC.candidates("Jal. Williams") == [JALEN]
        assert OKC.candidates("Jay. Williams") == [JAYLIN]
        assert OKC.candidates("K. Williams") == [KENRICH]

    def test_a_prefix_that_fits_two_players_stays_ambiguous(self):
        assert sorted(OKC.candidates("J. Williams")) == sorted([JALEN, JAYLIN])

    def test_three_brothers(self):
        mil = Roster(
            {GIANNIS: "Antetokounmpo", THANASIS: "Antetokounmpo", ALEX: "Antetokounmpo"},
            first_names={GIANNIS: "Giannis", THANASIS: "Thanasis", ALEX: "Alex"},
        )
        assert mil.candidates("G. Antetokounmpo") == [GIANNIS]
        assert mil.candidates("T. Antetokounmpo") == [THANASIS]
        assert mil.candidates("A. Antetokounmpo") == [ALEX]

    def test_bare_surname_still_reports_every_match(self):
        assert sorted(LAL.candidates("James")) == sorted([LEBRON, BRONNY])

    def test_prefix_with_no_first_name_on_record_does_not_match(self):
        # Without a first name the prefix cannot be checked, so it is not assumed.
        roster = Roster({LEBRON: "James", 1: "Reaves"})
        assert roster.candidates("L. James") == []

    def test_prefix_that_fits_nobody_matches_nobody(self):
        assert LAL.candidates("D. James") == []

    def test_prefix_with_accented_first_name(self):
        roster = Roster({1: "Jones", 2: "Jones"}, first_names={1: "Spencer", 2: "Çurtis"})
        assert roster.candidates("C. Jones") == [2]

    def test_exact_surname_still_wins(self):
        # Existing forms are untouched: "Porter Jr." and "J.J. Barea" are not prefixes.
        roster = Roster({1: "Porter Jr.", 2: "Barea"}, first_names={1: "Michael", 2: "J.J."})
        assert roster.candidates("Porter Jr.") == [1]
        assert roster.candidates("Barea") == [2]


class TestNameOrder:
    def test_given_name_written_where_the_surname_would_be(self):
        roster = Roster({HANSEN: "Yang", 1: "Avdija"}, first_names={HANSEN: "Hansen", 1: "Deni"})
        assert roster.candidates("Hansen") == [HANSEN]

    def test_two_token_family_name(self):
        roster = Roster({HANSEN: "Yang Hansen", 1: "Avdija"}, first_names={HANSEN: "", 1: "Deni"})
        assert roster.candidates("Hansen") == [HANSEN]

    def test_a_real_surname_match_takes_precedence(self):
        roster = Roster(
            {1: "Jordan", 2: "Clarkson"}, first_names={1: "DeAndre", 2: "Jordan"}
        )
        assert roster.candidates("Jordan") == [1]

    def test_suffix_is_not_a_name_token(self):
        # "Porter Jr." must not let a bare "Porter" through — that would fuse players.
        roster = Roster({1: "Porter Jr."}, first_names={1: "Michael"})
        assert roster.candidates("Porter") == []


def _sub(description, outgoing, number=100):
    return {"description": description, "personId": outgoing, "actionNumber": number}


class TestSubstitutionElimination:
    def test_off_court_candidate_is_the_one_coming_in(self):
        on_court = {JALEN, 1, 2, 3, 4}
        participation = {JALEN: 600, JAYLIN: 300, 1: 600, 2: 600, 3: 600, 4: 400}
        warnings: list[str] = []
        result = _apply_sub(
            on_court, _sub("SUB: J. Williams FOR Hartenstein", 4), OKC, "g", 2,
            warnings, participation,
        )
        assert result == {JALEN, JAYLIN, 1, 2, 3}
        assert any("by elimination" in w for w in warnings)

    def test_candidate_who_did_not_play_the_period_is_ruled_out(self):
        on_court = {1, 2, 3, 4, KENRICH}
        participation = {JAYLIN: 300, 1: 600, 2: 600, 3: 600, 4: 400, KENRICH: 200}
        result = _apply_sub(
            on_court, _sub("SUB: J. Williams FOR Hartenstein", 4), OKC, "g", 2, [],
            participation,
        )
        assert result == {JAYLIN, 1, 2, 3, KENRICH}

    def test_still_two_candidates_is_refused(self):
        on_court = {1, 2, 3, 4, KENRICH}
        participation = {JALEN: 300, JAYLIN: 300, 1: 600, 2: 600, 3: 600, 4: 400}
        warnings: list[str] = []
        result = _apply_sub(
            on_court, _sub("SUB: J. Williams FOR Hartenstein", 4), OKC, "g", 2,
            warnings, participation,
        )
        assert result is None
        assert any("ambiguous incoming substitute" in w for w in warnings)

    def test_prefixed_name_resolves_without_elimination(self):
        on_court = {1, 2, 3, 4, KENRICH}
        result = _apply_sub(
            on_court, _sub("SUB: Jal. Williams FOR Kenrich", KENRICH), OKC, "g", 2, []
        )
        assert result == {1, 2, 3, 4, JALEN}

    def test_opener_seed_rules_out_candidates_who_did_not_play(self):
        # JAYLIN entered mid-period; JALEN did not play this period at all, so the
        # bare-initial sub can only be JAYLIN, and the openers are the other five.
        participation = {1: 720, 2: 700, 3: 650, 4: 500, KENRICH: 400, JAYLIN: 220}
        subs = [_sub("SUB: J. Williams FOR Hartenstein", 4)]
        assert _seed_opening_five(participation, OKC, subs) == tuple(
            sorted([1, 2, 3, 4, KENRICH])
        )


def _make(number, shooter, description, clock="PT05M00.00S", period=2):
    return {
        "isFieldGoal": 1,
        "teamId": 1610612760,
        "personId": shooter,
        "shotResult": "Made",
        "description": description,
        "actionNumber": number,
        "period": period,
        "clock": clock,
        "xLegacy": 0,
        "yLegacy": 0,
        "shotValue": 2,
        "shotDistance": 1,
        "actionType": "Made Shot",
        "subType": "Layup",
    }


INTERVAL = {
    "gameId": "g",
    "intervalId": "g:1610612760:2:PT12M00.00S",
    "period": 2,
    "startClock": "PT12M00.00S",
    "endClock": "PT00M00.00S",
    "onCourt": tuple(sorted([JALEN, 1, 2, 3, 4])),
}


class TestAssisterNames:
    def test_prefixed_assister_resolves(self):
        assert resolve_assister("L. James", LAL) == (LEBRON, None)

    def test_ambiguous_assister_settled_by_who_is_on_the_floor(self):
        assister, warning = resolve_assister(
            "J. Williams", OKC, on_court={JALEN, 1, 2, 3, 4}, shooter_id=1
        )
        assert (assister, warning) == (JALEN, None)

    def test_ambiguous_assister_without_lineup_stays_unnamed(self):
        assister, warning = resolve_assister("J. Williams", OKC)
        assert assister is None and "ambiguous assister" in warning

    def test_shot_events_use_the_containing_lineup(self):
        events = build_shot_events(
            [_make(10, 1, "Gilgeous-Alexander 2' Layup (2 PTS) (J. Williams 1 AST)")],
            "g", 1610612760, OKC, intervals=[INTERVAL],
        )
        assert events[0]["assisterId"] == JALEN
        assert events[0]["intervalId"] == INTERVAL["intervalId"]
