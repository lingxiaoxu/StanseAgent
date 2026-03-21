#!/bin/bash

echo "=== Step 1: Deploy functions (with frameworksBackend config) ==="

# Temporarily use frameworksBackend config for function build+deploy
cat > firebase.json << 'FUNC_EOF'
{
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
}
FUNC_EOF

firebase deploy --only functions
echo ""
echo "Functions deployed!"

echo ""
echo "=== Step 2: Deploy hosting (with rewrite to Cloud Run) ==="

# Switch to manual rewrite config for hosting
cat > firebase.json << 'HOST_EOF'
{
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
}
HOST_EOF

firebase deploy --only hosting
echo ""
echo "Hosting deployed!"

echo ""
echo "=== All done! ==="
