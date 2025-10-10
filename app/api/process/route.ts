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

    // Let Python CLI handle job creation to avoid duplicates
    let preJobId: string | null = null

    // Call the Python CLI to process the file
    try {
      const platformsParam = selectedPlatforms ? `--platforms "${selectedPlatforms.join(',')}"` : ''
      const pythonCommand = `python cli/main.py process --file "${processingKey}" --config config/config.json ${platformsParam}`
      console.log(`Executing: ${pythonCommand}`)
      
      const { stdout, stderr } = await execAsync(pythonCommand, {
        cwd: process.cwd(),
        timeout: 300000, // 5 minutes timeout
        encoding: 'utf8',
        env: {
          ...process.env,
          PYTHONIOENCODING: 'utf-8',
          LC_ALL: 'en_US.UTF-8',
          LANG: 'en_US.UTF-8'
        }
      })

      console.log('Python CLI stdout:', stdout)
      if (stderr) {
        console.log('Python CLI stderr:', stderr)
      }

      // Check if the processing was successful
      if (stderr && stderr.includes('error') || stderr.includes('Error')) {
        throw new Error(`Python CLI error: ${stderr}`)
      }

      // Job status is now handled by Python CLI
    } catch (pythonError: any) {
      console.error('Python CLI execution failed:', pythonError)
      // Job status is now handled by Python CLI
      return NextResponse.json({ 
        success: false, 
        error: `Python processing failed: ${pythonError?.message || 'Unknown error'}`,
        details: pythonError?.stderr || pythonError?.stdout || pythonError
      }, { status: 500 })
    }

    // Get the processed content from the database
    const db = new Database()
    await db.init()

    // Get the latest job for this file
    const jobs = await db.getJobsByFile(processingKey)
    if (!jobs || jobs.length === 0) {
      await db.close()
      return NextResponse.json({ 
        success: false, 
        error: 'No job found for the processed file' 
      }, { status: 404 })
    }

    const latestJob = jobs[0]
    const jobId = latestJob.id

    // Get all content outputs for this job
    const contentOutputs = await db.getContentOutputsByJob(jobId)
    
    if (!contentOutputs || contentOutputs.length === 0) {
      await db.close()
      return NextResponse.json({ 
        success: false, 
        error: 'No content outputs found for the processed file' 
      }, { status: 404 })
    }

    // Organize content by platform
    const content: Record<string, any> = {}
    const platforms: string[] = []
    let stats = {
      tweets: 0,
      telegramPosts: 0,
      articles: 0
    }

    for (const output of contentOutputs) {
      try {
        // Handle Unicode content properly
        let parsedContent
        if (typeof output.content === 'string') {
          // Try to parse as JSON first
          try {
            parsedContent = JSON.parse(output.content)
          } catch (jsonError) {
            // If not valid JSON, treat as plain text
            parsedContent = { text: output.content }
          }
        } else {
          parsedContent = output.content
        }
        
        content[output.platform] = parsedContent
        platforms.push(output.platform)

        // Count content for stats
        if (output.platform === 'twitter' && parsedContent.tweets) {
          stats.tweets = parsedContent.tweets.length
        } else if (output.platform === 'telegram' && parsedContent.posts) {
          stats.telegramPosts = parsedContent.posts.length
        } else if (output.platform === 'short_article' || output.platform === 'long_article' || output.platform === 'youtube') {
          stats.articles++
        }
      } catch (parseError) {
        console.error(`Failed to parse content for platform ${output.platform}:`, parseError)
        // Store raw content if parsing fails
        content[output.platform] = { 
          text: output.content,
          error: 'Content parsing failed, displaying raw content'
        }
        platforms.push(output.platform)
      }
    }

    await db.close()

    // Ensure proper Unicode encoding in response
    const response = NextResponse.json({ 
      success: true, 
      message: 'Processing completed successfully',
      fileName: fileName,
      filePath: filePath,
      jobId: jobId,
      content: content,
      platforms: platforms,
      stats: stats
    })

    // Set proper headers for Unicode content
    response.headers.set('Content-Type', 'application/json; charset=utf-8')
    
    return response

  } catch (error: any) {
    console.error('Processing error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Processing failed',
      details: error?.message || 'Unknown error'
    }, { status: 500 })
  }
}