/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-require-imports */

// 1. Initialize JSDOM
const { JSDOM } = require('jsdom');
const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
  url: 'http://localhost',
});

// 2. Set globals IMMEDIATELY
(global as any).window = dom.window;
(global as any).document = dom.window.document;
(global as any).navigator = dom.window.navigator;
(global as any).Node = dom.window.Node;
(global as any).HTMLElement = dom.window.HTMLElement;
(global as any).DocumentFragment = dom.window.DocumentFragment;
(global as any).HTMLCollection = dom.window.HTMLCollection;
(global as any).NodeList = dom.window.NodeList;
(global as any).CharacterData = dom.window.CharacterData;
(global as any).Comment = dom.window.Comment;
(global as any).MouseEvent = dom.window.MouseEvent;
(global as any).KeyboardEvent = dom.window.KeyboardEvent;
(global as any).CustomEvent = dom.window.CustomEvent;
(global as any).getComputedStyle = dom.window.getComputedStyle;
(global as any).requestAnimationFrame = (callback: any) => setTimeout(callback, 0);
(global as any).cancelAnimationFrame = (id: any) => clearTimeout(id);

// 3. Mock localStorage and sessionStorage
const storageMock = () => {
  let storage: { [key: string]: string } = {};
  return {
    getItem: (key: string) => (key in storage ? storage[key] : null),
    setItem: (key: string, value: string) => { storage[key] = value || ''; },
    removeItem: (key: string) => { delete storage[key]; },
    clear: () => { storage = {}; },
    length: Object.keys(storage).length,
    key: (i: number) => Object.keys(storage)[i] || null,
  };
};

(global as any).localStorage = storageMock();
(global as any).sessionStorage = storageMock();

// Also set on globalThis for Bun compatibility
(globalThis as any).window = dom.window;
(globalThis as any).document = dom.window.document;
(globalThis as any).self = dom.window;
(globalThis as any).localStorage = (global as any).localStorage;
(globalThis as any).sessionStorage = (global as any).sessionStorage;
