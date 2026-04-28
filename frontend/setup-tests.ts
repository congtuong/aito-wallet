/* eslint-disable @typescript-eslint/ban-ts-comment */
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
  url: 'http://localhost',
});

// @ts-expect-error jsdom globals
global.window = dom.window;
// @ts-expect-error jsdom globals
global.document = dom.window.document;
// @ts-expect-error jsdom globals
global.navigator = dom.window.navigator;
// @ts-expect-error jsdom globals
global.HTMLElement = dom.window.HTMLElement;
// @ts-expect-error jsdom globals
global.Node = dom.window.Node;
// @ts-expect-error jsdom globals
global.CustomEvent = dom.window.CustomEvent;
// @ts-expect-error jsdom globals
global.getComputedStyle = dom.window.getComputedStyle;
// @ts-expect-error jsdom globals
global.requestAnimationFrame = (callback) => setTimeout(callback, 0);
// @ts-expect-error jsdom globals
global.cancelAnimationFrame = (id) => clearTimeout(id);

// Add testing-library jest-dom matchers
import '@testing-library/jest-dom';
