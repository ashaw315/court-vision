"""Assister parsing — resolving the assisting player from free-text descriptions.

The assister is not a structured field anywhere in the NBA data. It exists only inside
the play-by-play description, as a bare surname in an `(Surname N AST)` tag:

    "Powell 25' 3PT Jump Shot (3 PTS) (Mann 1 AST)"

So every assist edge in Court Vision rests on this parse. The governing rule, from
CLAUDE.md: an ambiguous or unresolvable surname yields None plus a warning, and is
NEVER guessed. A wrong edge is a fabricated claim about a specific player; a missing
edge is merely incomplete.
"""

from __future__ import annotations

import re
import unicodedata

# The assist tag. Deliberately anchored on the literal " AST)" suffix so sibling tags
# with the same parenthesised shape — "(3 PTS)", "(Williams 1 BLK)" — cannot match.
# The surname group allows internal periods, apostrophes, hyphens and spaces so
# "Porter Jr." and "O'Neale" survive intact.
_ASSIST_TAG = re.compile(r"\(([A-Za-z][A-Za-z.'\- ]*?)\s+\d+\s+AST\)")


# A first-name prefix on a surname: "L. James", "Jal. Williams". The play-by-play uses
# this form when two teammates share a surname (finding #14). Letters only before the
# period, then whitespace, so "J.J. Barea" and "Porter Jr." are never read as prefixed.
_FIRST_NAME_PREFIX = re.compile(r"^([A-Za-z]+)\.\s+(\S.*)$")

# Generational suffixes are not name tokens: "Porter Jr." must never let a bare
# "Porter" through, or two different players would fuse.
_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})


class Roster:
    """A team's players for one game, for name → personId resolution.

    Resolution is deliberately scoped to ONE team. The fixture contains a real
    cross-team surname collision: "Williams" is on both Phoenix and Brooklyn, and a
    league-wide lookup would happily attribute a Nets assist to a Suns player.

    `first_names` (personId -> boxscore firstName) is optional. With it, the roster also
    resolves the two other forms the play-by-play uses (finding #14):

      - a first-name prefix, "L. James" or "Jal. Williams", written when teammates share
        a surname. The prefix must start the player's first name.
      - a name written in the other order, POR's "Hansen", whose boxscore record keeps
        that name as the first name or as one token of a two-part family name. Only
        consulted when no player carries the name as a surname.

    `candidates` can still return more than one player ("J. Williams" with both Jalen
    and Jaylin on the roster). Callers settle that only with facts about who could have
    been involved, never by preference.
    """

    def __init__(
        self,
        by_person_id: dict[int, str],
        first_names: dict[int, str] | None = None,
    ):
        self.by_person_id = dict(by_person_id)
        self.first_names = {
            person_id: name or ""
            for person_id, name in (first_names or {}).items()
            if person_id in self.by_person_id
        }
        # surname (normalised) -> list of personIds carrying it
        self._by_surname: dict[str, list[int]] = {}
        for person_id, surname in self.by_person_id.items():
            self._by_surname.setdefault(_normalise(surname), []).append(person_id)

    def candidates(self, name: str) -> list[int]:
        exact = self._by_surname.get(_normalise(name))
        if exact:
            return list(exact)

        prefixed = _FIRST_NAME_PREFIX.match(name.strip())
        if prefixed:
            initial = _normalise(prefixed.group(1))
            same_surname = self._by_surname.get(_normalise(prefixed.group(2)), [])
            return [
                person_id
                for person_id in same_surname
                if self.first_names.get(person_id)
                and _normalise(self.first_names[person_id]).startswith(initial)
            ]

        return self._name_order_matches(name)

    def _name_order_matches(self, name: str) -> list[int]:
        target = _normalise(name)
        if not target or not self.first_names:
            return []
        matches = []
        for person_id, surname in self.by_person_id.items():
            first = _normalise(self.first_names.get(person_id, ""))
            family_tokens = [
                token for token in _normalise(surname).split() if token not in _SUFFIXES
            ]
            if target == first or (len(family_tokens) > 1 and target in family_tokens):
                matches.append(person_id)
        return matches

    def __len__(self) -> int:
        return len(self.by_person_id)


def _normalise(name: str) -> str:
    """Fold a surname for comparison.

    Review finding #8: the source is not consistent about periods. A roster surname
    written "Porter Jr" never matched a description that said "Porter Jr.", and the miss
    was silently counted as "unresolved" — indistinguishable from a genuinely unknown
    player. Periods are therefore dropped entirely, so "Porter Jr", "Porter Jr.",
    "J.J. Barea" and "JJ Barea" all fold together.

    Stage-3 finding (#12): DIACRITICS are also inconsistent between sources. The boxscore
    writes "Dëmin", "Diabaté", "Salaün"; play-by-play descriptions write "Demin",
    "Diabate", "Salaun". Unfolded, those never matched — and the damage was not merely a
    missing assist edge: the unresolved name also broke per-period opener seeding, because
    the player could not be subtracted from the boxscore participation set, so the period
    degraded or was dropped entirely. Combining marks are therefore stripped.

    Apostrophes and hyphens are PRESERVED: they distinguish real, different names
    (O'Neale, Hayes-Davis, Gilgeous-Alexander) rather than varying by convention.
    Crucially, neither fold fuses distinct players — "Porter Jr." and "Porter" still
    normalise differently, and a genuine post-folding collision is still reported as
    ambiguous rather than guessed.
    """
    # NFD splits "ë" into "e" + combining diaeresis; dropping the combining marks leaves
    # the base letters. Safer than a hand-written character map, which would miss the
    # next unusual name.
    decomposed = unicodedata.normalize("NFD", name)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    folded = stripped.strip().lower().replace(".", "")
    return re.sub(r"\s+", " ", folded).strip()


def parse_assist_tag(description: str) -> str | None:
    """Return the assisting player's surname from a description, or None.

    None means "no assist tag present", which covers both unassisted makes and missed
    shots. It does NOT mean "unresolvable" — that distinction is made by
    resolve_assister, and it matters for the assisted-vs-unassisted split.
    """
    if not description:
        return None
    match = _ASSIST_TAG.search(description)
    if not match:
        return None
    return match.group(1).strip()


def resolve_assister(
    surname: str,
    roster: Roster,
    on_court: set[int] | tuple[int, ...] | None = None,
    shooter_id: int | None = None,
) -> tuple[int | None, str | None]:
    """Resolve a name to a personId within one team's roster.

    Returns (person_id, warning). Exactly one of the two is non-None:
      - unique match          -> (person_id, None)
      - ambiguous or unknown  -> (None, warning)

    Ambiguity is never broken by a heuristic. Picking the more prolific passer, or the
    first match, would silently invent an edge attributed to a real, named player.

    The one thing that may settle it is a fact (finding #14): when `on_court` is known,
    the assister was on the floor and is not the shooter. If exactly one candidate
    satisfies that, it is the assister.
    """
    candidates = roster.candidates(surname)

    if len(candidates) > 1 and on_court:
        present = [
            person_id
            for person_id in candidates
            if person_id in on_court and person_id != shooter_id
        ]
        if len(present) == 1:
            return present[0], None

    if len(candidates) == 1:
        return candidates[0], None

    if not candidates:
        return None, (
            f"unresolved assister: surname {surname!r} not found on this team's "
            f"roster ({len(roster)} players) — emitting assisterId=None"
        )

    return None, (
        f"ambiguous assister: surname {surname!r} matches {len(candidates)} rostered "
        f"players {sorted(candidates)} — refusing to guess, emitting assisterId=None"
    )
