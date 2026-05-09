/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-require-imports */
import './init-dom';

// 1. SET UP MOCKS FIRST (before any other imports)
const { mock } = require('bun:test');
const React = require('react');

// Mock locale context
mock.module('@/lib/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: 'en',
    setLocale: () => {},
  }),
}));

// Mock auth context
mock.module('@/lib/auth', () => ({
  useAuth: () => ({
    user: { id: 'test-user-id', name: 'John Doe', email: 'test@example.com' },
    token: 'test-token',
    isAuthenticated: true,
    isLoading: false,
    login: async () => {},
    logout: async () => {},
  }),
}));

// Mock theme context
mock.module('@/lib/theme-context', () => ({
  useTheme: () => ({
    mode: 'dark',
    theme: 'dark',
    setMode: () => {},
  }),
  ThemeProvider: ({ children }: any) => children,
}));

// Mock next-themes
mock.module('next-themes', () => ({
  useTheme: () => ({
    theme: 'dark',
    setTheme: () => {},
    resolvedTheme: 'dark',
  }),
  ThemeProvider: ({ children }: any) => children,
}));

// Mock next/navigation
mock.module('next/navigation', () => ({
  usePathname: () => '/',
  useRouter: () => ({
    push: () => {},
    replace: () => {},
    prefetch: () => {},
    back: () => {},
    forward: () => {},
    refresh: () => {},
  }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
  redirect: (url: string) => url,
  notFound: () => {},
  permanentRedirect: (url: string) => url,
}));

// Mock next/link
mock.module('next/link', () => {
  const MockLink = ({ children, href }: any) => React.createElement('a', { href }, children);
  MockLink.displayName = 'MockLink';
  return {
    __esModule: true,
    default: MockLink,
  };
});

// Mock UI components
mock.module('@/components/ui/select', () => {
  const Select = ({ children, value, onValueChange, id }: any) => {
    return React.createElement('select', { 
      value, 
      id,
      onChange: (e: any) => onValueChange && onValueChange(e.target.value) 
    }, children);
  };
  Select.displayName = 'MockSelect';
  const SelectTrigger = ({ children }: any) => children;
  SelectTrigger.displayName = 'MockSelectTrigger';
  const SelectValue = ({ placeholder, value }: any) => React.createElement('span', {}, value || placeholder);
  SelectValue.displayName = 'MockSelectValue';
  const SelectContent = ({ children }: any) => children;
  SelectContent.displayName = 'MockSelectContent';
  const SelectItem = ({ children, value }: any) => React.createElement('option', { value }, children);
  SelectItem.displayName = 'MockSelectItem';
  return { Select, SelectTrigger, SelectValue, SelectContent, SelectItem };
});

mock.module('@/components/ui/card', () => {
  const Card = ({ children, className }: any) => React.createElement('div', { className }, children);
  Card.displayName = 'MockCard';
  const CardHeader = ({ children }: any) => React.createElement('div', {}, children);
  CardHeader.displayName = 'MockCardHeader';
  const CardTitle = ({ children }: any) => React.createElement('h3', {}, children);
  CardTitle.displayName = 'MockCardTitle';
  const CardContent = ({ children, className }: any) => React.createElement('div', { className }, children);
  CardContent.displayName = 'MockCardContent';
  return { Card, CardHeader, CardTitle, CardContent };
});

mock.module('@/components/ui/badge', () => {
  const Badge = ({ children, variant, className }: any) => 
    React.createElement('span', { className: `${className} badge-${variant}` }, children);
  Badge.displayName = 'MockBadge';
  return { Badge };
});

// 2. NOW IMPORT LIBRARIES
import '@testing-library/jest-dom';
const { cleanup } = require('@testing-library/react');
const { afterEach } = require('bun:test');

// 3. JEST POLYFILL
const jestPolyfill = {
  requireActual: (path: string) => {
    if (path === 'react') return React;
    try {
      return require(path);
    } catch (e) {
      return {};
    }
  },
  mock: (path: string, factory?: any) => {
    return mock.module(path, factory || (() => ({})));
  },
  fn: (implementation?: any) => {
    // @ts-expect-error - Bun.jest
    if (typeof Bun !== 'undefined' && (Bun as any).jest) return (Bun as any).jest.fn(implementation);
    
    const mockFn = (...args: any[]) => {
      mockFn.mock.calls.push(args);
      if (implementation) return implementation(...args);
    };
    mockFn.mock = { calls: [] as any[][] };
    mockFn.mockReturnValue = (val: any) => {
      implementation = () => val;
      return mockFn;
    };
    mockFn.mockResolvedValue = (val: any) => {
      implementation = () => Promise.resolve(val);
      return mockFn;
    };
    mockFn.mockRejectedValue = (val: any) => {
      implementation = () => Promise.reject(val);
      return mockFn;
    };
    mockFn.mockImplementation = (fn: any) => {
      implementation = fn;
      return mockFn;
    };
    mockFn.mockReturnValueOnce = (val: any) => {
      const prev = implementation;
      implementation = (...args: any[]) => {
        implementation = prev;
        return val;
      };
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

// --- DOM CLEANUP ---
afterEach(() => {
  cleanup();
});
