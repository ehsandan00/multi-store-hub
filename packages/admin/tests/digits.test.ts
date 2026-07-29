import { describe, it, expect } from 'vitest';
import { normalizeDigitsToLatin, normalizeSkuCode } from '../src/lib/digits';

describe('normalizeDigitsToLatin', () => {
  it('converts Persian digits to Latin', () => {
    expect(normalizeDigitsToLatin('۴۳۷۳۷')).toBe('43737');
  });
});

describe('normalizeSkuCode', () => {
  it('trims and normalizes digits', () => {
    expect(normalizeSkuCode('  ۴۳۷۳۷  ')).toBe('43737');
  });
});
