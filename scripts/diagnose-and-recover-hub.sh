#!/usr/bin/env bash
# Run ON THE VPS as root: bash /opt/multi-store-hub/scripts/diagnose-and-recover-hub.sh
set -euo pipefail

APP_DIR=/opt/multi-store-hub
DB=multi_store_hub

echo "========== 1. Service health =========="
pm2 status || true
systemctl is-active nginx || true
curl -sf -m 5 -o /dev/null -w "local-api:%{http_code}\n" http://127.0.0.1:3001/ || echo "local-api:FAIL"

echo ""
echo "========== 2. Product count =========="
PRODUCT_COUNT=$(sudo -u postgres psql -d "$DB" -tAc 'SELECT COUNT(*) FROM "Product";')
echo "Product count: $PRODUCT_COUNT"

echo ""
echo "========== 3. Recent product audit log =========="
sudo -u postgres psql -d "$DB" -c \
  "SELECT \"createdAt\", action, target FROM \"AuditLog\" WHERE action LIKE '%PRODUCT%' ORDER BY \"createdAt\" DESC LIMIT 20;"

echo ""
echo "========== 4. Recent import jobs =========="
sudo -u postgres psql -d "$DB" -c \
  'SELECT id, status, "fileName", "totalRows", "newCount", "updateCount", "createdAt" FROM "ImportJob" ORDER BY "createdAt" DESC LIMIT 10;'

echo ""
echo "========== 5. Hub photos on disk =========="
PHOTO_COUNT=$(find "$APP_DIR/packages/backend/data/hub-photos" -type f 2>/dev/null | wc -l || echo 0)
echo "Hub photo files: $PHOTO_COUNT"

echo ""
echo "========== 6. Disk space =========="
df -h /

echo ""
echo "========== 7. Postgres backups =========="
ls -la /var/backups/*.gz 2>/dev/null | tail -5 || echo "No /var/backups dumps"
ls -la /root/*.sql 2>/dev/null || echo "No /root/*.sql"

echo ""
echo "========== 8. Fix hung API (restart) =========="
pm2 restart msh-api --update-env || true
sleep 3
curl -sf -m 10 -o /dev/null -w "after-restart-api:%{http_code}\n" http://127.0.0.1:3001/ || echo "after-restart-api:FAIL"

echo ""
echo "========== 9. HTTPS / nginx =========="
nginx -t && systemctl reload nginx || true
certbot certificates 2>/dev/null || echo "certbot not installed or no certs"

echo ""
if [ "${PRODUCT_COUNT:-0}" -lt 10 ]; then
  echo "========== 10. RECOVERY: import catalog =========="
  echo "Product count is low ($PRODUCT_COUNT). Re-importing from catalog…"
  cd "$APP_DIR/packages/backend"
  cp "$APP_DIR/.env" .env 2>/dev/null || true
  node "$APP_DIR/scripts/convert-catalog-to-hub-import.mjs" \
    "$APP_DIR/products_variable_fixed_cleaned.xlsx" \
    "$APP_DIR/scripts/data/hub-products-recovery.xlsx"
  node "$APP_DIR/scripts/direct-import-products.mjs" \
    "$APP_DIR/scripts/data/hub-products-recovery.xlsx"
  NEW_COUNT=$(sudo -u postgres psql -d "$DB" -tAc 'SELECT COUNT(*) FROM "Product";')
  echo "Recovery complete. New product count: $NEW_COUNT"
else
  echo "========== 10. Skip auto-recovery =========="
  echo "Product count looks OK ($PRODUCT_COUNT). No auto-import."
fi

echo ""
echo "DONE. Open https://kamandhub.ir/products and verify."
