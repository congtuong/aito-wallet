/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-require-imports */

// 1. Initialize JSDOM
const { JSDOM } = require('jsdom');
const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
  url: 'http://localhost',
  pretendToBeVisual: true,
});

// 2. Set globals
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
  MutationObserver: class {
    constructor() {}
    observe() {}
    disconnect() {}
    takeRecords() { return []; }
  },
};

Object.entries(globals).forEach(([key, value]) => {
  (globalThis as any)[key] = value;
  (global as any)[key] = value;
});

// 3. Mock storage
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

(globalThis as any).localStorage = storageMock();
(globalThis as any).sessionStorage = storageMock();

// 4. Set up Mocks
const { mock } = require('bun:test');
const React = require('react');

// Global mocks
mock.module('@/components/members/context/locale-context', () => ({
  useLocale: () => ({ t: (key: string) => key, locale: 'en' }),
}));

mock.module('@/components/cash-out/context/auth', () => ({
  useAuth: () => ({
    user: { id: 'test-user-id', name: 'Test User' },
    isAuthenticated: true,
    isLoading: false,
  }),
}));

mock.module('next/navigation', () => ({
  usePathname: () => '/',
  useRouter: () => ({ push: () => {}, replace: () => {}, prefetch: () => {}, back: () => {} }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
}));

mock.module('gsap', () => ({
  default: {
    to: () => ({}),
    from: () => ({}),
    fromTo: () => ({}),
    timeline: () => ({ to: () => ({}), from: () => ({}), fromTo: () => ({}) }),
    context: (fn: any) => { fn(); return { revert: () => {} }; },
  },
}));

// 5. Jest Polyfill
(globalThis as any).jest = {
  fn: (impl: any) => (Bun as any).jest.fn(impl),
  mock: (path: string, factory: any) => mock.module(path, factory),
  clearAllMocks: () => {},
  resetAllMocks: () => {},
  requireActual: (path: string) => {
    if (path === 'react') return React;
    return require(path);
  },
};

export {};
