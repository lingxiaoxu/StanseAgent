'use client'

import { StanseAgentInterpreter } from './stanseagent-interpreter'
import { StanseAgentWeb } from './stanseagent-web'
import { getTemplateId } from '@/lib/templates'
import {
  ExecutionResult,
  ExecutionResultInterpreter,
  ExecutionResultWeb,
} from '@/lib/types'

export function StanseAgentPreview({ result }: { result: ExecutionResult }) {
  if (getTemplateId(result.template) === 'code-interpreter-v1') {
    return <StanseAgentInterpreter result={result as ExecutionResultInterpreter} />
  }

  return <StanseAgentWeb result={result as ExecutionResultWeb} />
}
