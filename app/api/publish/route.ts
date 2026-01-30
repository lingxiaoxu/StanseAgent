import { publish } from '@/app/actions/publish'
import { Duration } from '@/lib/duration'

// CORS headers for cross-origin requests from main app
const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Authorization',
}

// Handle OPTIONS for CORS preflight
export async function OPTIONS() {
  return new Response(null, { headers: corsHeaders })
}

export async function POST(req: Request) {
  try {
    const {
      url,
      sbxId,
      duration,
      teamID,
      accessToken,
    }: {
      url: string
      sbxId: string
      duration: Duration
      teamID?: string
      accessToken?: string
    } = await req.json()

    console.log('[Publish API] Received request:', { url, sbxId, duration })

    // Call the existing publish server action (from app/actions/publish.ts)
    const result = await publish(url, sbxId, duration, teamID, accessToken)

    console.log('[Publish API] Publish successful:', result)

    // Return the result from publish action
    return new Response(
      JSON.stringify({
        success: true,
        url: result.url,
      }),
      {
        headers: {
          'Content-Type': 'application/json',
          ...corsHeaders
        }
      }
    )
  } catch (error: any) {
    console.error('[Publish API] Error:', error)

    return new Response(
      JSON.stringify({
        success: false,
        error: error?.message || 'Failed to publish sandbox',
      }),
      {
        status: 500,
        headers: {
          'Content-Type': 'application/json',
          ...corsHeaders
        },
      }
    )
  }
}
