/** Translator signature shared by the cash-out form sub-components. */
export type FormTranslator = (
  key: string,
  vars?: Record<string, string | number>,
) => string;
