#!/bin/sh
set -e

echo "Starting Next.js entrypoint script..."

# Define placeholders
API_PLACEHOLDER="APP_NEXT_PUBLIC_API_URL_PLACEHOLDER"
AGENTS_PLACEHOLDER="APP_NEXT_PUBLIC_AGENTS_URL_PLACEHOLDER"

# Fallback to empty string if not defined
REAL_API_URL="${NEXT_PUBLIC_API_URL:-}"
REAL_AGENTS_URL="${NEXT_PUBLIC_AGENTS_URL:-}"

echo "Replacing placeholders with actual environment variables..."
echo "  NEXT_PUBLIC_API_URL = '$REAL_API_URL'"
echo "  NEXT_PUBLIC_AGENTS_URL = '$REAL_AGENTS_URL'"

# Find and replace in JS, HTML, and JSON files inside .next and public, plus the main server.js
find /app/.next /app/public /app/server.js -type f \( -name "*.js" -o -name "*.html" -o -name "*.json" -o -name "*.cjs" -o -name "*.mjs" \) 2>/dev/null | while read -r file; do
  # Skip directory checks or files that do not exist
  [ -f "$file" ] || continue

  # Check if the file contains the placeholders to avoid unnecessary writes
  if grep -q "$API_PLACEHOLDER" "$file" || grep -q "$AGENTS_PLACEHOLDER" "$file"; then
    echo "Processing: $file"
    # Use | as delimiter in sed to support URL slashes safely
    sed -i "s|$API_PLACEHOLDER|$REAL_API_URL|g" "$file"
    sed -i "s|$AGENTS_PLACEHOLDER|$REAL_AGENTS_URL|g" "$file"
  fi
done

echo "Placeholder replacement completed."

# Execute the main container command (CMD)
exec "$@"
