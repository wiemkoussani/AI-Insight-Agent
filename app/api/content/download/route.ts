import { NextRequest, NextResponse } from 'next/server'

export async function POST(request: NextRequest) {
  try {
    const { id, platform, content } = await request.json()

    if (!content) {
      return NextResponse.json({ 
        success: false, 
        error: 'No content provided' 
      }, { status: 400 })
    }

    // Format content based on platform
    let formattedContent: string
    let mimeType: string
    let extension: string

    if (platform === 'twitter' || platform === 'telegram') {
      // Create Markdown format for social media
      const posts = parseStructuredContent(content, platform)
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
      
      mimeType = 'text/markdown'
      extension = '.md'
    } else {
      // Create JSON format for other platforms with proper Unicode support
      try {
        const parsed = JSON.parse(content)
        // Use JSON.stringify with proper Unicode support (no escaping)
        formattedContent = JSON.stringify(parsed, null, 2)
      } catch {
        formattedContent = JSON.stringify({
          platform: platform,
          content: content,
          generated: new Date().toISOString(),
          type: 'content_output'
        }, null, 2)
      }
      
      mimeType = 'application/json'
      extension = '.json'
    }

    return new NextResponse(formattedContent, {
      headers: {
        'Content-Type': mimeType,
        'Content-Disposition': `attachment; filename="${platform}_${id}_${new Date().toISOString().split('T')[0]}${extension}"`
      }
    })

  } catch (error) {
    console.error('Download error:', error)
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
