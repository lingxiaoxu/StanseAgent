import { Sandbox } from '@e2b/code-interpreter'
import * as fs from 'fs'
import * as path from 'path'

const TIMEOUT_MS = 30 * 60 * 1000 // 30 minutes

// Firebase credentials - loaded from environment variable only
// Credentials are written to /home/user/.firebase_credentials.json in sandbox

function loadFirebaseCredentials(): string | null {
  // Load from environment variable (set in .env.local)
  if (process.env.FIREBASE_SERVICE_ACCOUNT_JSON) {
    console.log('📁 Using credentials from environment variable')
    return process.env.FIREBASE_SERVICE_ACCOUNT_JSON
  }

  return null
}

async function deploy() {
  console.log('🚀 Creating E2B sandbox...')

  // Create sandbox with streamlit template
  const sbx = await Sandbox.create('streamlit-developer', {
    timeoutMs: TIMEOUT_MS,
  })

  console.log(`✅ Sandbox created: ${sbx.sandboxId}`)

  // Load and write Firebase credentials
  const firebaseCredentials = loadFirebaseCredentials()
  if (firebaseCredentials) {
    await sbx.files.write('/home/user/.firebase_credentials.json', firebaseCredentials)
    console.log('✅ Firebase credentials configured')
  } else {
    console.log('⚠️ No Firebase credentials found')
  }

  // Read the firebase-base.py file
  const appCode = fs.readFileSync(
    path.join(__dirname, '../lib/base-templates/firebase-base.py'),
    'utf-8'
  )

  // Write the app code
  await sbx.files.write('/home/user/app.py', appCode)
  console.log('✅ App code deployed')

  // Install dependencies
  console.log('📦 Installing dependencies...')
  await sbx.commands.run('pip install firebase-admin plotly networkx')
  console.log('✅ Dependencies installed')

  // Get the URL
  const url = `https://${sbx.getHost(8501)}`

  console.log('\n' + '='.repeat(60))
  console.log('🎉 Deployment complete!')
  console.log(`📱 App URL: ${url}`)
  console.log(`⏱️  Expires in: 30 minutes`)
  console.log(`🆔 Sandbox ID: ${sbx.sandboxId}`)
  console.log('='.repeat(60))

  return { url, sbxId: sbx.sandboxId }
}

deploy().catch(console.error)
