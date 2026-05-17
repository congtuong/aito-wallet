import { describe, test, expect, beforeEach } from 'bun:test';
import { NotificationActionFactory } from '../NotificationActionFactory';
import type { NotificationActionHandler, NotificationActionProps } from '../types';
import type { NotificationResponse } from '@/lib/types';

function createMockHandler(type: string): NotificationActionHandler {
  const MockComponent = (_props: NotificationActionProps) => null;
  return {
    type,
    component: MockComponent,
    shouldRender: () => true,
  };
}

describe('NotificationActionFactory', () => {
  let factory: NotificationActionFactory;

  beforeEach(() => {
    factory = new NotificationActionFactory();
  });

  test('register and get a handler', () => {
    const handler = createMockHandler('test_type');
    factory.register(handler);
    expect(factory.get('test_type')).toBe(handler);
  });

  test('has returns true for registered type, false for unknown', () => {
    factory.register(createMockHandler('my_type'));
    expect(factory.has('my_type')).toBe(true);
    expect(factory.has('unknown')).toBe(false);
  });

  test('get returns undefined for unknown type', () => {
    expect(factory.get('nonexistent')).toBeUndefined();
  });

  test('register overwrites existing handler for same type', () => {
    const handler1 = createMockHandler('same_type');
    const handler2 = createMockHandler('same_type');
    factory.register(handler1);
    factory.register(handler2);
    expect(factory.get('same_type')).toBe(handler2);
  });

  test('types returns all registered type strings', () => {
    factory.register(createMockHandler('type_a'));
    factory.register(createMockHandler('type_b'));
    factory.register(createMockHandler('type_c'));
    const types = factory.types();
    expect(types).toContain('type_a');
    expect(types).toContain('type_b');
    expect(types).toContain('type_c');
    expect(types.length).toBe(3);
  });
});
