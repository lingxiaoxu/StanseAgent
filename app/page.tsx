'use client'

import { ViewType } from '@/components/auth'
import { AuthDialog } from '@/components/auth-dialog'
import { Chat } from '@/components/chat'
import { ChatInput } from '@/components/chat-input'
import { ChatPicker } from '@/components/chat-picker'
import { ChatSettings } from '@/components/chat-settings'
import { NavBar } from '@/components/navbar'
import { Preview } from '@/components/preview'
import { useAuth } from '@/lib/auth'
import { Message, toAISDKMessages, toMessageImage } from '@/lib/messages'
import { LLMModelConfig } from '@/lib/models'
import modelsList from '@/lib/models.json'
import { StanseAgentSchema, stanseAgentSchema as schema } from '@/lib/schema'
import { supabase } from '@/lib/supabase'
import templates from '@/lib/templates'
import { ExecutionResult } from '@/lib/types'
import { DeepPartial } from 'ai'
import { experimental_useObject as useObject } from 'ai/react'
import { usePostHog } from 'posthog-js/react'
import { SetStateAction, useEffect, useState } from 'react'
import { useLocalStorage } from 'usehooks-ts'

export default function Home() {
  const [chatInput, setChatInput] = useLocalStorage('chat', '')
  const [files, setFiles] = useState<File[]>([])
  const [selectedTemplate, setSelectedTemplate] = useState<string>(
    'auto',
  )
  const [languageModel, setLanguageModel] = useLocalStorage<LLMModelConfig>(
    'languageModel',
    {
      model: 'claude-sonnet-4-20250514',
    },
  )

  const posthog = usePostHog()

  const [result, setResult] = useState<ExecutionResult>()
  const [messages, setMessages] = useState<Message[]>([])
  const [stanseAgent, setStanseAgent] = useState<DeepPartial<StanseAgentSchema>>()
  const [currentTab, setCurrentTab] = useState<'code' | 'stanseAgent'>('code')
  const [isPreviewLoading, setIsPreviewLoading] = useState(false)
  const [isAuthDialogOpen, setAuthDialog] = useState(false)
  const [authView, setAuthView] = useState<ViewType>('sign_in')
  const [isRateLimited, setIsRateLimited] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const { session, userTeam } = useAuth(setAuthDialog, setAuthView)
  const [useMorphApply, setUseMorphApply] = useLocalStorage(
    'useMorphApply',
    process.env.NEXT_PUBLIC_USE_MORPH_APPLY === 'true',
  )

  const filteredModels = modelsList.models.filter((model) => {
    if (process.env.NEXT_PUBLIC_HIDE_LOCAL_MODELS) {
      return model.providerId !== 'ollama'
    }
    return true
  })

  const defaultModel = filteredModels.find(
    (model) => model.id === 'claude-sonnet-4-20250514',
  ) || filteredModels[0]

  const currentModel = filteredModels.find(
    (model) => model.id === languageModel.model,
  ) || defaultModel

  // Update localStorage if stored model no longer exists
  useEffect(() => {
    if (languageModel.model && !filteredModels.find((m) => m.id === languageModel.model)) {
      setLanguageModel({ ...languageModel, model: defaultModel.id })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [languageModel.model])
  const currentTemplate =
    selectedTemplate === 'auto'
      ? templates
      : { [selectedTemplate]: templates[selectedTemplate] }
  const lastMessage = messages[messages.length - 1]

  // Determine which API to use based on morph toggle and existing stanseAgent
  const shouldUseMorph =
    useMorphApply && stanseAgent && stanseAgent.code && stanseAgent.file_path
  const apiEndpoint = shouldUseMorph ? '/api/morph-chat' : '/api/chat'

  const { object, submit, isLoading, stop, error } = useObject({
    api: apiEndpoint,
    schema,
    onError: (error) => {
      console.error('Error submitting request:', error)
      if (error.message.includes('limit')) {
        setIsRateLimited(true)
      }

      setErrorMessage(error.message)
    },
    onFinish: async ({ object: generatedAgent, error }) => {
      console.log('onFinish called', { generatedAgent, error })
      if (error) {
        console.error('onFinish error:', error)
        return
      }
      if (!generatedAgent) {
        console.error('onFinish: generatedAgent is null/undefined')
        return
      }

      // Skip sandbox for chat-only responses (no code to run)
      if (generatedAgent.template === 'chat-response') {
        console.log('Chat response - skipping sandbox')
        return
      }

      // send it to /api/sandbox
      console.log('generatedAgent', generatedAgent)
      setIsPreviewLoading(true)
      posthog.capture('stanseAgent_generated', {
        template: generatedAgent?.template,
      })

      const response = await fetch('/api/sandbox', {
        method: 'POST',
        body: JSON.stringify({
          stanseAgent: generatedAgent,
          userID: session?.user?.id,
          teamID: userTeam?.id,
          accessToken: session?.access_token,
        }),
      })

      const result = await response.json()
      console.log('result', result)
      posthog.capture('sandbox_created', { url: result.url })

      setResult(result)
      setCurrentPreview({ stanseAgent: generatedAgent, result })
      setMessage({ result })
      setCurrentTab('stanseAgent')
      setIsPreviewLoading(false)
    },
  })

  useEffect(() => {
    if (object) {
      setStanseAgent(object)
      const content: Message['content'] = [
        { type: 'text', text: object.commentary || '' },
        { type: 'code', text: object.code || '' },
      ]

      if (!lastMessage || lastMessage.role !== 'assistant') {
        addMessage({
          role: 'assistant',
          content,
          object,
        })
      }

      if (lastMessage && lastMessage.role === 'assistant') {
        setMessage({
          content,
          object,
        })
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [object])

  useEffect(() => {
    if (error) stop()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [error])

  function setMessage(message: Partial<Message>, index?: number) {
    setMessages((previousMessages) => {
      const updatedMessages = [...previousMessages]
      updatedMessages[index ?? previousMessages.length - 1] = {
        ...previousMessages[index ?? previousMessages.length - 1],
        ...message,
      }

      return updatedMessages
    })
  }

  // Base app keywords for direct template loading
  const BASE_APP_KEYWORDS = ['base app', 'base template', 'firebase base', '一样的app', '基础模板', '同样的']

  function isBaseAppRequest(text: string): boolean {
    return BASE_APP_KEYWORDS.some(keyword => text.toLowerCase().includes(keyword.toLowerCase()))
  }

  async function handleSubmitAuth(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()

    if (!session) {
      return setAuthDialog(true)
    }

    if (isLoading) {
      stop()
    }

    // Check if user is requesting the base app
    if (isBaseAppRequest(chatInput)) {
      try {
        // Add user message
        addMessage({ role: 'user', content: [{ type: 'text', text: chatInput }] })
        setChatInput('')
        setCurrentTab('code')

        // Fetch base app template
        const response = await fetch('/api/base-app')
        const baseStanseAgent = await response.json()
        setStanseAgent(baseStanseAgent)

        // Add assistant message with code
        addMessage({
          role: 'assistant',
          content: [
            { type: 'text', text: baseStanseAgent.commentary },
            { type: 'code', text: baseStanseAgent.code },
          ],
          object: baseStanseAgent,
        })

        // Trigger sandbox creation (same as onFinish does)
        setIsPreviewLoading(true)
        posthog.capture('stanseAgent_generated', {
          template: baseStanseAgent.template,
        })

        const sandboxResponse = await fetch('/api/sandbox', {
          method: 'POST',
          body: JSON.stringify({
            stanseAgent: baseStanseAgent,
            userID: session?.user?.id,
            teamID: userTeam?.id,
            accessToken: session?.access_token,
          }),
        })

        const sandboxResult = await sandboxResponse.json()
        console.log('Base app sandbox result:', sandboxResult)
        posthog.capture('sandbox_created', { url: sandboxResult.url })

        setResult(sandboxResult)
        setCurrentPreview({ stanseAgent: baseStanseAgent, result: sandboxResult })
        setMessage({ result: sandboxResult })
        setCurrentTab('stanseAgent')
        setIsPreviewLoading(false)
        return
      } catch (error) {
        console.error('Failed to load base app:', error)
        setIsPreviewLoading(false)
      }
    }

    const content: Message['content'] = [{ type: 'text', text: chatInput }]
    const images = await toMessageImage(files)

    if (images.length > 0) {
      images.forEach((image) => {
        content.push({ type: 'image', image })
      })
    }

    const updatedMessages = addMessage({
      role: 'user',
      content,
    })

    submit({
      userID: session?.user?.id,
      teamID: userTeam?.id,
      messages: toAISDKMessages(updatedMessages),
      template: currentTemplate,
      model: currentModel,
      config: languageModel,
      ...(shouldUseMorph && stanseAgent ? { currentStanseAgent: stanseAgent } : {}),
    })

    setChatInput('')
    setFiles([])
    setCurrentTab('code')

    posthog.capture('chat_submit', {
      template: selectedTemplate,
      model: languageModel.model,
    })
  }

  function retry() {
    submit({
      userID: session?.user?.id,
      teamID: userTeam?.id,
      messages: toAISDKMessages(messages),
      template: currentTemplate,
      model: currentModel,
      config: languageModel,
      ...(shouldUseMorph && stanseAgent ? { currentStanseAgent: stanseAgent } : {}),
    })
  }

  function addMessage(message: Message) {
    setMessages((previousMessages) => [...previousMessages, message])
    return [...messages, message]
  }

  function handleSaveInputChange(e: React.ChangeEvent<HTMLTextAreaElement>) {
    setChatInput(e.target.value)
  }

  function handleFileChange(change: SetStateAction<File[]>) {
    setFiles(change)
  }

  function logout() {
    supabase
      ? supabase.auth.signOut()
      : console.warn('Supabase is not initialized')
  }

  function handleLanguageModelChange(e: LLMModelConfig) {
    setLanguageModel({ ...languageModel, ...e })
  }

  function handleSocialClick(target: 'github' | 'x' | 'discord') {
    if (target === 'github') {
      window.open('https://github.com/lingxaoxu/stanse', '_blank')
    } else if (target === 'x') {
      window.open('https://x.com/SomeoPark', '_blank')
    } else if (target === 'discord') {
      window.open('https://discord.gg/SomeoPark', '_blank')
    }

    posthog.capture(`${target}_click`)
  }

  function handleClearChat() {
    stop()
    setChatInput('')
    setFiles([])
    setMessages([])
    setStanseAgent(undefined)
    setResult(undefined)
    setCurrentTab('code')
    setIsPreviewLoading(false)
  }

  function setCurrentPreview(preview: {
    stanseAgent: DeepPartial<StanseAgentSchema> | undefined
    result: ExecutionResult | undefined
  }) {
    setStanseAgent(preview.stanseAgent)
    setResult(preview.result)
  }

  function handleUndo() {
    setMessages((previousMessages) => [...previousMessages.slice(0, -2)])
    setCurrentPreview({ stanseAgent: undefined, result: undefined })
  }

  return (
    <main className="flex min-h-screen max-h-screen">
      {supabase && (
        <AuthDialog
          open={isAuthDialogOpen}
          setOpen={setAuthDialog}
          view={authView}
          supabase={supabase}
        />
      )}
      <div className="grid w-full md:grid-cols-2">
        <div
          className={`flex flex-col w-full max-h-full max-w-[800px] mx-auto px-4 overflow-auto ${stanseAgent ? 'col-span-1' : 'col-span-2'}`}
        >
          <NavBar
            session={session}
            showLogin={() => setAuthDialog(true)}
            signOut={logout}
            onSocialClick={handleSocialClick}
            onClear={handleClearChat}
            canClear={messages.length > 0}
            canUndo={messages.length > 1 && !isLoading}
            onUndo={handleUndo}
          />
          <Chat
            messages={messages}
            isLoading={isLoading}
            setCurrentPreview={setCurrentPreview}
          />
          <ChatInput
            retry={retry}
            isErrored={error !== undefined}
            errorMessage={errorMessage}
            isLoading={isLoading}
            isRateLimited={isRateLimited}
            stop={stop}
            input={chatInput}
            handleInputChange={handleSaveInputChange}
            handleSubmit={handleSubmitAuth}
            isMultiModal={currentModel?.multiModal || false}
            files={files}
            handleFileChange={handleFileChange}
          >
            <ChatPicker
              templates={templates}
              selectedTemplate={selectedTemplate}
              onSelectedTemplateChange={setSelectedTemplate}
              models={filteredModels}
              languageModel={languageModel}
              onLanguageModelChange={handleLanguageModelChange}
            />
            <ChatSettings
              languageModel={languageModel}
              onLanguageModelChange={handleLanguageModelChange}
              apiKeyConfigurable={!process.env.NEXT_PUBLIC_NO_API_KEY_INPUT}
              baseURLConfigurable={!process.env.NEXT_PUBLIC_NO_BASE_URL_INPUT}
              useMorphApply={useMorphApply}
              onUseMorphApplyChange={setUseMorphApply}
            />
          </ChatInput>
        </div>
        <Preview
          teamID={userTeam?.id}
          accessToken={session?.access_token}
          selectedTab={currentTab}
          onSelectedTabChange={setCurrentTab}
          isChatLoading={isLoading}
          isPreviewLoading={isPreviewLoading}
          stanseAgent={stanseAgent}
          result={result as ExecutionResult}
          onClose={() => setStanseAgent(undefined)}
        />
      </div>
    </main>
  )
}
