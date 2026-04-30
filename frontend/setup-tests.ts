/* eslint-disable @typescript-eslint/ban-ts-comment */
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!DOCTYPE html><html><body></body></html>', {
  url: 'http://localhost',
});

// @ts-ignore jsdom globals
global.window = dom.window;
// @ts-ignore jsdom globals
global.document = dom.window.document;
// @ts-ignore jsdom globals
global.navigator = dom.window.navigator;
// @ts-ignore jsdom globals
global.HTMLElement = dom.window.HTMLElement;
// @ts-ignore jsdom globals
global.Node = dom.window.Node;
// @ts-ignore jsdom globals
global.CustomEvent = dom.window.CustomEvent;
// @ts-ignore jsdom globals
global.getComputedStyle = dom.window.getComputedStyle;
// @ts-ignore jsdom globals
global.requestAnimationFrame = (callback) => setTimeout(callback, 0);
// @ts-ignore jsdom globals
global.cancelAnimationFrame = (id) => clearTimeout(id);

// Add testing-library jest-dom matchers
import '@testing-library/jest-dom';
