import { NextRequest, NextResponse } from 'next/server'
import { spawn } from 'child_process'
import { join } from 'path'
import { promisify } from 'util'
const Database = require('@/lib/database')

const execAsync = promisify(require('child_process').exec)

export async function POST(request: NextRequest) {
  try {
    const { fileName, filePath, wasabiKey, platforms: selectedPlatforms } = await request.json()

    if (!fileName || !filePath) {
      return NextResponse.json({ 
        success: false, 
        error: 'Missing fileName or filePath' 
      }, { status: 400 })
    }

    console.log(`Processing file: ${fileName}`)
    console.log(`File path: ${filePath}`)
    console.log(`Wasabi key: ${wasabiKey}`)

    // Use wasabiKey if provided, otherwise fall back to filePath
    const processingKey = wasabiKey || filePath

    // Call Python backend API
    const pythonBackendUrl = process.env.PYTHON_BACKEND_URL || 'http://localhost:8000'
    
    try {
      console.log(`Calling Python backend: ${pythonBackendUrl}/process`)
      
      const response = await fetch(`${pythonBackendUrl}/process`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fileName,
          filePath,
          platforms: selectedPlatforms,
          wasabiKey
        })
      })

      if (!response.ok) {
        throw new Error(`Python API error: ${response.status} ${response.statusText}`)
      }

      const result = await response.json()
      console.log('Python API response:', result)
      
      return NextResponse.json(result)
      
    } catch (error: any) {
      console.error('Python API call failed:', error)
      
      // Fallback to mock data if Python backend is not available
      console.log('Falling back to mock data')
      
      const mockContent: Record<string, any> = {
        youtube: {
          title: `Processed: ${fileName}`,
          tldr: "This is a fallback response - Python backend not available.",
          description: "Please ensure the Python backend is running on the server.",
          tags: ["fallback", "mock"]
        }
      }
      
      if (selectedPlatforms?.includes('twitter')) {
        mockContent.twitter = {
          tweets: [
            "Fallback tweet 1: " + fileName,
            "Fallback tweet 2: Python backend not available"
          ]
        }
      }
      
      if (selectedPlatforms?.includes('telegram')) {
        mockContent.telegram = {
          posts: [
            "Fallback Telegram post 1: " + fileName,
            "Fallback Telegram post 2: Python backend not available"
          ]
        }
      }
      
      if (selectedPlatforms?.includes('short_article')) {
        mockContent.short_article = {
          title: `Short Article: ${fileName}`,
          tldr: "Fallback short article summary",
          intro: "This is a fallback short article introduction.",
          takeaways: [
            { heading: "Key Point 1", content: "Fallback content for key point 1" },
            { heading: "Key Point 2", content: "Fallback content for key point 2" }
          ],
          conclusion: "This is a fallback conclusion for the short article."
        }
      }
      
      if (selectedPlatforms?.includes('long_article')) {
        mockContent.long_article = {
          title: `Long Article: ${fileName}`,
          tldr: "Fallback long article summary",
          introduction: "This is a fallback long article introduction.",
          sections: [
            { heading: "Section 1", content: "Fallback content for section 1" },
            { heading: "Section 2", content: "Fallback content for section 2" },
            { heading: "Section 3", content: "Fallback content for section 3" }
          ],
          conclusion: "This is a fallback conclusion for the long article."
        }
      }

      // Use fallback content
      const content = mockContent
      const platforms = Object.keys(mockContent)
      const stats = {
        tweets: mockContent.twitter?.tweets?.length || 0,
        telegramPosts: mockContent.telegram?.posts?.length || 0,
        articles: (mockContent.youtube ? 1 : 0) + (mockContent.short_article ? 1 : 0) + (mockContent.long_article ? 1 : 0)
      }

      // Ensure proper Unicode encoding in response
      const response = NextResponse.json({ 
        success: true, 
        message: 'Processing completed successfully (fallback data - Python backend not available)',
        fileName: fileName,
        filePath: filePath,
        jobId: `fallback-${Date.now()}`,
        content: content,
        platforms: platforms,
        stats: stats
      })

      // Set proper headers for Unicode content
      response.headers.set('Content-Type', 'application/json; charset=utf-8')
      
      return response
    }

  } catch (error: any) {
    console.error('Processing error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Processing failed',
      details: error?.message || 'Unknown error'
    }, { status: 500 })
  }
}