#!/bin/bash

echo "Deploying to Firebase..."

# 部署到 Firebase (包括 functions)
firebase deploy

echo ""
echo "Firebase deployment complete!"
echo ""
echo "Updating Cloud Run settings (timeout + env vars)..."

# 从 .env.local 读取 API keys
ANTHROPIC_KEY=$(grep "^ANTHROPIC_API_KEY=" .env.local | cut -d'=' -f2)
GOOGLE_KEY=$(grep "^GOOGLE_AI_API_KEY=" .env.local | cut -d'=' -f2)
E2B_KEY=$(grep "^E2B_API_KEY=" .env.local | cut -d'=' -f2)
MORPH_KEY=$(grep "^MORPH_API_KEY=" .env.local | cut -d'=' -f2)

# 更新 Cloud Run 服务的超时时间和环境变量
gcloud run services update ssrstanseagent \
  --region=us-central1 \
  --project=stanseproject \
  --timeout=300 \
  --update-env-vars="ANTHROPIC_API_KEY=${ANTHROPIC_KEY},GOOGLE_AI_API_KEY=${GOOGLE_KEY},E2B_API_KEY=${E2B_KEY},MORPH_API_KEY=${MORPH_KEY}"

echo ""
echo "All done! Cloud Run timeout set to 300s and API keys configured."
