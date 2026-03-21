#!/bin/bash
set -e

# StanseAgent Deploy Script
#
# Why two steps?
# Firebase's Next.js frameworksBackend mode builds the app and deploys the
# Cloud Run function, but hosting finalize always fails with:
#   "Failed to replace Run service"
# So we:
#   1. Use frameworksBackend config → `firebase deploy` (function succeeds, hosting fails — expected)
#   2. Switch to manual rewrite config → `firebase deploy --only hosting` (bypasses the bug)

REWRITE_CONFIG='{
  "hosting": [
    {
      "target": "stanseagent",
      "public": ".firebase/stanseagent/hosting",
      "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
      "rewrites": [{ "source": "**", "run": { "serviceId": "ssrstanseagent", "region": "us-central1" } }]
    },
    {
      "target": "stanseproject",
      "public": "public-redirect",
      "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
      "redirects": [{ "source": "**", "destination": "https://stanseagent.web.app", "type": 301 }]
    }
  ]
}'

FRAMEWORKS_CONFIG='{
  "hosting": [
    {
      "target": "stanseagent",
      "source": ".",
      "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
      "frameworksBackend": { "region": "us-central1" }
    },
    {
      "target": "stanseproject",
      "public": "public-redirect",
      "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
      "redirects": [{ "source": "**", "destination": "https://stanseagent.web.app", "type": 301 }]
    }
  ]
}'

# Always restore rewrite config on exit (the config we want in the repo)
restore_config() {
  echo "$REWRITE_CONFIG" > firebase.json
}
trap restore_config EXIT

echo "=== Step 1: Build & deploy Cloud Run function ==="
echo "$FRAMEWORKS_CONFIG" > firebase.json

# Full deploy: function will succeed, hosting finalize will fail (expected)
firebase deploy || true

echo ""
echo "Function deployed!"

echo ""
echo "=== Step 2: Deploy hosting with Cloud Run rewrite ==="
echo "$REWRITE_CONFIG" > firebase.json

firebase deploy --only hosting

echo ""
echo "=== All done! ==="
echo "  stanseagent.web.app"
echo "  stanseproject.web.app"
