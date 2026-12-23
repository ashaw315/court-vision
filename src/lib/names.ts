/**
 * On-screen labels for players, unique within one team-season where the data allows.
 *
 * Labels are surnames, the form play-by-play uses. When two teammates share a surname —
 * OKC's three Williamses, the Lakers' two Jameses — a bare surname tells the reader
 * nothing, so each of them gets the shortest first-name prefix that sets them apart,
 * in the same style the NBA feed itself uses: "L. James" / "B. James",
 * "Jal. Williams" / "Jay. Williams" / "K. Williams".
 *
 * Rendering only. Identity is always `personId`; a label is never joined or grouped on.
 */

export interface NamedPlayer {
  personId: number;
  displayName: string;
  firstName?: string | null;
}

function fold(name: string): string {
  return name
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .trim();
}

/** The shortest prefix of `first` that no other first name in `others` shares. */
function distinctPrefix(first: string, others: string[]): string | null {
  const folded = fold(first);
  const foldedOthers = others.map(fold);
  for (let length = 1; length <= folded.length; length += 1) {
    const mine = folded.slice(0, length);
    if (foldedOthers.every((other) => other.slice(0, length) !== mine)) {
      return first.trim().slice(0, length);
    }
  }
  return null;
}

/**
 * personId -> label for one roster.
 *
 * A surname carried by one player stays as it is. Within a shared surname, each player
 * gets a first-name prefix; a player whose first name is unknown, or identical to a
 * teammate's, falls back to the surname plus their id, which is ugly but never ambiguous.
 */
export function rosterLabels(roster: NamedPlayer[]): Map<number, string> {
  const bySurname = new Map<string, NamedPlayer[]>();
  for (const player of roster) {
    const key = fold(player.displayName);
    bySurname.set(key, [...(bySurname.get(key) ?? []), player]);
  }

  const labels = new Map<number, string>();
  for (const group of bySurname.values()) {
    if (group.length === 1) {
      labels.set(group[0].personId, group[0].displayName);
      continue;
    }
    for (const player of group) {
      const first = player.firstName?.trim() ?? '';
      const others = group
        .filter((other) => other.personId !== player.personId)
        .map((other) => other.firstName?.trim() ?? '');
      const prefix = first ? distinctPrefix(first, others) : null;
      labels.set(
        player.personId,
        prefix
          ? `${prefix}. ${player.displayName}`
          : `${player.displayName} (${player.personId})`,
      );
    }
  }
  return labels;
}

/** A label from the map, or the stored name for a player outside the roster. */
export function labelOf(labels: Map<number, string>, personId: number, fallback: string): string {
  return labels.get(personId) ?? fallback;
}
