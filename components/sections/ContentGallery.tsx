'use client'

import { useState, useEffect } from 'react'
import { Download, Eye, FileText, Calendar, Clock, Layers, ChevronDown, ChevronUp, Play, Square, MessageSquare, BookOpen, FileText as FileTextIcon, Hash, Quote, Star, Lightbulb, CheckCircle, Folder, Target, Hash as HashIcon } from 'lucide-react'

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
  const [selectedPlatform, setSelectedPlatform] = useState<string>('all')
  const [expandedContent, setExpandedContent] = useState<number | null>(null)
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({})
  const [downloadMenuFor, setDownloadMenuFor] = useState<number | null>(null)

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
        
        // Determine file extension based on platform
        const extension = (content.platform === 'twitter' || content.platform === 'telegram') ? '.md' : '.json'
        a.download = `${content.platform}_${content.id}_${new Date().toISOString().split('T')[0]}${extension}`
        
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

  const downloadPdf = async (content: ContentItem) => {
    try {
      const res = await fetch('/api/content/pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ platform: content.platform, content: content.content, title: content.platform })
      })
      if (!res.ok) return
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${content.platform}_${content.id}.pdf`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
    } catch (e) {
      console.error('PDF download failed:', e)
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

  // Helper function to detect French text
  const isFrench = (text: string) => {
    const frenchWords = ['le', 'la', 'les', 'de', 'du', 'des', 'un', 'une', 'et', 'ou', 'mais', 'donc', 'car', 'ni', 'que', 'qui', 'quoi', 'dont', 'où', 'ce', 'cette', 'ces', 'mon', 'ma', 'mes', 'ton', 'ta', 'tes', 'son', 'sa', 'ses', 'notre', 'nos', 'votre', 'vos', 'leur', 'leurs', 'je', 'tu', 'il', 'elle', 'nous', 'vous', 'ils', 'elles', 'me', 'te', 'se', 'nous', 'vous', 'se', 'y', 'en', 'à', 'au', 'aux', 'avec', 'sans', 'pour', 'par', 'sur', 'sous', 'dans', 'entre', 'vers', 'chez', 'depuis', 'jusqu', 'pendant', 'avant', 'après', 'devant', 'derrière', 'à côté', 'loin', 'près', 'ici', 'là', 'où', 'comment', 'pourquoi', 'quand', 'combien', 'quel', 'quelle', 'quels', 'quelles']
    const words = text.toLowerCase().split(/\s+/)
    const frenchWordCount = words.filter(word => frenchWords.includes(word)).length
    return frenchWordCount > words.length * 0.3 // If more than 30% of words are French
  }

  // Helper function to get localized section names
  const getLocalizedText = (englishText: string, isArabicContent: boolean, isFrenchContent: boolean = false) => {
    if (isArabicContent) {
      const arabicTranslations: Record<string, string> = {
        'TL;DR': 'ملخص',
        'Introduction': 'مقدمة',
        'Key Takeaways': 'النقاط الرئيسية',
        'Conclusion': 'الخلاصة',
        'Sections': 'الأقسام',
        'Case Study': 'دراسة حالة',
        'Key Quote': 'اقتباس مهم',
        'Key Highlights': 'النقاط البارزة',
        'Post': 'منشور',
        'Tweet': 'تغريدة',
        'Tags': 'العلامات',
        'Description': 'الوصف',
        'Generated': 'تم إنشاؤه',
        'characters': 'حرف',
        'words': 'كلمة',
        'sections with detailed analysis': 'أقسام مع تحليل مفصل',
        'key takeaways': 'نقاط رئيسية',
        'more posts': 'منشورات أخرى'
      }
      return arabicTranslations[englishText] || englishText
    }
    
    if (isFrenchContent) {
      const frenchTranslations: Record<string, string> = {
        'TL;DR': 'Résumé',
        'Introduction': 'Introduction',
        'Key Takeaways': 'Points Clés',
        'Conclusion': 'Conclusion',
        'Sections': 'Sections',
        'Case Study': 'Étude de Cas',
        'Key Quote': 'Citation Clé',
        'Key Highlights': 'Points Forts',
        'Post': 'Publication',
        'Tweet': 'Tweet',
        'Tags': 'Étiquettes',
        'Description': 'Description',
        'Generated': 'Généré',
        'characters': 'caractères',
        'words': 'mots',
        'sections with detailed analysis': 'sections avec analyse détaillée',
        'key takeaways': 'points clés',
        'more posts': 'plus de publications'
      }
      return frenchTranslations[englishText] || englishText
    }
    
    return englishText
  }

  // Helper function to toggle section expansion
  const toggleSection = (sectionId: string) => {
    setExpandedSections(prev => ({
      ...prev,
      [sectionId]: !prev[sectionId]
    }))
  }

  const formatContent = (content: string, platform: string) => {
    if (platform === 'twitter' || platform === 'telegram') {
      const posts = parseStructuredContent(content, platform)
      return posts.map((post: string, index: number) => {
        const isArabicContent = isArabic(post)
        const isFrenchContent = isFrench(post)
        const sectionId = `${platform}-post-${index}`
        const isExpanded = expandedSections[sectionId] || false
        
        return (
          <div key={index} className={`${platform}-post mb-4 p-4 bg-gray-50 rounded-lg border`}>
            <div className={`${platform}-header flex items-center justify-between mb-2 font-semibold text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                  <div className="relative flex items-center gap-2">
                {platform === 'twitter' ? <MessageSquare className="h-4 w-4 text-blue-500" /> : <Square className="h-4 w-4 text-blue-600" />}
                {platform === 'twitter' ? getLocalizedText('Tweet', isArabicContent, isFrenchContent) : getLocalizedText('Post', isArabicContent, isFrenchContent)} #{index + 1}
              </div>
              <button
                onClick={() => toggleSection(sectionId)}
                className="p-1 hover:bg-gray-200 rounded transition-colors"
              >
                {expandedSections[sectionId] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>
            </div>
            {expandedSections[sectionId] && (
              <div className={`${platform}-content text-gray-800 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{post}</div>
            )}
            <div className={`${platform}-stats flex justify-between items-center text-xs text-gray-500`}>
              <div className="flex gap-4">
                <span className="flex items-center gap-1"><FileTextIcon className="h-3 w-3" /> {post.length} {getLocalizedText('characters', isArabicContent, isFrenchContent)}</span>
                <span className="flex items-center gap-1"><MessageSquare className="h-3 w-3" /> {post.split(' ').length} {getLocalizedText('words', isArabicContent, isFrenchContent)}</span>
              </div>
              <div className="flex items-center gap-1 text-right">
                <Clock className="h-3 w-3" />
                <span>{getLocalizedText('Generated', isArabicContent, isFrenchContent)} {new Date().toLocaleTimeString()}</span>
              </div>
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
        const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.description || '') || isFrench(parsed.tldr || '')
        const sectionId = `youtube-${parsed.title?.replace(/\s+/g, '-') || 'content'}`
        const isExpanded = expandedSections[sectionId] || false
        
        return (
          <div className="youtube-content space-y-4">
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-red-700 flex items-center gap-2 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                <Play className="h-5 w-5 text-red-600" />
                {parsed.title}
              </h4>
              
              {/* Description Section with arrow */}
              <div className="mb-3">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`text-sm font-medium text-gray-600 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <FileTextIcon className="h-4 w-4" />
                    <strong>{getLocalizedText('Description', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-description`)}
                    className="p-1 hover:bg-red-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-description`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-description`] && (
                  <p className={`text-gray-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.description}</p>
                )}
              </div>
              
              {/* TLDR Section with arrow */}
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-3">
                <div className={`flex items-center justify-between ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <strong>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}:</strong> {parsed.tldr}
                  </p>
                </div>
              </div>
              
              {/* Tags Section with arrow */}
              <div className="mt-3">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`text-sm text-gray-600 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <Hash className="h-4 w-4" />
                    <strong>{getLocalizedText('Tags', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-tags`)}
                    className="p-1 hover:bg-red-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-tags`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-tags`] && (
                  <div className="flex flex-wrap gap-1">
                    {parsed.tags?.map((tag: string, index: number) => (
                      <span key={index} className="bg-red-100 text-red-700 text-xs px-2 py-1 rounded flex items-center gap-1">
                        <HashIcon className="h-3 w-3" />
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )
      }
      
      if (platform === 'short_article') {
        const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.intro || '')
        const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.tldr || '') || isFrench(parsed.intro || '')
        const sectionId = `short-article-${parsed.title?.replace(/\s+/g, '-') || 'content'}`
        const isExpanded = expandedSections[sectionId] || false
        
        return (
          <div className="short-article-content space-y-4">
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-green-700 flex items-center gap-2 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                <FileTextIcon className="h-5 w-5 text-green-600" />
                {parsed.title}
              </h4>
              
              {/* TLDR Section */}
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-4">
                <div className={`flex items-center justify-between ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}: {parsed.tldr}</p>
                </div>
              </div>
              
              {/* Introduction Section with arrow */}
              <div className="text-gray-700 mb-4">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <BookOpen className="h-4 w-4" />
                    <strong>{getLocalizedText('Introduction', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-intro`)}
                    className="p-1 hover:bg-green-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-intro`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-intro`] && (
                  <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.intro}</p>
                )}
              </div>
              
              {/* Key Takeaways Section with arrow */}
              <div className="space-y-3">
                <div className={`flex items-center justify-between ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium text-gray-800 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <CheckCircle className="h-4 w-4" />
                    <strong>{getLocalizedText('Key Takeaways', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-takeaways`)}
                    className="p-1 hover:bg-green-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-takeaways`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-takeaways`] && (
                  <div className="space-y-3">
                    {parsed.takeaways?.map((takeaway: any, index: number) => (
                      <div key={index} className="bg-white border border-green-200 rounded p-3">
                        <h5 className={`font-semibold text-green-600 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{takeaway.heading}</h5>
                        <p className={`text-sm text-gray-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{takeaway.content}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              
              {/* Conclusion Section with arrow */}
              <div className="mt-4 text-gray-700">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <Quote className="h-4 w-4" />
                    <strong>{getLocalizedText('Conclusion', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-conclusion`)}
                    className="p-1 hover:bg-green-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-conclusion`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-conclusion`] && (
                  <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.conclusion}</p>
                )}
              </div>
            </div>
          </div>
        )
      }
      
      if (platform === 'long_article') {
        const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.introduction || '')
        const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.tldr || '') || isFrench(parsed.introduction || '')
        const sectionId = `long-article-${parsed.title?.replace(/\s+/g, '-') || 'content'}`
        const isExpanded = expandedSections[sectionId] || false
        
        return (
          <div className="long-article-content space-y-4">
            <div className="bg-purple-50 border border-purple-200 rounded-lg p-4">
              <h4 className={`font-bold text-lg text-purple-700 flex items-center gap-2 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                <BookOpen className="h-5 w-5 text-purple-600" />
                {parsed.title}
              </h4>
              
              {/* TLDR Section */}
              <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-4">
                <div className={`flex items-center justify-between ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`text-sm font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}: {parsed.tldr}</p>
                </div>
              </div>
              
              {/* Introduction Section with arrow */}
              <div className="text-gray-700 mb-4">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <BookOpen className="h-4 w-4" />
                    <strong>{getLocalizedText('Introduction', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-intro`)}
                    className="p-1 hover:bg-purple-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-intro`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-intro`] && (
                  <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.introduction}</p>
                )}
              </div>
              
              {/* Sections with arrow */}
              <div className="space-y-4">
                <div className={`flex items-center justify-between ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium text-gray-800 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <Layers className="h-4 w-4" />
                    <strong>{getLocalizedText('Sections', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-sections`)}
                    className="p-1 hover:bg-purple-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-sections`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-sections`] && (
                  <div className="space-y-4">
                    {parsed.sections?.map((section: any, index: number) => (
                      <div key={index} className="bg-white border border-purple-200 rounded p-4">
                        <h5 className={`font-semibold text-purple-600 mb-3 text-lg ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.heading}</h5>
                        <p className={`text-sm text-gray-700 mb-3 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.content}</p>
                        {section.case_study && (
                          <div className="bg-blue-50 border border-blue-200 rounded p-3 mb-3">
                            <p className={`text-xs font-medium text-blue-700 mb-1 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                              <Lightbulb className="h-3 w-3" />
                              <strong>{getLocalizedText('Case Study', isArabicContent, isFrenchContent)}:</strong>
                            </p>
                            <p className={`text-xs text-blue-600 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{section.case_study}</p>
                          </div>
                        )}
                        {section.key_quote && (
                          <div className="bg-gray-50 border-l-4 border-purple-400 p-3 mb-3">
                            <p className={`text-xs font-medium text-gray-800 mb-1 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                              <Quote className="h-3 w-3" />
                              <strong>{getLocalizedText('Key Quote', isArabicContent, isFrenchContent)}:</strong>
                            </p>
                            <p className={`text-xs text-gray-700 italic ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>"{section.key_quote}"</p>
                          </div>
                        )}
                        {section.highlights && section.highlights.length > 0 && (
                          <div className="bg-green-50 border border-green-200 rounded p-3">
                            <p className={`text-xs font-medium text-green-700 mb-2 flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                              <Star className="h-3 w-3" />
                              <strong>{getLocalizedText('Key Highlights', isArabicContent, isFrenchContent)}:</strong>
                            </p>
                            <ul className={`text-xs text-green-600 space-y-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                              {section.highlights.map((highlight: string, hIndex: number) => (
                                <li key={hIndex} className="flex items-start">
                                  <CheckCircle className="h-3 w-3 text-green-500 mr-2 mt-0.5 flex-shrink-0" />
                                  <span>{highlight}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
              
              {/* Conclusion Section with arrow */}
              <div className="mt-4 text-gray-700">
                <div className={`flex items-center justify-between mb-2 ${isArabicContent ? 'flex-row-reverse' : ''}`}>
                  <p className={`font-medium flex items-center gap-1 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                    <Quote className="h-4 w-4" />
                    <strong>{getLocalizedText('Conclusion', isArabicContent, isFrenchContent)}:</strong>
                  </p>
                  <button
                    onClick={() => toggleSection(`${sectionId}-conclusion`)}
                    className="p-1 hover:bg-purple-100 rounded transition-colors"
                  >
                    {expandedSections[`${sectionId}-conclusion`] ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                  </button>
                </div>
                {expandedSections[`${sectionId}-conclusion`] && (
                  <p className={`text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{parsed.conclusion}</p>
                )}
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
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-500"></div>
        <span className="ml-3 text-gray-600">Loading content...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="modern-card p-8 text-center">
        <div className="text-red-600 mb-2 text-lg font-semibold">Failed to load content</div>
        <div className="text-red-700 text-sm mb-4">{error}</div>
        <button
          onClick={fetchContent}
          className="btn-primary"
          style={{ 
            background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
          }}
        >
          Try Again
        </button>
      </div>
    )
  }

  if (contentData.length === 0) {
    return (
      <div className="text-center py-12 modern-card">
        <Layers className="h-16 w-16 text-gray-400 mx-auto mb-4" />
        <h2 className="heading-3 mb-2">No Content Generated Yet</h2>
        <p className="text-gray-600">Upload a transcript to start generating amazing content!</p>
      </div>
    )
  }

  const platforms = Array.from(new Set(contentData.map(item => item.platform)))
  const filteredContent = contentData.filter(item => 
    selectedPlatform === 'all' || item.platform === selectedPlatform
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
      <div className="modern-card p-6">
        <div className="space-y-6">
          {/* Top row: Download button and stats */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="flex items-center gap-6">
                <button
                  onClick={downloadAllContent}
                  className="download-all-btn flex items-center gap-2"
                >
                  <Download className="h-4 w-4" />
                  Download All
                </button>
              
              <div className="flex items-center gap-4 text-sm text-gray-600">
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
          </div>

            {/* Bottom row: Platform Tabs */}
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => setSelectedPlatform('all')}
                className={`platform-filter-btn ${selectedPlatform === 'all' ? 'active' : ''}`}
              >
                ALL PLATFORMS
              </button>
              {platforms.map(platform => (
                <button
                  key={platform}
                  onClick={() => setSelectedPlatform(platform)}
                  className={`platform-filter-btn ${selectedPlatform === platform ? 'active' : ''}`}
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
            <div 
              className="text-white rounded-2xl p-6 shadow-soft"
              style={{ 
                background: 'linear-gradient(135deg, #0EA5E9 0%, #06B6D4 50%, #8B5CF6 100%)' 
              }}
            >
              <h3 className="text-xl font-bold mb-2 flex items-center gap-2">
                <Folder className="h-5 w-5" />
                {fileName}
              </h3>
              <div className="flex items-center gap-4 text-sm opacity-90">
                <span className="flex items-center gap-1">
                  <Calendar className="h-4 w-4" />
                  Processed: {new Date(firstItem.job_created).toLocaleString()}
                </span>
                <span className="flex items-center gap-1">
                  <Target className="h-4 w-4" />
                  Generated: {jobContent.length} platform contents
                </span>
              </div>
            </div>

            {/* Content Items */}
            <div className={`grid gap-6 ${selectedPlatform === 'all' ? 'grid-cols-1 lg:grid-cols-2' : 'grid-cols-1'}`}>
              {jobContent.map((content) => (
                <div key={content.id} className="modern-card p-6 modern-card-hover">
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-3">
                      <span className={`platform-badge platform-${content.platform}`}>
                        {content.platform.replace('_', ' ').toUpperCase()}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setExpandedContent(expandedContent === content.id ? null : content.id)}
                        className="p-2 text-gray-600 hover:text-primary-600 hover:bg-gray-100 rounded-xl transition-all duration-300 hover:scale-110"
                        title="View full content"
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                      <div className="relative">
                        <button
                          onClick={() => setDownloadMenuFor(downloadMenuFor === content.id ? null : content.id)}
                          className="p-2 text-gray-600 hover:text-primary-600 hover:bg-gray-100 rounded-xl transition-all duration-300 hover:scale-110"
                          title="Download"
                        >
                          <Download className="h-4 w-4" />
                        </button>
                        {downloadMenuFor === content.id && (
                          <div className="absolute right-0 mt-2 w-44 bg-white border border-gray-200 rounded-lg shadow-lg z-10">
                            <button
                              onClick={() => { setDownloadMenuFor(null); downloadContent(content) }}
                              className="w-full text-left px-3 py-2 text-sm hover:bg-gray-50"
                            >
                              {content.platform === 'twitter' || content.platform === 'telegram' ? 'Download MD' : 'Download JSON'}
                            </button>
                            <button
                              onClick={() => { setDownloadMenuFor(null); downloadPdf(content) }}
                              className="w-full text-left px-3 py-2 text-sm hover:bg-gray-50"
                            >
                              Download PDF
                            </button>
                          </div>
                        )}
                      </div>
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
                            {parseStructuredContent(content.content, content.platform).slice(0, 2).map((post: string, index: number) => {
                              const isArabicContent = isArabic(post)
                              const isFrenchContent = isFrench(post)
                              return (
                                <div key={index} className="p-3 bg-gray-50 rounded-lg border">
                                  <div className={`flex items-center gap-2 mb-2 font-semibold text-sm text-gray-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                    {content.platform === 'twitter' ? <MessageSquare className="h-4 w-4 text-blue-500" /> : <Square className="h-4 w-4 text-blue-600" />}
                                    {content.platform === 'twitter' ? getLocalizedText('Tweet', isArabicContent, isFrenchContent) : getLocalizedText('Post', isArabicContent, isFrenchContent)} #{index + 1}
                                  </div>
                                  <div className={`text-gray-800 text-sm ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                    {post.length > 200 ? post.substring(0, 200) + '...' : post}
                                  </div>
                                </div>
                              )
                            })}
                            {parseStructuredContent(content.content, content.platform).length > 2 && (
                              <div className="text-center text-frost-gray-500 text-sm bg-gray-100 p-2 rounded">
                                +{parseStructuredContent(content.content, content.platform).length - 2} {getLocalizedText('more posts', false, isFrench(content.content))}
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
                                  const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.description || '') || isFrench(parsed.tldr || '')
                                  return (
                                    <div className="bg-red-50 border border-red-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-red-700 mb-2 flex items-center gap-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        <Play className="h-4 w-4 text-red-600" />
                                        {parsed.title}
                                      </h5>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.description?.length > 150 ? parsed.description.substring(0, 150) + '...' : parsed.description}
                                      </p>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}: {parsed.tldr}</p>
                                      </div>
                                    </div>
                                  )
                                }
                                if (content.platform === 'short_article') {
                                  const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.intro || '')
                                  const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.tldr || '') || isFrench(parsed.intro || '')
                                  return (
                                    <div className="bg-green-50 border border-green-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-green-700 mb-2 flex items-center gap-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        <FileTextIcon className="h-4 w-4 text-green-600" />
                                        {parsed.title}
                                      </h5>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2 mb-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}: {parsed.tldr}</p>
                                      </div>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.intro?.length > 150 ? parsed.intro.substring(0, 150) + '...' : parsed.intro}
                                      </p>
                                      <p className="text-xs text-gray-600">
                                        {parsed.takeaways?.length || 0} {getLocalizedText('key takeaways', isArabicContent, isFrenchContent)}
                                      </p>
                                    </div>
                                  )
                                }
                                if (content.platform === 'long_article') {
                                  const isArabicContent = isArabic(parsed.title || '') || isArabic(parsed.tldr || '') || isArabic(parsed.introduction || '')
                                  const isFrenchContent = isFrench(parsed.title || '') || isFrench(parsed.tldr || '') || isFrench(parsed.introduction || '')
                                  return (
                                    <div className="bg-purple-50 border border-purple-200 rounded-lg p-3">
                                      <h5 className={`font-bold text-purple-700 mb-2 flex items-center gap-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        <BookOpen className="h-4 w-4 text-purple-600" />
                                        {parsed.title}
                                      </h5>
                                      <div className="bg-yellow-50 border border-yellow-200 rounded p-2 mb-2">
                                        <p className={`text-xs font-medium text-yellow-700 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>{getLocalizedText('TL;DR', isArabicContent, isFrenchContent)}: {parsed.tldr}</p>
                                      </div>
                                      <p className={`text-sm text-gray-700 mb-2 ${isArabicContent ? 'text-right' : ''}`} dir={isArabicContent ? 'rtl' : 'ltr'}>
                                        {parsed.introduction?.length > 150 ? parsed.introduction.substring(0, 150) + '...' : parsed.introduction}
                                      </p>
                                      <p className="text-xs text-gray-600">
                                        {parsed.sections?.length || 0} {getLocalizedText('sections with detailed analysis', isArabicContent, isFrenchContent)}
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
                      <div className="bg-gray-50 rounded-xl p-4">
                        <div className="grid grid-cols-2 gap-4 text-sm">
                          <div className="flex items-center gap-2">
                            <Calendar className="h-4 w-4 text-gray-500" />
                            <span className="text-gray-700">
                              {new Date(content.created_at).toLocaleDateString()}
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <Clock className="h-4 w-4 text-gray-500" />
                            <span className="text-gray-700">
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
