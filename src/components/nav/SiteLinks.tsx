'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { createContext, useContext, type ReactNode } from 'react';

import { color, font, type } from '@/lib/design/tokens';
import { AUDIT_ANCHOR } from '@/lib/nav/routes';
import { TEAMS } from '@/lib/teams';

/**
 * Links between the views of one team-season.
 *
 * The creation network was the only page with no way out: no route back to the team list,
 * to the analysis page, or to another team. These pieces add that without changing the
 * plates — the network page's nav row gets the links and a team switcher, and the
 * footnotes and reading guide that point at "the analysis page" now link to it.
 */

/** Where the current team-season's analysis page lives, for anything that refers to it. */
const AnalysisHref = createContext<string | null>(null);

export function AnalysisLinkProvider({ href, children }: { href: string; children: ReactNode }) {
  return <AnalysisHref.Provider value={href}>{children}</AnalysisHref.Provider>;
}

export function useAnalysisHref(): string | null {
  return useContext(AnalysisHref);
}

const linkStyle = {
  color: color.rustDeep,
  textDecoration: 'underline',
  textUnderlineOffset: 3,
} as const;

/**
 * A methodology footnote with its "see methodology" pointer made a real link to the data
 * audit. The wording is unchanged; only the pointer becomes followable.
 */
export function MethodologyNote({ text }: { text: string }) {
  const href = useAnalysisHref();
  const marker = 'see methodology';
  const at = text.indexOf(marker);
  if (!href || at === -1) return <>{text}</>;
  return (
    <>
      {text.slice(0, at)}
      <Link href={`${href}#${AUDIT_ANCHOR}`} style={linkStyle}>
        {marker}
      </Link>
      {text.slice(at + marker.length)}
    </>
  );
}

/** "the analysis page", as a link when the page knows where that is. */
export function AnalysisPageLink({ children = 'the analysis page' }: { children?: ReactNode }) {
  const href = useAnalysisHref();
  if (!href) return <>{children}</>;
  return (
    <Link href={`${href}#${AUDIT_ANCHOR}`} style={linkStyle}>
      {children}
    </Link>
  );
}

const navLabel = {
  fontFamily: font.mono,
  fontSize: type.footer.size,
  letterSpacing: type.footer.letterSpacing,
} as const;

/** Switch to another team, staying on the same kind of view. */
export function TeamSwitcher({
  season,
  team,
  view = 'network',
}: {
  season: string;
  team: string;
  /** Which page the other team should open on. */
  view?: 'network' | 'analysis';
}) {
  const router = useRouter();
  return (
    <select
      aria-label="Team"
      value={team.toUpperCase()}
      onChange={(event) => {
        const path = `/${season}/${event.target.value.toLowerCase()}`;
        router.push(view === 'analysis' ? `${path}/analysis` : path);
      }}
      style={{
        ...navLabel,
        color: color.text,
        background: 'transparent',
        border: `1px solid ${color.rule}`,
        borderRadius: 0,
        padding: '6px 10px',
        cursor: 'pointer',
        maxWidth: '100%',
      }}
    >
      {TEAMS.map((t) => (
        <option key={t.teamId} value={t.abbreviation}>
          {`${t.abbreviation} — ${t.city} ${t.name}`}
        </option>
      ))}
    </select>
  );
}

/** The network page's way out: all teams, this team's analysis, and any other team. */
export function ViewLinks({ season, team }: { season: string; team: string }) {
  const teamPath = team.toLowerCase();
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 16,
        marginLeft: 'auto',
        ...navLabel,
      }}
    >
      <Link href="/" style={linkStyle}>
        ALL TEAMS
      </Link>
      <Link href={`/${season}/${teamPath}/analysis`} style={linkStyle}>
        ANALYSIS
      </Link>
      <TeamSwitcher season={season} team={team} />
    </div>
  );
}
