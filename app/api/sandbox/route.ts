import { StanseAgentSchema } from '@/lib/schema'
import { ExecutionResultInterpreter, ExecutionResultWeb } from '@/lib/types'
import { Sandbox } from '@e2b/code-interpreter'

const sandboxTimeout = 10 * 60 * 1000 // 10 minute in ms

export const maxDuration = 60

// Environment variables to pass to sandbox
const SANDBOX_ENV_VARS: Record<string, string> = {
  FIREBASE_SERVICE_ACCOUNT_JSON: process.env.FIREBASE_SERVICE_ACCOUNT_JSON || '',
}

export async function POST(req: Request) {
  const {
    stanseAgent,
    userID,
    teamID,
    accessToken,
  }: {
    stanseAgent: StanseAgentSchema
    userID: string | undefined
    teamID: string | undefined
    accessToken: string | undefined
  } = await req.json()
  console.log('stanseAgent', stanseAgent)
  console.log('userID', userID)
  // console.log('apiKey', apiKey)

  // Create an interpreter or a sandbox
  const sbx = await Sandbox.create(stanseAgent.template, {
    metadata: {
      template: stanseAgent.template,
      userID: userID ?? '',
      teamID: teamID ?? '',
    },
    timeoutMs: sandboxTimeout,
    envs: SANDBOX_ENV_VARS, // Pass environment variables to sandbox
    ...(teamID && accessToken
      ? {
          headers: {
            'X-Supabase-Team': teamID,
            'X-Supabase-Token': accessToken,
          },
        }
      : {}),
  })

  // Set environment variables in the sandbox
  if (process.env.FIREBASE_SERVICE_ACCOUNT_JSON) {
    // Write Firebase credentials to a file in the sandbox that can be read by the app
    await sbx.files.write('/home/user/.firebase_credentials.json', process.env.FIREBASE_SERVICE_ACCOUNT_JSON)
    // Also export as environment variable for processes
    await sbx.commands.run(`echo 'export FIREBASE_SERVICE_ACCOUNT_JSON=\$(cat /home/user/.firebase_credentials.json)' >> /home/user/.bashrc`)
    console.log(`Firebase credentials configured in sandbox ${sbx.sandboxId}`)
  }

  // Install packages
  if (stanseAgent.has_additional_dependencies) {
    await sbx.commands.run(stanseAgent.install_dependencies_command)
    console.log(
      `Installed dependencies: ${stanseAgent.additional_dependencies.join(', ')} in sandbox ${sbx.sandboxId}`,
    )
  }

  // Copy code to fs
  if (stanseAgent.code && Array.isArray(stanseAgent.code)) {
    stanseAgent.code.forEach(async (file) => {
      await sbx.files.write(file.file_path, file.file_content)
      console.log(`Copied file to ${file.file_path} in ${sbx.sandboxId}`)
    })
  } else {
    await sbx.files.write(stanseAgent.file_path, stanseAgent.code)
    console.log(`Copied file to ${stanseAgent.file_path} in ${sbx.sandboxId}`)
  }

  // Execute code or return a URL to the running sandbox
  if (stanseAgent.template === 'code-interpreter-v1') {
    const { logs, error, results } = await sbx.runCode(stanseAgent.code || '')

    return new Response(
      JSON.stringify({
        sbxId: sbx?.sandboxId,
        template: stanseAgent.template,
        stdout: logs.stdout,
        stderr: logs.stderr,
        runtimeError: error,
        cellResults: results,
      } as ExecutionResultInterpreter),
    )
  }

  return new Response(
    JSON.stringify({
      sbxId: sbx?.sandboxId,
      template: stanseAgent.template,
      url: `https://${sbx?.getHost(stanseAgent.port || 80)}`,
    } as ExecutionResultWeb),
  )
}
