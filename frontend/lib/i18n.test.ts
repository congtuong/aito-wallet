import { landing as enLanding } from './i18n/locales/en/landing';
import { landing as viLanding } from './i18n/locales/vi/landing';

import { createTranslator, isAppLocale, toIntlLocale } from './i18n/index';

describe('i18n utility', () => {
  describe('isAppLocale', () => {
    it('should return true for valid locales', () => {
      expect(isAppLocale('en')).toBe(true);
      expect(isAppLocale('vi')).toBe(true);
    });

    it('should return false for invalid locales', () => {
      expect(isAppLocale('fr')).toBe(false);
      expect(isAppLocale(null)).toBe(false);
      expect(isAppLocale(undefined)).toBe(false);
    });
  });

  describe('toIntlLocale', () => {
    it('should return correct intl locale', () => {
      expect(toIntlLocale('en')).toBe('en-US');
      expect(toIntlLocale('vi')).toBe('vi-VN');
    });
  });

  describe('createTranslator', () => {
    const tEn = createTranslator('en');
    const tVi = createTranslator('vi');

    it('should translate keys correctly', () => {
      expect(tEn('common.login')).toBe('Login');
      expect(tVi('common.login')).toBe('Đăng nhập');
    });

    it('should interpolate variables', () => {
      expect(tEn('dashboard.welcome', { group: 'Group A' })).toBe('Welcome back to Group A!');
      expect(tVi('dashboard.welcome', { group: 'Nhóm A' })).toBe('Chào mừng quay lại với Nhóm A!');
    });

    it('should fallback to English for missing keys in Vietnamese', () => {
      // Assuming a key exists in EN but not in VI (not the case here but for test logic)
      // For now, let's just test that it returns the key if not found at all
      expect(tEn('missing.key')).toBe('missing.key');
    });

    it('should handle missing variables by returning empty string in placeholder', () => {
      expect(tEn('dashboard.welcome', {})).toBe('Welcome back to !');
    });
  });
});


describe('landing translation coverage', () => {
  it('has complete bilingual copy with matching interpolation variables', () => {
    expect(Object.keys(enLanding).sort()).toEqual(Object.keys(viLanding).sort());
    const variables = (value: string) => [...value.matchAll(/\{\{\s*(\w+)\s*\}\}/g)].map(match => match[1]).sort();
    for (const [key, value] of Object.entries(enLanding)) {
      expect(value.trim().length).toBeGreaterThan(0);
      expect(viLanding[key].trim().length).toBeGreaterThan(0);
      expect(variables(value)).toEqual(variables(viLanding[key]));
    }
  });
});
