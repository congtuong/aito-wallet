/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-require-imports */

// 1. Initialize JSDOM Singleton
if (!(global as any).document) {
  const { JSDOM } = require('jsdom');
  const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
    url: 'http://localhost',
    pretendToBeVisual: true,
  });

  const globals: any = {
    window: dom.window,
    document: dom.window.document,
    navigator: dom.window.navigator,
    Node: dom.window.Node,
    Element: dom.window.Element,
    HTMLElement: dom.window.HTMLElement,
    Event: dom.window.Event,
    DocumentFragment: dom.window.DocumentFragment,
    HTMLCollection: dom.window.HTMLCollection,
    NodeList: dom.window.NodeList,
    CharacterData: dom.window.CharacterData,
    Comment: dom.window.Comment,
    MouseEvent: dom.window.MouseEvent,
    KeyboardEvent: dom.window.KeyboardEvent,
    CustomEvent: dom.window.CustomEvent,
    getComputedStyle: dom.window.getComputedStyle,
    requestAnimationFrame: (callback: any) => setTimeout(callback, 0),
    cancelAnimationFrame: (id: any) => clearTimeout(id),
    self: dom.window,
    TextEncoder: require('util').TextEncoder,
    TextDecoder: require('util').TextDecoder,
    MutationObserver: class {
      constructor() {}
      observe() {}
      disconnect() {}
      takeRecords() { return []; }
    },
  };

  Object.entries(globals).forEach(([key, value]) => {
    Object.defineProperty(global, key, { value, writable: true, configurable: false });
    Object.defineProperty(globalThis, key, { value, writable: true, configurable: false });
  });

  // motion-craft §8: stub matchMedia for usePrefersReducedMotion hook
  const matchMediaStub = (query: string): MediaQueryList =>
    ({
      matches: false,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
      onchange: null,
      dispatchEvent: () => false,
    }) as unknown as MediaQueryList;
  if (typeof dom.window.matchMedia !== 'function') {
    Object.defineProperty(dom.window, 'matchMedia', { value: matchMediaStub, writable: true, configurable: true });
  }
  Object.defineProperty(global, 'matchMedia', { value: matchMediaStub, writable: true, configurable: false });
  Object.defineProperty(globalThis, 'matchMedia', { value: matchMediaStub, writable: true, configurable: false });

  (global as any).localStorage = dom.window.localStorage;
  (global as any).sessionStorage = dom.window.sessionStorage;
  (globalThis as any).localStorage = (global as any).localStorage;
  (globalThis as any).sessionStorage = (global as any).sessionStorage;
}

// 2. Import Libraries and Extend Expect
import * as matchers from '@testing-library/jest-dom/matchers';
const { expect: bunExpect, afterEach, beforeEach } = require('bun:test');
const { cleanup } = require('@testing-library/react');

if (!(bunExpect as any)._JEST_DOM_EXTENDED) {
  (bunExpect as any).extend(matchers);
  (bunExpect as any)._JEST_DOM_EXTENDED = true;
}

// 3. Set up Global Mocks
const { mock } = require('bun:test');
const React = require('react');

mock.module('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dictionary: Record<string, string> = {
        'finance.title': 'Finance Hub',
        'finance.subtitle': 'Manage group expenses',
        'finance.newEntry': 'New Entry',
        'finance.tabs.expenses': 'Expenses',
        'finance.tabs.payments': 'Payments',
        'finance.tabs.transfers': 'Transfers',
        'finance.tabs.auditLog': 'Audit Log',
        'common.dashboard': 'Dashboard',
        'common.finance': 'Finance',
        'common.community': 'Community',
        'common.settings': 'Settings',
        'common.edit': 'Edit',
        'common.delete': 'Delete',
        'settings.bank.default': 'Default',
        'settings.bank.accountNumber': 'Account Number',
        'settings.bank.accountName': 'Account Name',
        // Member detail tab labels — Radix tabs need accessible names; the
        // real dictionary values come from lib/i18n/locales/*/members.ts.
        'members.detail.tab.profile': 'Profile',
        'members.detail.tab.activity': 'Activity',
        'members.detail.tab.transfers': 'Transfers',
        'members.detail.tab.events': 'Events',
        'members.detail.tab.settle': 'Settle',
        'members.role.member': 'Member',
        'members.profile.phone': 'Phone',
        'members.profile.role': 'Role',
        'members.activity.empty': 'No activity yet',
        'members.detail.votes': '{{count}} votes',
        // Phase 06 empty-state variants
        'members.empty.noMembers.title': 'No members yet',
        'members.empty.noMembers.body': 'Add your first player to start tracking expenses and shuttles.',
        'members.empty.noMembers.cta': 'Add first member',
        'members.empty.noMatches.title': 'No matches',
        'members.empty.noMatches.body': 'Try a different name or clear the active filter.',
        'members.empty.noMatches.clearCta': 'Clear search',
        'members.empty.allArchived.title': 'Every member is archived',
        'members.empty.allArchived.body': 'Restore archived members to bring them back into the active list.',
        // Boundary pages
        'app.notFound.title': 'Page not found',
        'app.notFound.home': 'Home',
        'app.notFound.findGroup': 'Find a group',
        'app.itemNotFound.back': 'Back to dashboard',
        'app.error.retry': 'Try again',
        'app.shareExpired.title': 'Share link expired',
        'app.shareExpired.signIn': 'Go to sign in',
        // Phase 05 lockout notice
        'share.pin.lockedNotice.title': 'Account locked',
        'share.pin.lockedNotice.body': 'Too many wrong attempts. Reach out to your admin.',
        'share.pin.lockedNotice.contactAdmin': 'Contact your admin',
        'share.pin.label': 'PIN',
      };
      // For tabs, sometimes it uses capitalized keys
      if (key === 'Expenses') return 'Expenses';
      if (key === 'Payments') return 'Payments';
      if (key === 'Transfers') return 'Transfers';
      if (key === 'Audit Log') return 'Audit Log';

      return dictionary[key] || key;
    },
    locale: 'en',
    setLocale: () => {}
  }),
}));

mock.module('@/components/cash-out/context/auth', () => ({
  useAuth: () => ({
    user: { id: 'test-user-id', name: 'Test User' },
    isAuthenticated: true,
    isLoading: false,
  }),
}));

mock.module('@/lib/context/theme-context', () => ({
  useTheme: () => ({ mode: 'dark', theme: 'dark', setMode: () => {} }),
  ThemeProvider: ({ children }: any) => children,
}));

mock.module('next/navigation', () => ({
  usePathname: () => '/',
  useRouter: () => ({ push: () => {}, replace: () => {}, prefetch: () => {}, back: () => {}, refresh: () => {}, forward: () => {} }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
  redirect: (url: string) => url,
  notFound: () => {},
  permanentRedirect: (url: string) => url,
}));

mock.module('gsap', () => {
  const tweenLike = { kill: () => {}, pause: () => {}, resume: () => {}, progress: () => 0 };
  const gsapMock = {
    to: (_t: any, _v: any) => ({ ...tweenLike }),
    from: (_t: any, _v: any) => ({ ...tweenLike }),
    fromTo: (_t: any, _f: any, _v: any) => ({ ...tweenLike }),
    set: () => ({ ...tweenLike }),
    timeline: () => ({ to: () => tweenLike, from: () => tweenLike, fromTo: () => tweenLike, kill: () => {}, pause: () => {} }),
    context: (fn: any) => { if (typeof fn === 'function') fn({}); return { revert: () => {} }; },
    registerPlugin: () => {},
  };
  return { __esModule: true, default: gsapMock, gsap: gsapMock };
});

// Generic stub for the api module — every method on every *Api namespace
// returns a safe empty value (array for list-shaped methods, object for
// single-item getters, primitive for scalar getters). Individual tests
// can still override specific methods by writing into the namespace's
// backing store (e.g. `memberApi.getById = mock(...)`) since the proxy
// checks the backing object before falling back to the default stub.
mock.module('@/lib/api', () => {
  const noopFn = () => undefined;
  const looksLikeList = (key: string) =>
    /(list|recent|feed|^all$|search|month|day|range)/i.test(key);
  const apiNamespace = (_name: string) => {
    const store: Record<string, any> = {};
    const defaultMethod = (key: string) => (..._args: any[]) => {
      if (looksLikeList(key)) {
        return Promise.resolve({ items: [], value: [], ok: true });
      }
      return Promise.resolve({});
    };
    return new Proxy(store, {
      get: (target, prop) => {
        if (typeof prop === 'symbol') return undefined;
        if (prop in target) return target[prop as string];
        if (
          prop === 'inspect' ||
          prop === 'toJSON' ||
          prop === 'then' ||
          prop === 'catch'
        ) {
          return undefined;
        }
        if (typeof prop === 'string') {
          return defaultMethod(prop);
        }
        return undefined;
      },
      set: (target, prop, value) => {
        if (typeof prop === 'string') {
          target[prop] = value;
        }
        return true;
      },
    });
  };
  return {
    authApi: apiNamespace('authApi'),
    userBankAccountApi: apiNamespace('userBankAccountApi'),
    webhookSecretApi: apiNamespace('webhookSecretApi'),
    tenantApi: apiNamespace('tenantApi'),
    memberApi: apiNamespace('memberApi'),
    paymentApi: apiNamespace('paymentApi'),
    cashOutApi: apiNamespace('cashOutApi'),
    noteApi: apiNamespace('noteApi'),
    transferApi: apiNamespace('transferApi'),
    settlementApi: apiNamespace('settlementApi'),
    recurringApi: apiNamespace('recurringApi'),
    notificationApi: apiNamespace('notificationApi'),
    reportApi: apiNamespace('reportApi'),
    activityApi: apiNamespace('activityApi'),
    aiSettingsApi: apiNamespace('aiSettingsApi'),
    telegramApi: apiNamespace('telegramApi'),
    tenantGroupApi: apiNamespace('tenantGroupApi'),
    bankConfigApi: apiNamespace('bankConfigApi'),
    bankListApi: apiNamespace('bankListApi'),
    agentSessionApi: apiNamespace('agentSessionApi'),
    eventApi: apiNamespace('eventApi'),
    shareTokenApi: apiNamespace('shareTokenApi'),
    setTokens: noopFn,
    // The register page sends the token the PIN sign-in minted, so the
    // backend can hand the member's own row over to the new account.
    getAccessToken: () => null,
    formatVnd: (n: number | string | undefined) => `${n ?? 0} ₫`,
    calculateLineItemsTotal: noopFn,
    ApiError: class ApiError extends Error {},
  };
});

// 4. Jest Polyfill Singleton
if (!(globalThis as any).jest) {
  const jestPolyfill = {
    fn: (impl: any) => (Bun as any).jest.fn(impl),
    mock: (path: string, factory: any) => mock.module(path, factory),
    clearAllMocks: () => {},
    resetAllMocks: () => {},
    requireActual: (path: string) => (path === 'react' ? React : require(path)),
    spyOn: () => ({ mockReturnValue: () => {} }),
  };
  (global as any).jest = jestPolyfill;
  (globalThis as any).jest = jestPolyfill;
}

// 5. react-aria compatibility
// `useFocusVisible` (pulled in by Button/Sheet) replaces
// `HTMLElement.prototype.focus` on first use. bun test runs every file in one
// process, so the second file that mounts those components re-assigns it — and
// throws "Attempted to assign to readonly property" when the first pass left a
// non-writable descriptor behind. Keep the hook writable for the whole run.
if ((global as any).window?.HTMLElement) {
  const proto = (global as any).window.HTMLElement.prototype;
  let currentFocus = proto.focus;
  Object.defineProperty(proto, 'focus', {
    configurable: true,
    get() {
      return currentFocus;
    },
    set(fn) {
      currentFocus = fn;
    },
  });
}

// 6. Lifecycle Management
beforeEach(() => {
  if (document.body) {
    document.body.innerHTML = '';
  }
});

afterEach(() => {
  try {
    cleanup();
  } catch (e) {}
});

export {};
