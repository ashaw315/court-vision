'use client';

import { useSyncExternalStore } from 'react';

/**
 * Is the viewport phone-narrow?
 *
 * The plates are drawn for a laptop page. Below this width the network scales down until
 * its labels are unreadable and the outermost names run off the screen, so a few layout
 * choices switch: the reading guide starts collapsed, and the network keeps a readable
 * minimum width inside a sideways-scrolling frame.
 *
 * Same `useSyncExternalStore` pattern as `useReducedMotion`. The server snapshot is
 * `false`, so the first paint is the desktop layout and a phone adjusts on hydration.
 */

export const NARROW_QUERY = '(max-width: 760px)';

function subscribe(onChange: () => void): () => void {
  if (typeof window === 'undefined' || !window.matchMedia) return () => {};
  const media = window.matchMedia(NARROW_QUERY);
  media.addEventListener('change', onChange);
  return () => media.removeEventListener('change', onChange);
}

function getSnapshot(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia(NARROW_QUERY).matches;
}

function getServerSnapshot(): boolean {
  return false;
}

export function useNarrow(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
