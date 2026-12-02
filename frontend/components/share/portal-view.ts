import type { PortalView } from './parts/PortalNav';

const VIEWS: Record<string, PortalView> = {
  overview: 'overview',
  expenses: 'expenses',
  // Legacy `/share/payments` URL from the two-tab payment design.
  payments: 'settle',
  settle: 'settle',
  events: 'events',
  members: 'members',
  notifications: 'notifications',
  settings: 'settings',
};

export interface PortalRoute {
  view: PortalView;
  /** Event id from `/share/events/<id>`; null on every other portal path. */
  eventId: string | null;
}

/**
 * Map a `/t/<tenant>/share/...` pathname to the portal view it opens.
 *
 * `/share/events/<id>` is a detail link (the Telegram bot and notifications
 * both emit it), so the id must survive the route split: dropping it leaves
 * the events list open instead of the event the user was sent to.
 */
export function resolvePortalRoute(pathname: string): PortalRoute {
  const parts = pathname.split('/').filter(Boolean);
  const shareIndex = parts.indexOf('share');
  const segment = shareIndex >= 0 ? parts[shareIndex + 1] : undefined;
  const tail = shareIndex >= 0 ? parts[shareIndex + 2] : undefined;
  return {
    view: VIEWS[segment ?? ''] ?? 'overview',
    eventId: segment === 'events' && tail ? tail : null,
  };
}
