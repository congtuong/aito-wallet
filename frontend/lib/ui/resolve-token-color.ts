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

  const oklch = /^oklch\(\s*([0-9.]+%?)\s+([0-9.]+%?)\s+([0-9.]+%?)(?:\s*\/\s*[0-9.]+%?)?\s*\)$/i.exec(value);
  if (oklch) {
    const lightness = parsePercentOrNumber(oklch[1]);
    const chroma = parsePercentOrNumber(oklch[2]);
    const hue = Number(oklch[3]);
    if (Number.isFinite(lightness) && Number.isFinite(chroma) && Number.isFinite(hue)) {
      const [r, g, b] = oklchToRgb(lightness, chroma, hue);
      return rgbToHex(r, g, b);
    }
  }

  const oklab = /^oklab\(\s*([0-9.]+%?)\s+(-?[0-9.]+%?)\s+(-?[0-9.]+%?)(?:\s*\/\s*[0-9.]+%?)?\s*\)$/i.exec(value);
  if (oklab) {
    const lightness = parsePercentOrNumber(oklab[1]);
    const a = Number(oklab[2]);
    const b = Number(oklab[3]);
    if (Number.isFinite(lightness) && Number.isFinite(a) && Number.isFinite(b)) {
      const [r, g, bl] = oklabToRgb(lightness, a, b);
      return rgbToHex(r, g, bl);
    }
  }

  // Chrome serialises computed colours from `oklch()` tokens as `lab()`, so
  // this branch is the one that actually runs on the dashboard charts.
  const lab = /^lab\(\s*([0-9.]+%?)\s+(-?[0-9.]+%?)\s+(-?[0-9.]+%?)(?:\s*\/\s*[0-9.]+%?)?\s*\)$/i.exec(value);
  if (lab) {
    // `lab()` lightness is 0..100; a percentage maps 100% → 100.
    const lightness = Number(lab[1].replace("%", ""));
    const a = Number(lab[2]);
    const b = Number(lab[3]);
    if (Number.isFinite(lightness) && Number.isFinite(a) && Number.isFinite(b)) {
      const [r, g, bl] = labToRgb(lightness, a, b);
      return rgbToHex(r, g, bl);
    }
  }

  const lch = /^lch\(\s*([0-9.]+%?)\s+([0-9.]+)\s+([0-9.]+)(?:\s*\/\s*[0-9.]+%?)?\s*\)$/i.exec(value);
  if (lch) {
    const lightness = Number(lch[1].replace("%", ""));
    const chroma = Number(lch[2]);
    const hue = Number(lch[3]);
    if (Number.isFinite(lightness) && Number.isFinite(chroma) && Number.isFinite(hue)) {
      const hRad = (hue * Math.PI) / 180;
      const [r, g, bl] = labToRgb(lightness, chroma * Math.cos(hRad), chroma * Math.sin(hRad));
      return rgbToHex(r, g, bl);
    }
  }

  const srgb = /^color\(srgb\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)(?:\s*\/\s*[0-9.]+)?\s*\)$/i.exec(value);
  if (srgb) {
    const channels = [srgb[1], srgb[2], srgb[3]].map(Number);
    if (channels.every((n) => Number.isFinite(n))) {
      return rgbToHex(...(channels.map((c) => c * 255) as [number, number, number]));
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
  return oklabToRgb(lightness, chroma * Math.cos(hRad), chroma * Math.sin(hRad));
}

/** OKLab → linear sRGB → sRGB, each channel in 0..255. */
function oklabToRgb(lightness: number, a: number, b: number): [number, number, number] {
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

/**
 * CIELAB (D50, as CSS `lab()` is defined) → XYZ D50 → XYZ D65 → linear sRGB
 * → sRGB, each channel in 0..255.
 */
function labToRgb(lightness: number, a: number, b: number): [number, number, number] {
  // CSS `lab()` L is 0..100; the maths below works in that range.
  const fy = (lightness + 16) / 116;
  const fx = fy + a / 500;
  const fz = fy - b / 200;

  const kappa = 24389 / 27;
  const epsilon = 216 / 24389;
  const inverse = (t: number) => (t * t * t > epsilon ? t * t * t : (116 * t - 16) / kappa);

  // D50 reference white.
  const x50 = 0.96422 * inverse(fx);
  const y50 = 1 * inverse(fy);
  const z50 = 0.82521 * inverse(fz);

  // Bradford chromatic adaptation D50 → D65.
  const x = 0.9555766 * x50 - 0.0230393 * y50 + 0.0631636 * z50;
  const y = -0.0282895 * x50 + 1.0099416 * y50 + 0.0210077 * z50;
  const z = 0.0122982 * x50 - 0.020483 * y50 + 1.3299098 * z50;

  const linearR = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z;
  const linearG = -0.969266 * x + 1.8760108 * y + 0.041556 * z;
  const linearB = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z;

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
