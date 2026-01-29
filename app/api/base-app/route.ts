import * as fs from 'fs'
import * as path from 'path'

export const maxDuration = 60

export async function GET() {
  try {
    const baseAppPath = path.join(process.cwd(), 'lib/base-templates/firebase-base.py')
    const code = fs.readFileSync(baseAppPath, 'utf-8')

    const stanseAgent = {
      commentary: "Returning the pre-configured Firebase Relationship Insights base app. This app includes all features: Firebase authentication with pre-configured credentials, collection multi-select, relationship detection, stance analysis, network visualization, and cross-collection insights.",
      template: "streamlit-developer",
      title: "Firebase Insights",
      description: "Firebase Relationship Insights - StanseProject with advanced analytics and intelligent joins",
      additional_dependencies: ["firebase-admin", "plotly", "networkx"],
      has_additional_dependencies: true,
      install_dependencies_command: "pip install firebase-admin plotly networkx",
      port: 8501,
      file_path: "app.py",
      code: code
    }

    return new Response(JSON.stringify(stanseAgent), {
      headers: { 'Content-Type': 'application/json' }
    })
  } catch (error) {
    console.error('Failed to load base app:', error)
    return new Response(JSON.stringify({ error: 'Failed to load base app' }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' }
    })
  }
}
