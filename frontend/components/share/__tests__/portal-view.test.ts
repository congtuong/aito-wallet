import { describe, expect, test } from 'bun:test';

import { resolvePortalRoute } from '../portal-view';

const TENANT = '11111111-1111-1111-1111-111111111111';

describe('resolvePortalRoute', () => {
  test('maps each portal tab path to its view', () => {
    expect(resolvePortalRoute(`/t/${TENANT}/share`).view).toBe('overview');
    expect(resolvePortalRoute(`/t/${TENANT}/share/events`).view).toBe('events');
    expect(resolvePortalRoute(`/t/${TENANT}/share/settle`).view).toBe('settle');
    expect(resolvePortalRoute(`/t/${TENANT}/share/payments`).view).toBe(
      'settle',
    );
    expect(resolvePortalRoute(`/t/${TENANT}/share/notifications`).view).toBe(
      'notifications',
    );
    expect(resolvePortalRoute(`/t/${TENANT}/share/settings`).view).toBe(
      'settings',
    );
  });

  test('keeps the event id from a detail link', () => {
    const eventId = '22222222-2222-2222-2222-222222222222';
    expect(resolvePortalRoute(`/t/${TENANT}/share/events/${eventId}`)).toEqual({
      view: 'events',
      eventId,
    });
  });

  test('events list has no event id', () => {
    expect(resolvePortalRoute(`/t/${TENANT}/share/events`).eventId).toBeNull();
  });

  test("no id leaks from other views' detail-ish paths", () => {
    const expenseId = '33333333-3333-3333-3333-333333333333';
    const route = resolvePortalRoute(
      `/t/${TENANT}/share/expenses/${expenseId}`,
    );
    expect(route.view).toBe('expenses');
    expect(route.eventId).toBeNull();
  });

  test('unknown segment falls back to overview', () => {
    expect(resolvePortalRoute(`/t/${TENANT}/share/bogus`).view).toBe(
      'overview',
    );
  });
});
