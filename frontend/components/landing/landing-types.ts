/** Translator signature shared by the landing page sub-components. */
export type LandingTranslator = (
  key: string,
  vars?: Record<string, string | number>,
) => string;
