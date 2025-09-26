import { NextRequest, NextResponse } from 'next/server'
import JSZip from 'jszip'

export async function POST(request: NextRequest) {
  try {
    const { contentData } = await request.json()

    if (!contentData || !Array.isArray(contentData)) {
      return NextResponse.json({ 
        success: false, 
        error: 'No content data provided' 
      }, { status: 400 })
    }

    const zip = new JSZip()

    for (const content of contentData) {
      const { id, platform, content: contentText } = content
      
      // Format content based on platform
      let formattedContent: string
      let extension: string

      if (platform === 'twitter' || platform === 'telegram') {
        // Create Markdown format for social media
        const posts = parseStructuredContent(contentText, platform)
        formattedContent = `# ${platform.toUpperCase()} CONTENT\n\n`
        formattedContent += `**Total Posts:** ${posts.length}\n`
        formattedContent += `**Generated:** ${new Date().toISOString()}\n\n`
        formattedContent += "---\n\n"
        
        for (let i = 0; i < posts.length; i++) {
          const icon = platform === 'twitter' ? '[TWITTER]' : '[TELEGRAM]'
          formattedContent += `## ${icon} ${platform.charAt(0).toUpperCase() + platform.slice(1)} Post #${i + 1}\n\n`
          formattedContent += `${posts[i]}\n\n`
          formattedContent += "---\n\n"
        }
        
        extension = '.md'
      } else {
        // Create JSON format for other platforms with proper Unicode support
        try {
          const parsed = JSON.parse(contentText)
          // Use JSON.stringify with proper Unicode support (no escaping)
          formattedContent = JSON.stringify(parsed, null, 2)
        } catch {
          formattedContent = JSON.stringify({
            platform: platform,
            content: contentText,
            generated: new Date().toISOString(),
            type: 'content_output'
          }, null, 2)
        }
        
        extension = '.json'
      }

      const fileName = `${platform}_${id}${extension}`
      zip.file(fileName, formattedContent)
    }

    const zipBuffer = await zip.generateAsync({ type: 'arraybuffer' })

    return new NextResponse(zipBuffer, {
      headers: {
        'Content-Type': 'application/zip',
        'Content-Disposition': `attachment; filename="ai_content_all_${new Date().toISOString().split('T')[0]}.zip"`
      }
    })

  } catch (error) {
    console.error('Download all error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Download failed' 
    }, { status: 500 })
  }
}

function parseStructuredContent(content: string, platform: string): string[] {
  if (platform !== 'twitter' && platform !== 'telegram') {
    return [content]
  }

  try {
    const parsed = JSON.parse(content)
    if (Array.isArray(parsed)) {
      return parsed
    } else if (parsed.tweets) {
      return parsed.tweets
    } else if (parsed.posts) {
      return parsed.posts
    } else {
      return [content]
    }
  } catch {
    // Try to split by common patterns
    const patterns = [
      /(?:^|\n\n)(?:Tweet\s*\d+:?\s*[\-–]\s*)/i,
      /(?:^|\n\n)(?:Post\s*\d+:?\s*[\-–]\s*)/i,
      /(?:^|\n\n)(?:\d+[\.\)]\s*)/,
      /(?:\n\n)(?=[A-Z][^a-z]*$)/,
      /(?:\n){3,}/
    ]

    for (const pattern of patterns) {
      const parts = content.split(pattern).filter(part => part.trim())
      if (parts.length > 1) {
        return parts
      }
    }

    return [content]
  }
}
