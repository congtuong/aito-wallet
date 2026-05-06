import { enMessages } from './locales/en/index';
import { viMessages } from './locales/vi/index';
import { AppLocale, Dictionary } from './types';

export * from './types';

const FALLBACK_LOCALE: AppLocale = 'en';

const MESSAGES: Record<AppLocale, Dictionary> = {
  en: enMessages,
  vi: viMessages,
};

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, key: string) => {
    const value = vars[key];
    return value === undefined || value === null ? '' : String(value);
  });
}

function getMessage(locale: AppLocale, key: string): string | undefined {
  return MESSAGES[locale][key] ?? MESSAGES[FALLBACK_LOCALE][key];
}

export function isAppLocale(value: string | null | undefined): value is AppLocale {
  return value === 'en' || value === 'vi';
}

export function toIntlLocale(locale: AppLocale): string {
  return locale === 'vi' ? 'vi-VN' : 'en-US';
}

export function createTranslator(locale: AppLocale) {
  return (key: string, vars?: Record<string, string | number>): string => {
    const message = getMessage(locale, key);
    if (!message) return key;
    return interpolate(message, vars);
  };
}
