/** Persian (۰–۹) and Arabic-Indic (٠–٩) digits → ASCII 0–9. */
export function normalizeDigitsToLatin(input: string): string {
  return input.replace(/[\u06f0-\u06f9\u0660-\u0669]/g, (ch) => {
    const code = ch.charCodeAt(0);
    if (code >= 0x06f0 && code <= 0x06f9) return String.fromCharCode(0x30 + (code - 0x06f0));
    if (code >= 0x0660 && code <= 0x0669) return String.fromCharCode(0x30 + (code - 0x0660));
    return ch;
  });
}

/** Trim + normalize digits for SKU, barcode, and scanner codes. */
export function normalizeSkuCode(input: string | null | undefined): string {
  if (!input) return '';
  return normalizeDigitsToLatin(input.trim());
}
