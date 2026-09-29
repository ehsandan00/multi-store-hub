#!/usr/bin/env bash
# Pull all products from mooyekamand.co into hub + restart API.
# Run on VPS as root:
#   bash /opt/multi-store-hub/scripts/import-from-mooyekamand.sh
set -euo pipefail

APP_DIR=/opt/multi-store-hub
cd "$APP_DIR"

echo "== Pull latest code =="
git pull origin main

echo "== Ensure backend env =="
cp "$APP_DIR/.env" "$APP_DIR/packages/backend/.env"

echo "== Start/rebuild API if needed =="
cd "$APP_DIR/packages/backend"
pnpm exec prisma generate
cd "$APP_DIR"
if ! pm2 describe msh-api >/dev/null 2>&1; then
  pnpm build
  cd packages/admin && VITE_API_URL=/api pnpm build && cd "$APP_DIR"
  cd packages/backend
  pm2 start dist/main.js --name msh-api
  pm2 save
else
  pm2 restart msh-api --update-env || true
fi

echo "== Import products from mooyekamand.co =="
cd "$APP_DIR/packages/backend"
node "$APP_DIR/scripts/wc-pull-to-hub.mjs" --site-url mooyekamand.co

echo "== Reload nginx =="
nginx -t && systemctl reload nginx

echo ""
echo "DONE. Check https://kamandhub.ir/products"
sudo -u postgres psql -d multi_store_hub -tAc 'SELECT COUNT(*) FROM "Product";'
