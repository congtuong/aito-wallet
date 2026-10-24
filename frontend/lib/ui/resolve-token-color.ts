"use client";

/**
 * Resolve a CSS custom property to a concrete `#rrggbb` colour.
 *
 * Several renderers hand colours straight to a canvas, an SVG presentation
 * attribute or a third-party parser (the `qrcode` library, recharts'
 * `fill` prop). Those consumers do NOT understand `var(--token)` — an SVG
 * `fill="var(--chart-1)"` is invalid, and the QR library only accepts hex.
 * So the token has to be read out of the cascade and converted here.
 *
 * The tokens in `globals.css` are `oklch(...)`, so the conversion is done
 * arithmetically (OKLCH → OKLab → linear sRGB → sRGB) rather than through a
 * canvas: a canvas is unavailable in some rendering environments, and the
 * maths is exact.
 *
 * Returns `null` when the token cannot be resolved (no DOM, an unknown
 * token, or a colour space this module does not handle) so callers can
 * fall back.
 */
export function resolveTokenColor(token: string): string | null {
  if (typeof window === "undefined" || typeof document === "undefined") {
    return null;
  }

  let raw: string;
  try {
    raw = window
      .getComputedStyle(document.documentElement)
      .getPropertyValue(token)
      .trim();
  } catch {
    return null;
  }
  if (!raw) return null;

  return toHex(raw);
}

/**
 * Resolve a list of CSS custom properties to concrete colour strings.
 * Tokens that cannot be resolved are dropped, so the caller always gets a
 * (possibly shorter) list of usable colours.
 */
export function resolveTokenColors(tokens: string[]): string[] {
  const colors: string[] = [];
  for (const token of tokens) {
    const color = resolveTokenColor(token);
    if (color) colors.push(color);
  }
  return colors;
}

/**
 * Resolve a pair of tokens to a high-contrast pair.
 *
 * Some consumers encode data rather than decorate it — a QR code, for
 * instance — and need the darker colour to be the "ink" and the lighter to
 * be the "paper" no matter which theme is active. This returns the two
 * resolved colours ordered dark-first, so the pair is always readable.
 */
export function resolveHighContrastPair(
  darkToken: string,
  lightToken: string,
): { dark: string; light: string } | null {
  const a = resolveTokenColor(darkToken);
  const b = resolveTokenColor(lightToken);
  if (!a || !b) return null;
  return luminance(a) <= luminance(b)
    ? { dark: a, light: b }
    : { dark: b, light: a };
}

/** Convert a CSS colour string to `#rrggbb`, or `null` if unsupported. */
function toHex(value: string): string | null {
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.exec(value);
  if (hex) {
    const digits = hex[1].slice(0, 6);
    return `#${digits.length === 3 ? digits.replace(/./g, (c) => c + c) : digits}`.toLowerCase();
  }

  const rgb = /^rgba?\(([^)]+)\)$/i.exec(value);
  if (rgb) {
    const parts = rgb[1].split(/[,/\s]+/).filter(Boolean).map(Number);
    if (parts.length >= 3 && parts.slice(0, 3).every((n) => Number.isFinite(n))) {
      return rgbToHex(parts[0], parts[1], parts[2]);
    }
  }

  const oklch = /^oklch\(\s*([0-9.]+%?)\s+([0-9.]+%?)\s+([0-9.]+)(?:\s*\/\s*[0-9.]+%?)?\s*\)$/i.exec(value);
  if (oklch) {
    const lightness = parsePercentOrNumber(oklch[1]);
    const chroma = parsePercentOrNumber(oklch[2]);
    const hue = Number(oklch[3]);
    if (Number.isFinite(lightness) && Number.isFinite(chroma) && Number.isFinite(hue)) {
      const [r, g, b] = oklchToRgb(lightness, chroma, hue);
      return rgbToHex(r, g, b);
    }
  }

  return null;
}

/** `50%` → 0.5, `0.5` → 0.5. */
function parsePercentOrNumber(raw: string): number {
  return raw.endsWith("%") ? Number(raw.slice(0, -1)) / 100 : Number(raw);
}

/**
 * OKLCH → OKLab → linear sRGB → sRGB, each channel in 0..255.
 * Follows the CSS Color 4 conversion.
 */
function oklchToRgb(lightness: number, chroma: number, hue: number): [number, number, number] {
  const hRad = (hue * Math.PI) / 180;
  const a = chroma * Math.cos(hRad);
  const b = chroma * Math.sin(hRad);

  const l_ = lightness + 0.3963377774 * a + 0.2158037573 * b;
  const m_ = lightness - 0.1055613458 * a - 0.0638541728 * b;
  const s_ = lightness - 0.0894841775 * a - 1.291485548 * b;

  const l = l_ * l_ * l_;
  const m = m_ * m_ * m_;
  const s = s_ * s_ * s_;

  const linearR = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s;
  const linearG = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s;
  const linearB = -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s;

  return [
    clampChannel(gammaEncode(linearR)),
    clampChannel(gammaEncode(linearG)),
    clampChannel(gammaEncode(linearB)),
  ];
}

/** Linear → sRGB transfer function. */
function gammaEncode(linear: number): number {
  return linear <= 0.0031308
    ? 12.92 * linear
    : 1.055 * Math.pow(Math.max(linear, 0), 1 / 2.4) - 0.055;
}

function clampChannel(value: number): number {
  return Math.round(Math.min(1, Math.max(0, value)) * 255);
}

function rgbToHex(r: number, g: number, b: number): string {
  const hex = (n: number) =>
    Math.round(Math.min(255, Math.max(0, n)))
      .toString(16)
      .padStart(2, "0");
  return `#${hex(r)}${hex(g)}${hex(b)}`;
}

/**
 * Relative luminance of a `#rrggbb` colour, per WCAG.
 */
function luminance(hex: string): number {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return 0;
  const int = parseInt(m[1], 16);
  const channels = [(int >> 16) & 255, (int >> 8) & 255, int & 255].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}
