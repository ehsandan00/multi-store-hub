#!/usr/bin/env node
/**
 * Pull all products from a WooCommerce store into the hub database.
 *
 * Run on the VPS:
 *   cd /opt/multi-store-hub/packages/backend
 *   cp /opt/multi-store-hub/.env .env
 *   node ../../scripts/wc-pull-to-hub.mjs --site-url mooyekamand.co
 *
 * Or with explicit API keys:
 *   WC_URL=https://mooyekamand.co WC_KEY=ck_... WC_SECRET=cs_... node ../../scripts/wc-pull-to-hub.mjs
 */
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { createDecipheriv } from 'node:crypto';
import { readFileSync, existsSync } from 'node:fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, '..');
const require = createRequire(pathToFileURL(path.join(root, 'packages/backend/package.json')));
const { PrismaClient, ProductType, Prisma } = require('@prisma/client');

// ─── env ───────────────────────────────────────────────────────────────────
function loadEnvFile() {
  const candidates = [
    path.join(process.cwd(), '.env'),
    path.join(root, '.env'),
    path.join(root, 'packages/backend/.env'),
  ];
  for (const p of candidates) {
    if (!existsSync(p)) continue;
    for (const line of readFileSync(p, 'utf8').split('\n')) {
      const m = line.match(/^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/);
      if (!m) continue;
      const [, key, raw] = m;
      if (process.env[key] == null) {
        process.env[key] = raw.replace(/^["']|["']$/g, '');
      }
    }
    break;
  }
}
loadEnvFile();

const prisma = new PrismaClient();

// ─── crypto (same format as packages/backend/src/config/crypto.util.ts) ─────
function decrypt(payload) {
  const raw = process.env.ENCRYPTION_KEY;
  if (!raw || !/^[0-9a-fA-F]{64}$/.test(raw)) {
    throw new Error('ENCRYPTION_KEY missing in .env (64 hex chars)');
  }
  const key = Buffer.from(raw, 'hex');
  const buf = Buffer.from(payload, 'base64');
  const iv = buf.subarray(0, 12);
  const tag = buf.subarray(buf.length - 16);
  const ct = buf.subarray(12, buf.length - 16);
  const decipher = createDecipheriv('aes-256-gcm', key, iv);
  decipher.setAuthTag(tag);
  return Buffer.concat([decipher.update(ct), decipher.final()]).toString('utf8');
}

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

function skuOf(item) {
  const raw = normalizeDigits(item.sku);
  if (raw) return raw;
  return `wc-${item.id}`;
}

function mapStock(item) {
  const status = String(item.stock_status ?? '').toLowerCase();
  if (item.manage_stock && item.stock_quantity != null) {
    return Math.max(0, Number(item.stock_quantity) || 0);
  }
  if (status === 'outofstock') return 0;
  if (status === 'instock' || status === 'onbackorder') return 1;
  return 0;
}

function mapPrice(item) {
  const p = item.regular_price ?? item.price ?? '0';
  const n = Number(String(p).replace(/,/g, ''));
  return Number.isFinite(n) ? n : 0;
}

function mapCategory(item) {
  const cats = item.categories ?? [];
  if (!cats.length) return null;
  return cats.map((c) => c.name).filter(Boolean).join(' > ');
}

function mapImage(item) {
  const img = item.images?.[0]?.src;
  return img && typeof img === 'string' ? img.trim() : null;
}

function variationAttrs(item) {
  const attrs = item.attributes ?? [];
  if (!attrs.length) return null;
  const out = {};
  for (const a of attrs) {
    if (a.name && a.option) out[a.name] = a.option;
  }
  return Object.keys(out).length ? out : null;
}

function wcType(item) {
  const t = String(item.type ?? 'simple').toLowerCase();
  if (t === 'variable') return ProductType.VARIABLE;
  if (t === 'variation') return ProductType.VARIATION;
  return ProductType.SIMPLE;
}

// ─── WooCommerce REST ──────────────────────────────────────────────────────
async function wcFetch(baseUrl, key, secret, apiPath, params = {}) {
  const url = new URL(`${baseUrl.replace(/\/$/, '')}/wp-json/wc/v3${apiPath}`);
  for (const [k, v] of Object.entries(params)) {
    if (v != null) url.searchParams.set(k, String(v));
  }
  const auth = Buffer.from(`${key}:${secret}`).toString('base64');
  const res = await fetch(url, {
    headers: { Authorization: `Basic ${auth}`, Accept: 'application/json' },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`WC ${res.status} ${apiPath}: ${text.slice(0, 300)}`);
  }
  return res.json();
}

async function listPaginated(baseUrl, key, secret, apiPath, params = {}) {
  const all = [];
  let page = 1;
  while (true) {
    const batch = await wcFetch(baseUrl, key, secret, apiPath, {
      ...params,
      per_page: 100,
      page,
      orderby: 'id',
      order: 'asc',
    });
    if (!Array.isArray(batch)) throw new Error(`Expected array from ${apiPath}`);
    all.push(...batch);
    process.stdout.write(`\r  fetched ${all.length} from ${apiPath} (page ${page})   `);
    if (batch.length < 100) break;
    page++;
  }
  process.stdout.write('\n');
  return all;
}

async function resolveCredentials(opts) {
  if (process.env.WC_KEY && process.env.WC_SECRET) {
    const baseUrl = process.env.WC_URL ?? opts.siteUrl ?? 'https://mooyekamand.co';
    return { baseUrl: baseUrl.replace(/\/$/, ''), key: process.env.WC_KEY, secret: process.env.WC_SECRET };
  }

  const needle = (opts.siteUrl ?? 'mooyekamand.co').replace(/^https?:\/\//, '').replace(/\/$/, '');
  const site = await prisma.siteConfig.findFirst({
    where: {
      OR: [{ baseUrl: { contains: needle, mode: 'insensitive' } }, { name: { contains: needle, mode: 'insensitive' } }],
      isActive: true,
    },
  });
  if (!site) {
    throw new Error(
      `No SiteConfig for "${needle}". Add the site in hub admin, or set WC_URL + WC_KEY + WC_SECRET env vars.`,
    );
  }
  return {
    site,
    baseUrl: site.baseUrl.replace(/\/$/, ''),
    key: decrypt(site.consumerKeyEncrypted),
    secret: decrypt(site.consumerSecretEncrypted),
  };
}

async function buildCatalog(baseUrl, key, secret) {
  console.log('Fetching WooCommerce products…');
  const products = await listPaginated(baseUrl, key, secret, '/products', {
    status: 'any',
    context: 'edit',
  });

  const rows = [];
  for (const p of products) {
    const parentSku = skuOf(p);
    const type = wcType(p);
    rows.push({
      wcId: p.id,
      sku: parentSku,
      name: String(p.name ?? '').trim(),
      basePrice: mapPrice(p),
      totalStock: type === ProductType.VARIABLE ? 0 : mapStock(p),
      productType: type,
      parentSku: null,
      variationAttributes: null,
      barcode: skuOf(p),
      imageUrl: mapImage(p),
      description: p.description || p.short_description || null,
      category: mapCategory(p),
      stockStatus: p.stock_status ?? null,
    });

    if (type === ProductType.VARIABLE) {
      const variations = await listPaginated(baseUrl, key, secret, `/products/${p.id}/variations`, {
        status: 'any',
      });
      for (const v of variations) {
        rows.push({
          wcId: v.id,
          wcParentId: p.id,
          sku: skuOf(v),
          name: String(v.name ?? p.name ?? '').trim(),
          basePrice: mapPrice(v),
          totalStock: mapStock(v),
          productType: ProductType.VARIATION,
          parentSku,
          variationAttributes: variationAttrs(v),
          barcode: skuOf(v),
          imageUrl: mapImage(v) ?? mapImage(p),
          description: null,
          category: mapCategory(p),
          stockStatus: v.stock_status ?? null,
        });
      }
    }
  }
  return rows;
}

async function importRows(rows, siteId) {
  const skuToId = new Map(
    (await prisma.product.findMany({ select: { id: true, skuMaster: true } })).map((p) => [
      p.skuMaster,
      p.id,
    ]),
  );

  let created = 0;
  let updated = 0;
  let mappings = 0;
  let skipped = 0;

  for (const r of rows) {
    if (r.productType === ProductType.VARIATION) continue;
    const data = {
      name: r.name,
      basePrice: new Prisma.Decimal(r.basePrice),
      totalStock: r.totalStock,
      productType: r.productType,
      barcode: r.barcode,
      imageUrl: r.imageUrl,
      description: r.description,
      category: r.category,
      lowStockThreshold: 0,
    };
    let productId = skuToId.get(r.sku);
    if (productId) {
      await prisma.product.update({ where: { id: productId }, data });
      updated++;
    } else {
      const p = await prisma.product.create({ data: { skuMaster: r.sku, ...data } });
      productId = p.id;
      skuToId.set(r.sku, productId);
      created++;
    }
    if (siteId) {
      await prisma.siteProductMapping.upsert({
        where: { productId_siteId: { productId, siteId } },
        create: {
          productId,
          siteId,
          siteSku: r.sku,
          siteProductId: String(r.wcId),
          siteSpecificTitle: r.name,
          matchStatus: 'APPROVED',
        },
        update: {
          siteSku: r.sku,
          siteProductId: String(r.wcId),
          siteSpecificTitle: r.name,
          matchStatus: 'APPROVED',
        },
      });
      mappings++;
    }
  }

  for (const r of rows) {
    if (r.productType !== ProductType.VARIATION) continue;
    const parentId = skuToId.get(r.parentSku);
    if (!parentId) {
      console.warn(`Skip variation ${r.sku}: parent ${r.parentSku} missing`);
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
      imageUrl: r.imageUrl,
      description: r.description,
      category: r.category,
      lowStockThreshold: 0,
    };
    let productId = skuToId.get(r.sku);
    if (productId) {
      await prisma.product.update({ where: { id: productId }, data });
      updated++;
    } else {
      const p = await prisma.product.create({ data: { skuMaster: r.sku, ...data } });
      productId = p.id;
      skuToId.set(r.sku, productId);
      created++;
    }
    if (siteId) {
      await prisma.siteProductMapping.upsert({
        where: { productId_siteId: { productId, siteId } },
        create: {
          productId,
          siteId,
          siteSku: r.sku,
          siteProductId: String(r.wcId),
          siteSpecificTitle: r.name,
          matchStatus: 'APPROVED',
        },
        update: {
          siteSku: r.sku,
          siteProductId: String(r.wcId),
          siteSpecificTitle: r.name,
          matchStatus: 'APPROVED',
        },
      });
      mappings++;
    }
  }

  return { created, updated, mappings, skipped };
}

async function main() {
  const siteUrlArg = process.argv.find((a) => a.startsWith('--site-url='))?.split('=')[1]
    ?? (process.argv.includes('--site-url') ? process.argv[process.argv.indexOf('--site-url') + 1] : null);

  const creds = await resolveCredentials({ siteUrl: siteUrlArg });
  const siteId = creds.site?.id ?? null;
  const siteName = creds.site?.name ?? creds.baseUrl;

  console.log(`Source: ${creds.baseUrl}`);
  if (siteId) console.log(`Hub site: ${siteName} (${siteId})`);

  const before = await prisma.product.count();
  console.log(`Hub products before: ${before}`);

  const rows = await buildCatalog(creds.baseUrl, creds.key, creds.secret);
  console.log(`Catalog rows to import: ${rows.length}`);

  const instock = rows.filter((r) => r.totalStock > 0).length;
  const outstock = rows.filter((r) => r.totalStock === 0).length;
  console.log(`Stock mapping: ${instock} in-stock (qty>0), ${outstock} out-of-stock (qty=0)`);

  const stats = await importRows(rows, siteId);
  const after = await prisma.product.count();

  console.log('\nImport complete:');
  console.log(`  created=${stats.created} updated=${stats.updated} mappings=${stats.mappings} skipped=${stats.skipped}`);
  console.log(`  hub products after: ${after}`);
}

main()
  .catch((err) => {
    console.error(err);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
