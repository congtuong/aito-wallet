import type { NotificationActionHandler } from './types';

export class NotificationActionFactory {
  private handlers = new Map<string, NotificationActionHandler>();

  register(handler: NotificationActionHandler): void {
    this.handlers.set(handler.type, handler);
  }

  get(type: string): NotificationActionHandler | undefined {
    return this.handlers.get(type);
  }

  has(type: string): boolean {
    return this.handlers.has(type);
  }

  types(): string[] {
    return Array.from(this.handlers.keys());
  }
}
