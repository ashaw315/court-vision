import { describe, expect, it } from 'vitest';

import { rosterLabels } from '@/lib/names';

describe('rosterLabels', () => {
  it('leaves a unique surname alone', () => {
    const labels = rosterLabels([
      { personId: 1, displayName: 'Dončić', firstName: 'Luka' },
      { personId: 2, displayName: 'Reaves', firstName: 'Austin' },
    ]);
    expect(labels.get(1)).toBe('Dončić');
    expect(labels.get(2)).toBe('Reaves');
  });

  it('gives same-surname teammates a one-letter prefix when that is enough', () => {
    const labels = rosterLabels([
      { personId: 2544, displayName: 'James', firstName: 'LeBron' },
      { personId: 1642355, displayName: 'James', firstName: 'Bronny' },
    ]);
    expect(labels.get(2544)).toBe('L. James');
    expect(labels.get(1642355)).toBe('B. James');
  });

  it('lengthens the prefix only for the players who need it', () => {
    const labels = rosterLabels([
      { personId: 10, displayName: 'Williams', firstName: 'Jalen' },
      { personId: 11, displayName: 'Williams', firstName: 'Jaylin' },
      { personId: 12, displayName: 'Williams', firstName: 'Kenrich' },
    ]);
    expect(labels.get(10)).toBe('Jal. Williams');
    expect(labels.get(11)).toBe('Jay. Williams');
    expect(labels.get(12)).toBe('K. Williams');
  });

  it('never returns two equal labels, even without first names', () => {
    const labels = rosterLabels([
      { personId: 10, displayName: 'Williams' },
      { personId: 11, displayName: 'Williams', firstName: null },
    ]);
    expect(labels.get(10)).toBe('Williams (10)');
    expect(labels.get(11)).toBe('Williams (11)');
  });

  it('treats accents as the same letters when comparing surnames', () => {
    const labels = rosterLabels([
      { personId: 1, displayName: 'Dëmin', firstName: 'Egor' },
      { personId: 2, displayName: 'Demin', firstName: 'Ivan' },
    ]);
    expect(labels.get(1)).toBe('E. Dëmin');
    expect(labels.get(2)).toBe('I. Demin');
  });
});
