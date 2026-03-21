import { handleAPIError, createRateLimitResponse } from '@/lib/api-errors'
import { Duration } from '@/lib/duration'
import { getModelClient, LLMModel, LLMModelConfig } from '@/lib/models'
import { toPrompt } from '@/lib/prompt'
import ratelimit from '@/lib/ratelimit'
import { stanseAgentSchema as schema } from '@/lib/schema'
import { Templates } from '@/lib/templates'
import { streamObject, LanguageModel, CoreMessage } from 'ai'
import * as fs from 'fs'
import * as path from 'path'

export const maxDuration = 300

// Base app templates - preloaded code that can be returned directly
const BASE_APP_KEYWORDS = ['base app', 'base template', 'firebase base', 'same app', '一样的app', '基础模板', '同样的']

function getBaseAppCode(): string {
  try {
    const baseAppPath = path.join(process.cwd(), 'lib/base-templates/firebase-base.py')
    return fs.readFileSync(baseAppPath, 'utf-8')
  } catch {
    return ''
  }
}

function isBaseAppRequest(messages: CoreMessage[]): boolean {
  const lastMessage = messages[messages.length - 1]
  if (lastMessage && lastMessage.role === 'user') {
    const content = typeof lastMessage.content === 'string'
      ? lastMessage.content.toLowerCase()
      : ''
    return BASE_APP_KEYWORDS.some(keyword => content.includes(keyword.toLowerCase()))
  }
  return false
}

function getBaseAppResponse(): string {
  const code = getBaseAppCode()
  if (!code) return ''

  // Return as JSON format matching stanseAgentSchema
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

  return JSON.stringify(stanseAgent)
}

const rateLimitMaxRequests = process.env.RATE_LIMIT_MAX_REQUESTS
  ? parseInt(process.env.RATE_LIMIT_MAX_REQUESTS)
  : 10
const ratelimitWindow = process.env.RATE_LIMIT_WINDOW
  ? (process.env.RATE_LIMIT_WINDOW as Duration)
  : '1d'

export async function POST(req: Request) {
  const {
    messages,
    userID,
    teamID,
    template,
    model,
    config,
  }: {
    messages: CoreMessage[]
    userID: string | undefined
    teamID: string | undefined
    template: Templates
    model: LLMModel
    config: LLMModelConfig
  } = await req.json()

  const limit = !config.apiKey
    ? await ratelimit(
        req.headers.get('x-forwarded-for'),
        rateLimitMaxRequests,
        ratelimitWindow,
      )
    : false

  if (limit) {
    return createRateLimitResponse(limit)
  }

  console.log('userID', userID)
  console.log('teamID', teamID)
  console.log('model', model)

  // Check if user is requesting the base app - return preloaded code directly
  if (isBaseAppRequest(messages)) {
    console.log('Base app request detected - returning preloaded firebase-base.py')
    const baseAppJson = getBaseAppResponse()
    if (baseAppJson) {
      // Return as a streaming response format that matches what streamObject returns
      const encoder = new TextEncoder()
      const stream = new ReadableStream({
        start(controller) {
          controller.enqueue(encoder.encode(baseAppJson))
          controller.close()
        }
      })
      return new Response(stream, {
        headers: { 'Content-Type': 'text/plain; charset=utf-8' }
      })
    }
  }

  const { model: modelNameString, apiKey: modelApiKey, ...modelParams } = config
  const modelClient = getModelClient(model, config)

  // Standard mode - generate full code
  // For modifications, frontend should use /api/morph-chat with useMorphApply toggle

  // Determine max tokens based on model (Haiku has 8192 limit)
  const isHaikuModel = model.id.includes('haiku')
  const defaultMaxTokens = isHaikuModel ? 8192 : 16000

  try {
    const stream = await streamObject({
      model: modelClient as LanguageModel,
      schema,
      system: toPrompt(template),
      messages,
      maxRetries: 0,
      maxTokens: modelParams.maxTokens || defaultMaxTokens,
      ...modelParams,
    })

    return stream.toTextStreamResponse()
  } catch (error: any) {
    return handleAPIError(error, { hasOwnApiKey: !!config.apiKey })
  }
}
