# StanseAgent

AI-powered code generation agent for the Stanse project with integrated Firebase/Firestore data analysis capabilities.

## Features

### Core Capabilities
- **AI Code Generation**: Generate complete, working applications using natural language
- **Firebase Integration**: Built-in support for Firestore database operations with security patterns
- **Real-time Preview**: See your generated code running instantly in a sandbox environment
- **Multi-Framework Support**: Generate apps in multiple frameworks and languages

### Supported Frameworks
- Python Interpreter
- Next.js
- Vue.js / Nuxt
- Streamlit
- Gradio

### Supported LLM Providers
- OpenAI
- Anthropic (Claude)
- Google AI (Gemini)
- Mistral
- Groq
- Fireworks
- Together AI
- Ollama (local models)

### Firebase Features
- Pre-configured Firebase credential management
- User-specific data access patterns (security by design)
- Collection relationship analysis
- Cross-collection data joins
- Visualization generation (Plotly, NetworkX)

## Tech Stack

- **Frontend**: Next.js 14 (App Router), React 18, TailwindCSS, shadcn/ui
- **AI**: Vercel AI SDK, multiple LLM providers
- **Sandbox**: E2B Code Interpreter for secure code execution
- **Database**: Firebase/Firestore integration
- **Code Editing**: Morph Apply for efficient diff-based code modifications

## Getting Started

### Prerequisites

- [Node.js](https://nodejs.org) (v18+)
- [npm](https://www.npmjs.com/) or [pnpm](https://pnpm.io/)
- [E2B API Key](https://e2b.dev)
- At least one LLM Provider API Key

### Installation

1. Clone the repository:

```bash
git clone https://github.com/lingxiaoxu/StanseAgent.git
cd StanseAgent
```

2. Install dependencies:

```bash
npm install
```

3. Configure environment variables:

Copy the template and fill in your API keys:

```bash
cp .env.template .env.local
```

Edit `.env.local` with your credentials:

```bash
# Required
E2B_API_KEY=your-e2b-api-key

# At least one LLM provider (choose one or more)
ANTHROPIC_API_KEY=your-anthropic-key
OPENAI_API_KEY=your-openai-key
GOOGLE_AI_API_KEY=your-google-ai-key

# Optional: Morph for efficient code editing
MORPH_API_KEY=your-morph-key

# Optional: Firebase (for database features)
FIREBASE_SERVICE_ACCOUNT_JSON=your-firebase-service-account-json
```

4. Start the development server:

```bash
npm run dev
```

5. Open [http://localhost:3000](http://localhost:3000) in your browser.

### Production Build

```bash
npm run build
npm start
```

## Project Structure

```
StanseAgent/
├── app/                    # Next.js App Router
│   ├── api/               # API routes
│   │   ├── chat/          # Main chat endpoint
│   │   ├── sandbox/       # E2B sandbox management
│   │   └── base-app/      # Base template endpoint
│   └── page.tsx           # Main page
├── components/            # React components
│   ├── stanseagent-*.tsx  # Core agent components
│   └── ui/                # shadcn/ui components
├── lib/                   # Utilities and configuration
│   ├── base-templates/    # Firebase base templates
│   ├── prompt.ts          # AI prompt engineering
│   ├── templates.ts       # Framework templates
│   └── models.ts          # LLM provider configuration
├── sandbox-templates/     # E2B sandbox templates
└── public/                # Static assets
```

## Configuration

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `E2B_API_KEY` | Yes | E2B sandbox API key |
| `ANTHROPIC_API_KEY` | One of | Anthropic Claude API key |
| `OPENAI_API_KEY` | One of | OpenAI API key |
| `GOOGLE_AI_API_KEY` | One of | Google AI (Gemini) API key |
| `MISTRAL_API_KEY` | No | Mistral API key |
| `GROQ_API_KEY` | No | Groq API key |
| `FIREWORKS_API_KEY` | No | Fireworks API key |
| `TOGETHER_API_KEY` | No | Together AI API key |
| `MORPH_API_KEY` | No | Morph Apply API key |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | No | Firebase service account (JSON string) |

### Adding Custom Templates

1. Create a new folder under `sandbox-templates/`
2. Initialize with E2B CLI: `e2b template init`
3. Configure `e2b.Dockerfile` and `e2b.toml`
4. Build: `e2b template build --name <template-name>`
5. Add to `lib/templates.ts`

### Adding Custom LLM Models

Edit `lib/models.ts` to add new models:

```typescript
{
  id: "model-id",
  name: "Model Name",
  provider: "Provider",
  providerId: "provider-id"
}
```

## Security

- All API keys are stored in environment variables (never committed to git)
- Firebase credentials are loaded at runtime from environment
- User-specific collections enforce access control patterns
- Sandbox execution is isolated via E2B

## License

MIT

## Acknowledgments

- [E2B](https://e2b.dev) for the code interpreter sandbox
- [Vercel AI SDK](https://sdk.vercel.ai) for AI integrations
- [shadcn/ui](https://ui.shadcn.com) for UI components
- [Morph](https://morphllm.com) for code editing capabilities
