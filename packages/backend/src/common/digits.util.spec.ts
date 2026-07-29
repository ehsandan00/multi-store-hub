import { describe, it, expect } from '@jest/globals';
import { normalizeDigitsToLatin, normalizeSkuCode } from './digits.util';

describe('normalizeDigitsToLatin', () => {
  it('converts Persian digits to Latin', () => {
    expect(normalizeDigitsToLatin('۴۳۷۳۷')).toBe('43737');
  });

  it('converts Arabic-Indic digits to Latin', () => {
    expect(normalizeDigitsToLatin('٤٣٧٣٧')).toBe('43737');
  });

  it('leaves Latin digits and letters unchanged', () => {
    expect(normalizeDigitsToLatin('SKU-43737')).toBe('SKU-43737');
  });
});

describe('normalizeSkuCode', () => {
  it('trims and normalizes digits', () => {
    expect(normalizeSkuCode('  ۴۳۷۳۷  ')).toBe('43737');
  });

  it('returns empty string for nullish input', () => {
    expect(normalizeSkuCode(null)).toBe('');
    expect(normalizeSkuCode(undefined)).toBe('');
  });
});
