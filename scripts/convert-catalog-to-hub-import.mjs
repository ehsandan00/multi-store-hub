#!/usr/bin/env node
/**
 * Convert Persian catalog.xlsx → hub import format (sku_master, name, base_price, …).
 *
 * Usage:
 *   node scripts/convert-catalog-to-hub-import.mjs [input.xlsx] [output.xlsx]
 *
 * Default input: products_variable_fixed_cleaned.xlsx or integrations/.../catalog.xlsx
 */
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, '..');
const require = createRequire(pathToFileURL(path.join(root, 'packages/backend/package.json')));
const ExcelJS = require('exceljs');

function normalizeDigits(input) {
  return String(input ?? '')
    .trim()
    .replace(/[\u06f0-\u06f9\u0660-\u0669]/g, (ch) => {
      const code = ch.charCodeAt(0);
      if (code >= 0x06f0 && code <= 0x06f9) return String.fromCharCode(0x30 + (code - 0x06f0));
      if (code >= 0x0660 && code <= 0x0669) return String.fromCharCode(0x30 + (code - 0x0660));
      return ch;
    });
}

function cellStr(v) {
  if (v == null) return '';
  if (typeof v === 'object' && 'text' in v) return String(v.text).trim();
  if (typeof v === 'object' && 'result' in v) return String(v.result).trim();
  return String(v).trim();
}

function parseNum(v) {
  const s = cellStr(v).replace(/,/g, '');
  if (!s) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

function defaultInput() {
  const candidates = [
    path.join(root, 'products_variable_fixed_cleaned.xlsx'),
    path.join(root, 'integrations/woocommerce-price-sync/data/catalog.xlsx'),
  ];
  for (const p of candidates) return p;
  return candidates[0];
}

async function main() {
  const input = process.argv[2] ?? defaultInput();
  const output =
    process.argv[3] ?? path.join(root, 'scripts/data/hub-products-recovery.xlsx');

  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(input);
  const ws = wb.worksheets[0];
  if (!ws) throw new Error('No worksheet in catalog file');

  const outWb = new ExcelJS.Workbook();
  const out = outWb.addWorksheet('Products');
  out.addRow([
    'sku_master',
    'name',
    'base_price',
    'total_stock',
    'product_type',
    'parent_sku',
    'variation_attributes',
    'barcode',
  ]);

  let count = 0;
  for (let r = 2; r <= ws.rowCount; r++) {
    const row = ws.getRow(r).values;
    const sku = normalizeDigits(cellStr(row[2]));
    const parentRef = normalizeDigits(cellStr(row[3]));
    const name = cellStr(row[4]);
    const varName = cellStr(row[5]);
    const varVal = cellStr(row[6]);
    const stock = parseNum(row[7]) ?? 0;
    const price = parseNum(row[9]);

    if (!sku || !name) continue;

    let productType = 'SIMPLE';
    let parentSku = '';
    let variationAttributes = '';

    if (parentRef && (varName || varVal)) {
      productType = 'VARIATION';
      parentSku = parentRef;
      variationAttributes = varName && varVal ? `${varName}:${varVal}` : varVal || varName;
    } else if (!parentRef && price == null && stock === 0 && !varName && !varVal) {
      productType = 'VARIABLE';
    }

    out.addRow([
      sku,
      name,
      price ?? 0,
      stock,
      productType,
      parentSku,
      variationAttributes,
      sku,
    ]);
    count++;
  }

  await outWb.xlsx.writeFile(output);
  console.log(`Wrote ${count} products → ${output}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
