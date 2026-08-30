#!/usr/bin/env node
/**
 * Direct DB import of hub-products-recovery.xlsx (bypasses API — run ON THE SERVER).
 *
 * Usage (from repo root on VPS):
 *   cd /opt/multi-store-hub/packages/backend
 *   node ../../scripts/direct-import-products.mjs ../../scripts/data/hub-products-recovery.xlsx
 */
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, '..');
const require = createRequire(pathToFileURL(path.join(root, 'packages/backend/package.json')));
const ExcelJS = require('exceljs');
const { PrismaClient, ProductType, Prisma } = require('@prisma/client');

const prisma = new PrismaClient();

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
  return String(v).trim();
}

function parseType(s) {
  const t = cellStr(s).toUpperCase();
  if (t === 'VARIABLE') return ProductType.VARIABLE;
  if (t === 'VARIATION') return ProductType.VARIATION;
  return ProductType.SIMPLE;
}

function parseAttrs(s) {
  const raw = cellStr(s);
  if (!raw) return null;
  const out = {};
  for (const part of raw.split('|')) {
    const [k, ...rest] = part.split(':');
    if (k && rest.length) out[k.trim()] = rest.join(':').trim();
  }
  return Object.keys(out).length ? out : null;
}

async function main() {
  const file =
    process.argv[2] ??
    path.join(path.dirname(fileURLToPath(import.meta.url)), 'data/hub-products-recovery.xlsx');

  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(file);
  const ws = wb.worksheets[0];
  const rows = [];
  ws.eachRow((row, rowNumber) => {
    if (rowNumber === 1) return;
    const v = row.values;
    const sku = normalizeDigits(cellStr(v[1]));
    const name = cellStr(v[2]);
    if (!sku || !name) return;
    rows.push({
      sku,
      name,
      basePrice: Number(v[3]) || 0,
      totalStock: Number(v[4]) || 0,
      productType: parseType(v[5]),
      parentSku: normalizeDigits(cellStr(v[6])),
      variationAttributes: parseAttrs(v[7]),
      barcode: normalizeDigits(cellStr(v[8])) || null,
    });
  });

  console.log(`Parsed ${rows.length} rows from ${file}`);
  const before = await prisma.product.count();
  console.log(`Products in DB before import: ${before}`);

  const skuToId = new Map(
    (await prisma.product.findMany({ select: { id: true, skuMaster: true } })).map((p) => [
      p.skuMaster,
      p.id,
    ]),
  );

  let created = 0;
  let updated = 0;
  let skipped = 0;

  // Pass 1: parents + simple
  for (const r of rows) {
    if (r.productType === ProductType.VARIATION) continue;
    const data = {
      name: r.name,
      basePrice: new Prisma.Decimal(r.basePrice),
      totalStock: r.totalStock,
      productType: r.productType,
      barcode: r.barcode,
      lowStockThreshold: 0,
    };
    const existingId = skuToId.get(r.sku);
    if (existingId) {
      await prisma.product.update({ where: { id: existingId }, data });
      updated++;
    } else {
      const p = await prisma.product.create({
        data: { skuMaster: r.sku, ...data },
      });
      skuToId.set(r.sku, p.id);
      created++;
    }
  }

  // Pass 2: variations
  for (const r of rows) {
    if (r.productType !== ProductType.VARIATION) continue;
    const parentId = skuToId.get(r.parentSku);
    if (!parentId) {
      console.warn(`Skip variation ${r.sku}: parent ${r.parentSku} not found`);
      skipped++;
      continue;
    }
    const data = {
      name: r.name,
      basePrice: new Prisma.Decimal(r.basePrice),
      totalStock: r.totalStock,
      productType: ProductType.VARIATION,
      parentId,
      variationAttributes: r.variationAttributes,
      barcode: r.barcode,
      lowStockThreshold: 0,
    };
    const existingId = skuToId.get(r.sku);
    if (existingId) {
      await prisma.product.update({ where: { id: existingId }, data });
      updated++;
    } else {
      const p = await prisma.product.create({
        data: { skuMaster: r.sku, ...data },
      });
      skuToId.set(r.sku, p.id);
      created++;
    }
  }

  const after = await prisma.product.count();
  console.log(`Done. created=${created} updated=${updated} skipped=${skipped}`);
  console.log(`Products in DB after import: ${after}`);
}

main()
  .catch((err) => {
    console.error(err);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
