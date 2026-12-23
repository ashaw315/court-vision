import { describe, expect, it } from 'vitest';

import { placeLabels } from '@/lib/network/labels';

const VIEW = { width: 1060, height: 700 };

describe('placeLabels', () => {
  it('keeps the design spot when nothing is in the way', () => {
    const anchors = placeLabels([{ personId: 1, x: 900, y: 400, name: 'WATSON' }], VIEW, 22);
    expect(anchors.get(1)).toMatchObject({ anchor: 'start', tx: 946 });
  });

  it('moves a label off a neighbouring node', () => {
    // Gordon's left-hand label would run straight across Johnson's node.
    const anchors = placeLabels(
      [
        { personId: 1, x: 250, y: 560, name: 'HARDAWAY JR.' },
        { personId: 2, x: 330, y: 560, name: 'GORDON' },
      ],
      VIEW,
      22,
    );
    expect(anchors.get(1)).toMatchObject({ anchor: 'end' });
    expect(anchors.get(2)?.anchor).not.toBe('end');
  });

  it('places every node even when the plate is crowded', () => {
    const nodes = Array.from({ length: 8 }, (_, i) => ({
      personId: i, x: 400 + i * 10, y: 400, name: 'WILLIAMS',
    }));
    expect(placeLabels(nodes, VIEW, 22).size).toBe(8);
  });
});
