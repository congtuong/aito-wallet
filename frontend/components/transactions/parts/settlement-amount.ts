export function parseAmountInput(value: string): number {
  const cleaned = value.replace(/[,.]/g, "");
  return parseInt(cleaned, 10) || 0;
}
