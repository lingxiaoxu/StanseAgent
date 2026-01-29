import { handleAPIError, createRateLimitResponse } from '@/lib/api-errors'
import { Duration } from '@/lib/duration'
import { getModelClient, LLMModel, LLMModelConfig } from '@/lib/models'
import { applyPatch } from '@/lib/morph'
import ratelimit from '@/lib/ratelimit'
import { StanseAgentSchema, morphEditSchema, MorphEditSchema } from '@/lib/schema'
import { generateObject, LanguageModel, CoreMessage } from 'ai'

export const maxDuration = 300

const rateLimitMaxRequests = process.env.RATE_LIMIT_MAX_REQUESTS
  ? parseInt(process.env.RATE_LIMIT_MAX_REQUESTS)
  : 10
const ratelimitWindow = process.env.RATE_LIMIT_WINDOW
  ? (process.env.RATE_LIMIT_WINDOW as Duration)
  : '1d'

// System prompt is constructed dynamically below using the current file context

export async function POST(req: Request) {
  const {
    messages,
    model,
    config,
    currentStanseAgent,
  }: {
    messages: CoreMessage[]
    model: LLMModel
    config: LLMModelConfig
    currentStanseAgent: StanseAgentSchema
  } = await req.json()

  // Rate limiting (same as chat route)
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

  const { model: modelNameString, apiKey: modelApiKey, ...modelParams } = config
  const modelClient = getModelClient(model, config)

  try {
    const contextualSystemPrompt = `You are modifying Python code. Output JSON with the "edit" field containing the modified code.

FILE: ${currentStanseAgent.file_path}

CURRENT CODE:
\`\`\`
${currentStanseAgent.code}
\`\`\`

OUTPUT JSON FORMAT:
{
  "edit": "<your modified Python code here>",
  "commentary": "what you changed",
  "instruction": "one line summary",
  "new_dependencies": ["new_package"]
}

The "edit" field MUST contain the modified Python code. Use "# ... existing code ..." to mark unchanged sections.`

    const result = await generateObject({
      model: modelClient as LanguageModel,
      system: contextualSystemPrompt,
      messages,
      schema: morphEditSchema,
      maxRetries: 2,
      maxTokens: 16384,
      ...modelParams,
    })

    const editInstructions = result.object

    // Validate edit field exists
    if (!editInstructions.edit) {
      throw new Error('AI did not return the required "edit" field with code changes')
    }

    // Apply edits using Morph
    const morphResult = await applyPatch({
      targetFile: currentStanseAgent.file_path,
      instructions: editInstructions.instruction || 'Apply changes',
      initialCode: currentStanseAgent.code,
      codeEdit: editInstructions.edit,
    })

    // Merge new dependencies with existing ones
    const existingDeps = currentStanseAgent.additional_dependencies || []
    const newDeps = editInstructions.new_dependencies || []
    const mergedDeps = Array.from(new Set([...existingDeps, ...newDeps]))

    // Return updated stanseAgent in standard format
    const updatedStanseAgent: StanseAgentSchema = {
      ...currentStanseAgent,
      code: morphResult.code,
      commentary: editInstructions.commentary || 'Code modified',
      additional_dependencies: mergedDeps,
      has_additional_dependencies: mergedDeps.length > 0,
      install_dependencies_command: mergedDeps.length > 0
        ? `pip install ${mergedDeps.join(' ')}`
        : currentStanseAgent.install_dependencies_command,
    }

    // Create a streaming response that matches the AI SDK format
    const encoder = new TextEncoder()
    const stream = new ReadableStream({
      start(controller) {
        const json = JSON.stringify(updatedStanseAgent)
        controller.enqueue(encoder.encode(json))
        controller.close()
      },
    })

    return new Response(stream, {
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
      },
    })
  } catch (error: any) {
    return handleAPIError(error, { hasOwnApiKey: !!config.apiKey })
  }
}
