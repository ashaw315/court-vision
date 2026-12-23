/**
 * Where each node's label goes, so labels do not sit on top of other nodes or labels.
 *
 * The design's rule — push a label away from the centre column, or above/below for centre
 * nodes — is kept as the first choice for every node. Only when that spot collides with
 * another node or an already-placed label does a node try the other side, then above,
 * then below. A plate with no crowding therefore renders exactly as before; a crowded one
 * (Denver's Gordon and Johnson, the Lakers' Hayes and Hachimura) stops overprinting.
 */

export type LabelAnchor = {
  /** x of the text anchor. */
  tx: number;
  /** Baseline of the name line; the readout sits 13 units below it. */
  ty: number;
  /** Baseline of the small index line above the name. */
  iy: number;
  anchor: 'start' | 'middle' | 'end';
};

export interface LabelledNode {
  personId: number;
  x: number;
  y: number;
  /** The name as drawn (upper-cased on the plate). */
  name: string;
}

type Box = { x0: number; y0: number; x1: number; y1: number };

/** Approximate advance per character of the mono name line (12px, 0.12em tracking). */
const NAME_CHAR = 8.7;
/** The readout line ("85% ASSISTED") is about this wide. */
const READOUT_WIDTH = 90;

function candidates(node: LabelledNode, view: { width: number; height: number }): LabelAnchor[] {
  const above: LabelAnchor = { tx: node.x, ty: node.y - 50, iy: node.y - 63, anchor: 'middle' };
  const below: LabelAnchor = { tx: node.x, ty: node.y + 52, iy: node.y + 39, anchor: 'middle' };
  const right: LabelAnchor = { tx: node.x + 46, ty: node.y + 4, iy: node.y - 9, anchor: 'start' };
  const left: LabelAnchor = { tx: node.x - 46, ty: node.y + 4, iy: node.y - 9, anchor: 'end' };

  const isCentreColumn = Math.abs(node.x - view.width / 2) < 120;
  if (isCentreColumn) {
    return node.y < view.height / 2 ? [above, below, right, left] : [below, above, right, left];
  }
  return node.x > view.width / 2 ? [right, left, above, below] : [left, right, above, below];
}

function boxOf(anchor: LabelAnchor, name: string): Box {
  const width = Math.max(name.length * NAME_CHAR, READOUT_WIDTH);
  const x0 = anchor.anchor === 'start'
    ? anchor.tx
    : anchor.anchor === 'end'
      ? anchor.tx - width
      : anchor.tx - width / 2;
  return { x0, x1: x0 + width, y0: anchor.iy - 9, y1: anchor.ty + 16 };
}

function overlaps(a: Box, b: Box): boolean {
  return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
}

/**
 * One anchor per node. Nodes are placed in the order given, so pass the most important
 * first: they keep their preferred spot and the rest move around them.
 */
export function placeLabels(
  nodes: LabelledNode[],
  view: { width: number; height: number },
  radius: number,
): Map<number, LabelAnchor> {
  const circles: Box[] = nodes.map((n) => ({
    x0: n.x - radius - 4,
    x1: n.x + radius + 4,
    y0: n.y - radius - 4,
    y1: n.y + radius + 4,
  }));
  const placed: Box[] = [];
  const result = new Map<number, LabelAnchor>();

  nodes.forEach((node, index) => {
    const options = candidates(node, view);
    let best = options[0];
    let bestHits = Number.POSITIVE_INFINITY;
    for (const option of options) {
      const box = boxOf(option, node.name);
      const hits = circles.filter((c, i) => i !== index && overlaps(box, c)).length
        + placed.filter((p) => overlaps(box, p)).length;
      if (hits < bestHits) {
        best = option;
        bestHits = hits;
      }
      if (hits === 0) break;
    }
    result.set(node.personId, best);
    placed.push(boxOf(best, node.name));
  });

  return result;
}
