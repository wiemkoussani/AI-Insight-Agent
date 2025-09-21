'use client'

import { useState, useEffect } from 'react'
import { Download, Eye, FileText, Calendar, Clock, Layers } from 'lucide-react'

interface ContentItem {
  id: number
  job_id: number
  platform: string
  content: string
  brand_score: number
  generation_time: number
  created_at: string
  transcript_path: string
  job_created: string
}

export default function ContentGallery() {
  const [contentData, setContentData] = useState<ContentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([])
  const [expandedContent, setExpandedContent] = useState<number | null>(null)

  useEffect(() => {
    fetchContent()
  }, [])

  const fetchContent = async () => {
    try {
      setLoading(true)
      const response = await fetch('/api/content')
      const data = await response.json()
      
      if (data.success) {
        setContentData(data.data)
        // Set all platforms as selected by default
        const platforms = Array.from(new Set(data.data.map((item: ContentItem) => item.platform))) as string[]
        setSelectedPlatforms(platforms)
      } else {
        setError(data.error || 'Failed to fetch content')
      }
    } catch (err) {
      setError('Network error occurred')
    } finally {
      setLoading(false)
    }
  }

  const downloadContent = async (content: ContentItem) => {
    try {
      const response = await fetch('/api/content/download', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          id: content.id,
          platform: content.platform,
          content: content.content,
        }),
      })

      if (response.ok) {
        const blob = await response.blob()
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `${content.platform}_${content.id}_${new Date().toISOString().split('T')[0]}.json`
        document.body.appendChild(a)
        a.click()
        window.URL.revokeObjectURL(url)
        document.body.removeChild(a)
      }
    } catch (error) {
      console.error('Download failed:', error)
    }
  }

  const downloadAllContent = async () => {
    try {
      const response = await fetch('/api/content/download-all', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ contentData }),
      })

      if (response.ok) {
        const blob = await response.blob()
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `ai_content_all_${new Date().toISOString().split('T')[0]}.zip`
        document.body.appendChild(a)
        a.click()
        window.URL.revokeObjectURL(url)
        document.body.removeChild(a)
      }
    } catch (error) {
      console.error('Download all failed:', error)
    }
  }

  const parseStructuredContent = (content: string, platform: string) => {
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

  // Helper function to detect Arabic text
  const isArabic = (text: string) => {
    const arabicRegex = /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/
    return arabicRegex.test(text)
  }

  const formatContent = (content: string, platform: string) => {
    if (platform === 'twitter' || platform === 'telegram') {
      const posts = parseStructuredContent(content, platform)
      return posts.map((post: string, index: number) => {
        const isArabicContent = isArabic(post)
        return (
          <div key={index} className={`${platform}-post mb-4 p-4 bg-gray-50 rounded-lg border`}>
            <div className={`${platform}-header flex items-center gap-2 mb-2 font-semibold text-sm`}>
              {platform === 'twitter' ? '🐦' : '✈️'} {platform.charAt(0).toUpperCase() + platform.slice(1)} Post #{index + 1}
            </div>
            <div className={`${platform}-content text-gray-800 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{post}</div>
            <div className={`${platform}-stats flex gap-4 text-xs text-gray-500`}>
              <span>📝 {post.length} characters</span>
              <span>💬 {post.split(' ').length} words</span>
              <span>🕐 Generated {new Date().toLocaleTimeString()}</span>
            </div>
          </div>
        )
      })
    }

    // For other platforms, show as structured content
    try {
      const parsed = JSON.parse(content)
      
      if (platform === 'youtube') {
        const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.description || '') || isArabic(parsed.tldr || '')
        return (
          <div className="youtube-content space-y-4">
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-red-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📺 {parsed.title}</h4>
              <p className={`text-gray-700 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.description}</p>
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3">
                <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
              </div>
              <div className="mt-3">
                <p className="text-sm text-gray-600 mb-2">Tags:</p>
                <div className="flex flex-wrap gap-1">
                  {parsed.tags?.map((tag: string, index: number) => (
                    <span key={index} className="bg-red-100 text-red-700 text-xs px-2 py-1 rounded">
                      #{tag}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )
      }
      
      if (platform === 'short_article') {
        const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.intro || '')
        return (
          <div className="short-article-content space-y-4">
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-green-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📄 {parsed.title}</h4>
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-4">
                <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
              </div>
              <div className="text-gray-700 mb-4">
                <p className="font-medium mb-2">Introduction:</p>
                <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.intro}</p>
              </div>
              <div className="space-y-3">
                <p className="font-medium text-gray-800">Key Takeaways:</p>
                {parsed.takeaways?.map((takeaway: any, index: number) => (
                  <div key={index} className="bg-white border border-green-200 rounded p-3">
                    <h5 className={`font-semibold text-green-600 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{takeaway.heading}</h5>
                    <p className={`text-sm text-gray-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{takeaway.content}</p>
                  </div>
                ))}
              </div>
              <div className="mt-4 text-gray-700">
                <p className="font-medium mb-2">Conclusion:</p>
                <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.conclusion}</p>
              </div>
            </div>
          </div>
        )
      }
      
      if (platform === 'long_article') {
        const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.introduction || '')
        return (
          <div className="long-article-content space-y-4">
            <div className="bg-purple-50 border border-purple-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-purple-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📚 {parsed.title}</h4>
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-4">
                <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
              </div>
              <div className="text-gray-700 mb-4">
                <p className="font-medium mb-2">Introduction:</p>
                <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.introduction}</p>
              </div>
              <div className="space-y-4">
                <p className="font-medium text-gray-800">Sections:</p>
                {parsed.sections?.map((section: any, index: number) => (
                  <div key={index} className="bg-white border border-purple-200 rounded p-4">
                    <h5 className={`font-semibold text-purple-600 mb-3 text-lg ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.heading}</h5>
                    <p className={`text-sm text-gray-700 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.content}</p>
                    {section.case_study && (
                      <div className="bg-blue-50 border border-blue-200 rounded p-3 mb-3">
                        <p className="text-xs font-medium text-blue-700 mb-1">Case Study:</p>
                        <p className={`text-xs text-blue-600 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.case_study}</p>
                      </div>
                    )}
                    {section.key_quote && (
                      <div className="bg-gray-50 border-l-4 border-purple-400 p-3 mb-3">
                        <p className="text-xs font-medium text-gray-800 mb-1">Key Quote:</p>
                        <p className={`text-xs text-gray-700 italic ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>"{section.key_quote}"</p>
                      </div>
                    )}
                    {section.highlights && section.highlights.length > 0 && (
                      <div className="bg-green-50 border border-green-200 rounded p-3">
                        <p className="text-xs font-medium text-green-700 mb-2">Key Highlights:</p>
                        <ul className={`text-xs text-green-600 space-y-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                          {section.highlights.map((highlight: string, hIndex: number) => (
                            <li key={hIndex} className="flex items-start">
                              <span className="text-green-500 mr-2">•</span>
                              <span>{highlight}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <div className="mt-4 text-gray-700">
                <p className="font-medium mb-2">Conclusion:</p>
                <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.conclusion}</p>
              </div>
            </div>
          </div>
        )
      }

      // Fallback for other platforms - show as structured JSON
      return (
        <div className="json-content">
          <div className="bg-gray-900 text-green-400 p-4 rounded-lg overflow-x-auto">
            <pre className="text-sm">{JSON.stringify(parsed, null, 2)}</pre>
          </div>
        </div>
      )
    } catch {
      return (
        <div className="json-content">
          <div className="bg-gray-900 text-green-400 p-4 rounded-lg overflow-x-auto">
            <pre className="text-sm">{content}</pre>
          </div>
        </div>
      )
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-frost-primary"></div>
        <span className="ml-3 text-frost-gray-600">Loading content...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
        <div className="text-red-600 mb-2">Failed to load content</div>
        <div className="text-red-700 text-sm">{error}</div>
        <button
          onClick={fetchContent}
          className="mt-4 bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 transition-colors"
        >
          Try Again
        </button>
      </div>
    )
  }

  if (contentData.length === 0) {
    return (
      <div className="text-center py-12 bg-frost-gray-50 rounded-lg">
        <Layers className="h-12 w-12 text-frost-gray-400 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-frost-gray-900 mb-2">No Content Generated Yet</h2>
        <p className="text-frost-gray-600">Upload a transcript to start generating amazing content!</p>
      </div>
    )
  }

  const platforms = Array.from(new Set(contentData.map(item => item.platform)))
  const filteredContent = contentData.filter(item => 
    selectedPlatforms.length === 0 || selectedPlatforms.includes(item.platform)
  )

  const groupedContent = filteredContent.reduce((acc, item) => {
    if (!acc[item.job_id]) {
      acc[item.job_id] = []
    }
    acc[item.job_id].push(item)
    return acc
  }, {} as Record<number, ContentItem[]>)

  return (
    <div className="space-y-6">
      <style jsx>{`
        .twitter-post, .telegram-post {
          border-left: 4px solid #1da1f2;
        }
        .telegram-post {
          border-left-color: #0088cc;
        }
        .json-content pre {
          font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
          line-height: 1.5;
        }
        .platform-badge {
          padding: 0.25rem 0.75rem;
          border-radius: 9999px;
          font-size: 0.75rem;
          font-weight: 600;
          text-transform: uppercase;
          letter-spacing: 0.05em;
        }
        .platform-youtube { background-color: #dc2626; color: white; }
        .platform-twitter { background-color: #1da1f2; color: white; }
        .platform-telegram { background-color: #0088cc; color: white; }
        .platform-short_article { background-color: #059669; color: white; }
        .platform-long_article { background-color: #7c3aed; color: white; }
      `}</style>
      {/* Header with Stats and Controls */}
      <div className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="flex items-center gap-6">
            <button
              onClick={downloadAllContent}
              className="bg-gradient-to-r from-frost-primary to-frost-secondary text-white px-4 py-2 rounded-lg hover:shadow-lg transition-all duration-200 flex items-center gap-2"
            >
              <Download className="h-4 w-4" />
              Download All
            </button>
            
            <div className="flex items-center gap-4 text-sm text-frost-gray-600">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4" />
                <span>{contentData.length} outputs</span>
              </div>
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4" />
                <span>{Object.keys(groupedContent).length} files processed</span>
              </div>
              <div className="flex items-center gap-2">
                <Calendar className="h-4 w-4" />
                <span>{platforms.length} platforms</span>
              </div>
            </div>
          </div>

          {/* Platform Filter */}
          <div className="flex flex-wrap gap-2">
            {platforms.map(platform => (
              <button
                key={platform}
                onClick={() => {
                  if (selectedPlatforms.includes(platform)) {
                    setSelectedPlatforms(selectedPlatforms.filter(p => p !== platform))
                  } else {
                    setSelectedPlatforms([...selectedPlatforms, platform])
                  }
                }}
                className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
                  selectedPlatforms.includes(platform)
                    ? 'bg-frost-primary text-white'
                    : 'bg-frost-gray-100 text-frost-gray-700 hover:bg-frost-gray-200'
                }`}
              >
                {platform.replace('_', ' ').toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Content Groups */}
      {Object.entries(groupedContent).map(([jobId, jobContent]) => {
        const firstItem = jobContent[0]
        const fileName = firstItem.transcript_path ? 
          firstItem.transcript_path.split('/').pop() : 
          `Job #${jobId}`

        return (
          <div key={jobId} className="space-y-4">
            {/* File Header */}
            <div className="bg-gradient-to-r from-frost-gray-800 to-frost-primary text-white rounded-xl p-6">
              <h3 className="text-xl font-bold mb-2">📁 {fileName}</h3>
              <div className="flex items-center gap-4 text-sm opacity-90">
                <span>📅 Processed: {new Date(firstItem.job_created).toLocaleString()}</span>
                <span>🎯 Generated: {jobContent.length} platform contents</span>
              </div>
            </div>

            {/* Content Items */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {jobContent.map((content) => (
                <div key={content.id} className="bg-white rounded-xl shadow-sm border border-frost-gray-200 p-6">
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-3">
                      <span className={`platform-badge platform-${content.platform}`}>
                        {content.platform.replace('_', ' ').toUpperCase()}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setExpandedContent(expandedContent === content.id ? null : content.id)}
                        className="p-2 text-frost-gray-600 hover:text-frost-primary hover:bg-frost-gray-100 rounded-lg transition-colors"
                        title="View full content"
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => downloadContent(content)}
                        className="p-2 text-frost-gray-600 hover:text-frost-primary hover:bg-frost-gray-100 rounded-lg transition-colors"
                        title="Download content"
                      >
                        <Download className="h-4 w-4" />
                      </button>
                    </div>
                  </div>

                  {/* Content Preview */}
                  <div className="space-y-4">
                    {expandedContent === content.id ? (
                      <div className="space-y-4">
                        {formatContent(content.content, content.platform)}
                      </div>
                    ) : (
                      <div className="max-h-64 overflow-hidden">
                        {content.platform === 'twitter' || content.platform === 'telegram' ? (
                          <div className="space-y-3">
                            {parseStructuredContent(content.content, content.platform).slice(0, 2).map((post: string, index: number) => (
                              <div key={index} className="p-3 bg-gray-50 rounded-lg border">
                                <div className="flex items-center gap-2 mb-2 font-semibold text-sm text-gray-700">
                                  {content.platform === 'twitter' ? '🐦' : '✈️'} Post #{index + 1}
                                </div>
                                <div className={`text-gray-800 text-sm ${isArabic(post) ? 'text-right' : ''}`} dir={isArabic(post) ? 'rtl' : 'ltr'}>
                                  {post.length > 200 ? post.substring(0, 200) + '...' : post}
                                </div>
                              </div>
                            ))}
                            {parseStructuredContent(content.content, content.platform).length > 2 && (
                              <div className="text-center text-frost-gray-500 text-sm bg-gray-100 p-2 rounded">
                                +{parseStructuredContent(content.content, content.platform).length - 2} more posts
                              </div>
                            )}
                          </div>
                        ) : (
                          <div className="space-y-3">
                            {(() => {
                              try {
                                const parsed = JSON.parse(content.content)
                                if (content.platform === 'youtube') {
                                  const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.description || '') || isArabic(parsed.tldr || '')
                                  return (
                                    <div className="bg-red-50 border border-red-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-red-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📺 {parsed.title}</h5>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.description?.length > 150 ? parsed.description.substring(0, 150) + '...' : parsed.description}
                                      </p>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
                                      </div>
                                    </div>
                                  )
                                }
                                if (content.platform === 'short_article') {
                                  const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.intro || '')
                                  return (
                                    <div className="bg-green-50 border border-green-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-green-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📄 {parsed.title}</h5>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2 mb-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
                                      </div>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.intro?.length > 150 ? parsed.intro.substring(0, 150) + '...' : parsed.intro}
                                      </p>
                                      <p className="text-xs text-gray-600">
                                        {parsed.takeaways?.length || 0} key takeaways
                                      </p>
                                    </div>
                                  )
                                }
                                if (content.platform === 'long_article') {
                                  const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.introduction || '')
                                  return (
                                    <div className="bg-purple-50 border border-purple-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-purple-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>📚 {parsed.title}</h5>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2 mb-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>TLDR {parsed.tldr}</p>
                                      </div>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.introduction?.length > 150 ? parsed.introduction.substring(0, 150) + '...' : parsed.introduction}
                                      </p>
                                      <p className="text-xs text-gray-600">
                                        {parsed.sections?.length || 0} sections with detailed analysis
                                      </p>
                                    </div>
                                  )
                                }
                                // Fallback for other platforms
                                return (
                                  <div className="json-content max-h-48 bg-gray-900 text-green-400 p-3 rounded-lg overflow-x-auto">
                                    <pre className="text-xs">
                                      {content.content.length > 500 ? content.content.substring(0, 500) + '...' : content.content}
                                    </pre>
                                  </div>
                                )
                              } catch {
                                return (
                                  <div className="json-content max-h-48 bg-gray-900 text-green-400 p-3 rounded-lg overflow-x-auto">
                                    <pre className="text-xs">
                                      {content.content.length > 500 ? content.content.substring(0, 500) + '...' : content.content}
                                    </pre>
                                  </div>
                                )
                              }
                            })()}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Metadata */}
                    <div className="bg-frost-gray-50 rounded-lg p-4">
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div className="flex items-center gap-2">
                          <Calendar className="h-4 w-4 text-frost-gray-500" />
                          <span className="text-frost-gray-700">
                            {new Date(content.created_at).toLocaleDateString()}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Clock className="h-4 w-4 text-frost-gray-500" />
                          <span className="text-frost-gray-700">
                            {content.generation_time ? `${content.generation_time}s` : 'N/A'}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}
