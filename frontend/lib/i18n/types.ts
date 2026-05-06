export type AppLocale = 'en' | 'vi';

export type Dictionary = Record<string, string>;

export interface I18nSchema {
  common: Dictionary;
  auth: Dictionary;
  app: Dictionary;
  dashboard: Dictionary;
  reports: Dictionary;
  finance: Dictionary;
  debts: Dictionary;
  members: Dictionary;
  transactions: Dictionary;
  notifications: Dictionary;
  recurring: Dictionary;
  settings: Dictionary;
  cashout: Dictionary;
  copilot: Dictionary;
  home: Dictionary;
  landing: Dictionary;
  profile: Dictionary;
  transfer: Dictionary;
}
