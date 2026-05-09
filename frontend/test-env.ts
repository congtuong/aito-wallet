/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-require-imports */

// 1. Initialize JSDOM
const { JSDOM } = require('jsdom');
const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
  url: 'http://localhost',
  pretendToBeVisual: true,
});

// 2. Set globals IMMEDIATELY
const globals: any = {
  window: dom.window,
  document: dom.window.document,
  navigator: dom.window.navigator,
  Node: dom.window.Node,
  HTMLElement: dom.window.HTMLElement,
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
};

// Robust MutationObserver polyfill
if (dom.window.MutationObserver) {
  globals.MutationObserver = dom.window.MutationObserver;
} else {
  globals.MutationObserver = class {
    observe() {}
    disconnect() {}
    takeRecords() { return []; }
  };
}

Object.entries(globals).forEach(([key, value]) => {
  Object.defineProperty(globalThis, key, { value, writable: true, configurable: true });
  (global as any)[key] = value;
});

// 3. Mock localStorage and sessionStorage
const storageMock = () => {
  let storage: { [key: string]: string } = {};
  return {
    getItem: (key: string) => (key in storage ? storage[key] : null),
    setItem: (key: string, value: string) => { storage[key] = value || ''; },
    removeItem: (key: string) => { delete storage[key]; },
    clear: () => { storage = {}; },
    get length() { return Object.keys(storage).length; },
    key: (i: number) => Object.keys(storage)[i] || null,
  };
};

const ls = storageMock();
const ss = storageMock();
Object.defineProperty(globalThis, 'localStorage', { value: ls, writable: true });
Object.defineProperty(globalThis, 'sessionStorage', { value: ss, writable: true });
(global as any).localStorage = ls;
(global as any).sessionStorage = ss;

// 4. Set up Mocks
const { mock } = require('bun:test');
const React = require('react');

// Global mocks
const globalMocks = {
  '@/lib/locale-context': () => ({
    useLocale: () => ({ t: (key: string) => key, locale: 'en', setLocale: () => {} }),
  }),
  '@/lib/auth': () => ({
    useAuth: () => ({
      user: { id: 'test-user-id', name: 'John Doe', email: 'test@example.com' },
      isAuthenticated: true,
      isLoading: false,
    }),
  }),
  '@/lib/theme-context': () => ({
    useTheme: () => ({ mode: 'dark', theme: 'dark', setMode: () => {} }),
    ThemeProvider: ({ children }: any) => children,
  }),
  'next-themes': () => ({
    useTheme: () => ({ theme: 'dark', setTheme: () => {}, resolvedTheme: 'dark' }),
    ThemeProvider: ({ children }: any) => children,
  }),
  'next/navigation': () => ({
    usePathname: () => '/',
    useRouter: () => ({ push: () => {}, replace: () => {}, prefetch: () => {}, back: () => {}, refresh: () => {} }),
    useSearchParams: () => new URLSearchParams(),
    useParams: () => ({}),
  }),
  'next/link': () => {
    const MockLink = ({ children, href }: any) => React.createElement('a', { href }, children);
    return { __esModule: true, default: MockLink };
  },
  '@/components/ui/select': () => {
    const Select = ({ children, value, onValueChange, id }: any) => React.createElement('select', { value, id, onChange: (e: any) => onValueChange && onValueChange(e.target.value) }, children);
    const SelectTrigger = ({ children }: any) => children;
    const SelectValue = ({ placeholder, value }: any) => React.createElement('span', {}, value || placeholder);
    const SelectContent = ({ children }: any) => children;
    const SelectItem = ({ children, value }: any) => React.createElement('option', { value }, children);
    return { Select, SelectTrigger, SelectValue, SelectContent, SelectItem };
  },
  '@/components/ui/card': () => {
    const Card = ({ children, className }: any) => React.createElement('div', { className }, children);
    const CardHeader = ({ children }: any) => React.createElement('div', {}, children);
    const CardTitle = ({ children }: any) => React.createElement('h3', {}, children);
    const CardContent = ({ children, className }: any) => React.createElement('div', { className }, children);
    return { Card, CardHeader, CardTitle, CardContent };
  },
  '@/components/ui/badge': () => {
    const Badge = ({ children, variant, className }: any) => React.createElement('span', { className: `${className} badge-${variant}` }, children);
    return { Badge };
  }
};

Object.entries(globalMocks).forEach(([path, factory]) => {
  mock.module(path, factory);
});

// 5. Jest Polyfill
const jestPolyfill = {
  requireActual: (path: string) => {
    if (path === 'react') return React;
    try { return require(path); } catch (e) { return {}; }
  },
  mock: (path: string, factory?: any) => mock.module(path, factory || (() => ({}))),
  fn: (implementation?: any) => {
    if (typeof Bun !== 'undefined' && (Bun as any).jest) return (Bun as any).jest.fn(implementation);
    const mockFn = (...args: any[]) => {
      mockFn.mock.calls.push(args);
      if (implementation) return implementation(...args);
    };
    mockFn.mock = { calls: [] as any[][] };
    mockFn.mockReturnValue = (val: any) => { implementation = () => val; return mockFn; };
    mockFn.mockResolvedValue = (val: any) => { implementation = () => Promise.resolve(val); return mockFn; };
    mockFn.mockReturnValueOnce = (val: any) => {
      const prev = implementation;
      implementation = (...args: any[]) => { implementation = prev; return val; };
      return mockFn;
    };
    return mockFn;
  },
  spyOn: () => ({ mockReturnValue: () => {} }),
  clearAllMocks: () => {},
  resetAllMocks: () => {},
  requireMock: (path: string) => require(path),
};

Object.defineProperty(globalThis, 'jest', {
  get() { return jestPolyfill; },
  set() { /* prevent overwriting */ },
  configurable: true,
});
(global as any).jest = jestPolyfill;

// 6. Test Utilities
const { afterEach } = require('bun:test');
afterEach(() => {
  try {
    const { cleanup } = require('@testing-library/react');
    cleanup();
  } catch (e) {
    // Ignore cleanup errors
  }
});

export {};
