import { NextRequest, NextResponse } from 'next/server'
import { spawn } from 'child_process'
import { join } from 'path'
import { promisify } from 'util'
import Database from '@/lib/database'

const execAsync = promisify(require('child_process').exec)

export async function GET() {
  // Test endpoint to check database connection
  try {
    const db = new Database()
    await db.init()
    
    // Test saving some content
    const testJobId = `test-${Date.now()}`
    await db.insertJob('test-file.txt', 'completed', undefined, testJobId)
    await db.insertContentOutput(testJobId, 'youtube', JSON.stringify({
      title: 'Test Content',
      description: 'This is a test'
    }), 0.8, undefined)
    
    return NextResponse.json({ 
      success: true, 
      message: 'Database test successful',
      jobId: testJobId
    })
  } catch (error: any) {
    return NextResponse.json({ 
      success: false, 
      error: 'Database test failed',
      details: error.message
    }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  console.log('=== API PROCESS ROUTE CALLED ===')
  try {
    const { fileName, filePath, wasabiKey, platforms: selectedPlatforms } = await request.json()
    console.log('Request body:', { fileName, filePath, wasabiKey, platforms: selectedPlatforms })

    if (!fileName || !filePath) {
      console.log('Missing fileName or filePath')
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

    // Call Python script directly
    try {
      console.log('Calling Python script directly...')
      
      const pythonScript = join(process.cwd(), 'cli', 'main.py')
      const platformsArg = selectedPlatforms ? selectedPlatforms.join(',') : 'youtube,twitter,telegram,short_article,long_article'
      
      const command = `python "${pythonScript}" process --file "${processingKey}" --platforms "${platformsArg}" --json`
      console.log('Executing command:', command)
      
      const { stdout, stderr } = await execAsync(command)
      
      if (stderr) {
        console.error('Python stderr:', stderr)
      }
      
      console.log('Python stdout:', stdout)
      
      // Parse the output - extract JSON from the last line
      let result
      try {
        // Split by newlines and find the last line that looks like JSON
        const lines = stdout.trim().split('\n')
        let jsonLine = ''
        
        // Look for JSON starting with { in the last few lines
        for (let i = lines.length - 1; i >= 0; i--) {
          const line = lines[i].trim()
          if (line.startsWith('{') && line.includes('"success"')) {
            jsonLine = line
            break
          }
        }
        
        if (!jsonLine) {
          throw new Error('No JSON found in Python output')
        }
        
        result = JSON.parse(jsonLine)
      } catch (parseError) {
        console.error('Failed to parse Python output as JSON:', parseError)
        console.log('Raw output:', stdout)
        throw new Error('Python script returned invalid JSON')
      }
      
      console.log('Python script result:', result)
      
      // Save the generated content to database
      if (result.success && result.content) {
        console.log('Attempting to save content to database...')
        console.log('Result content:', JSON.stringify(result.content, null, 2))
        try {
          const db = new Database()
          await db.init()
          
          // First, create a job entry
          const jobId = result.jobId || `job-${Date.now()}`
          console.log('Creating job with ID:', jobId)
          await db.insertJob(result.filePath || result.fileName, 'completed', undefined, jobId)
          
          // Save each platform's content
          for (const [platform, content] of Object.entries(result.content)) {
            console.log(`Saving content for platform: ${platform}`)
            console.log(`Content to save:`, JSON.stringify(content, null, 2))
            const contentId = await db.insertContentOutput(
              jobId,
              platform,
              JSON.stringify(content),
              0.85, // Default brand score
              undefined  // No generation time for now
            )
            console.log(`Content saved with ID: ${contentId}`)
          }
          
          console.log('Content saved to database successfully')
        } catch (dbError: any) {
          console.error('Error saving to database:', dbError)
          console.error('Database error details:', dbError.message)
          console.error('Database error stack:', dbError.stack)
          // Don't continue if database save fails - this is critical
          return NextResponse.json({ 
            success: false, 
            error: 'Failed to save content to database',
            details: dbError.message
          }, { status: 500 })
        }
      } else {
        console.log('No content to save - result.success:', result.success, 'result.content:', !!result.content)
      }
      
      return NextResponse.json(result)
      
    } catch (error: any) {
      console.error('Python script execution failed:', error)
      
      // Fallback to mock data if Python script fails
      console.log('Falling back to mock data')
      
      const mockContent: Record<string, any> = {
        youtube: {
          title: `Processed: ${fileName}`,
          tldr: "This is a fallback response - Python script not available.",
          description: "Please ensure the Python dependencies are installed.",
          tags: ["fallback", "mock"]
        }
      }
      
      if (selectedPlatforms?.includes('twitter')) {
        mockContent.twitter = {
          tweets: [
            "Fallback tweet 1: " + fileName,
            "Fallback tweet 2: Python script not available"
          ]
        }
      }
      
      if (selectedPlatforms?.includes('telegram')) {
        mockContent.telegram = {
          posts: [
            "Fallback Telegram post 1: " + fileName,
            "Fallback Telegram post 2: Python script not available"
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

      // Save mock content to database as well
      try {
        const db = new Database()
        await db.init()
        
        // First, create a job entry
        const jobId = `fallback-${Date.now()}`
        console.log('Creating fallback job with ID:', jobId)
        await db.insertJob(filePath, 'completed', undefined, jobId)
        
        // Save each platform's content
        for (const [platform, content] of Object.entries(mockContent)) {
          console.log(`Saving fallback content for platform: ${platform}`)
          const contentId = await db.insertContentOutput(
            jobId,
            platform,
            JSON.stringify(content),
            0.75, // Lower brand score for mock content
            undefined  // No generation time for now
          )
          console.log(`Fallback content saved with ID: ${contentId}`)
        }
        
        console.log('Mock content saved to database successfully')
      } catch (dbError: any) {
        console.error('Error saving mock content to database:', dbError)
        console.error('Database error details:', dbError.message)
        console.error('Database error stack:', dbError.stack)
        // Continue even if database save fails for fallback content
      }

      // Ensure proper Unicode encoding in response
      const response = NextResponse.json({ 
        success: true, 
        message: 'Processing completed successfully (fallback data - Python script not available)',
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