import { NextRequest, NextResponse } from 'next/server'
export const runtime = 'nodejs'
// Use puppeteer-core + @sparticuz/chromium for faster, smaller installs
import chromium from '@sparticuz/chromium'
import puppeteer from 'puppeteer-core'
import { existsSync } from 'fs'

// Lazy import puppeteer to avoid slowing cold start
export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const { platform, content, title } = body || {}

    if (!platform || !content) {
      return NextResponse.json({ success: false, error: 'platform and content are required' }, { status: 400 })
    }

    // Basic language detection helpers (match client heuristics)
    const isArabic = (text: string) => /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/.test(text || '')
    const isFrench = (text: string) => {
      const frenchWords = [' le ', ' la ', ' les ', ' de ', ' du ', ' des ', ' un ', ' une ', ' et ', ' ou ', ' donc ', ' car ', ' où ', ' à ', ' aux ', ' avec ', ' sans ', ' pour ']
      const lower = ` ${String(text || '').toLowerCase()} `
      return frenchWords.some(w => lower.includes(w))
    }

    // Localize section labels
    const getLocalizedText = (englishText: string, ar: boolean, fr: boolean) => {
      if (ar) {
        const m: Record<string, string> = {
          'TL;DR': 'ملخص',
          'Introduction': 'مقدمة',
          'Key Takeaways': 'النقاط الرئيسية',
          'Key Highlights': 'النقاط البارزة',
          'Conclusion': 'الخلاصة',
          'Sections': 'الأقسام',
          'Case Study': 'دراسة حالة',
          'Key Quote': 'اقتباس مهم',
          'Description': 'الوصف',
          'Tags': 'العلامات',
          'Post': 'منشور',
          'Tweet': 'تغريدة'
        }
        return m[englishText] || englishText
      }
      if (fr) {
        const m: Record<string, string> = {
          'TL;DR': 'Résumé',
          'Introduction': 'Introduction',
          'Key Takeaways': 'Points Clés',
          'Key Highlights': 'Points Forts',
          'Conclusion': 'Conclusion',
          'Sections': 'Sections',
          'Case Study': 'Étude de Cas',
          'Key Quote': 'Citation Clé',
          'Description': 'Description',
          'Tags': 'Étiquettes',
          'Post': 'Publication',
          'Tweet': 'Tweet'
        }
        return m[englishText] || englishText
      }
      return englishText
    }

    // Compute language flags from content
    let contentObj: any
    try {
      contentObj = typeof content === 'string' ? JSON.parse(content) : content
    } catch {
      contentObj = content
    }
    const sampleText = typeof contentObj === 'string' ? contentObj : JSON.stringify(contentObj)
    const ar = isArabic(sampleText)
    const fr = !ar && isFrench(sampleText)
    const dir = ar ? 'rtl' : 'ltr'

    // Build HTML per platform with light, elegant styling
    const css = `
      @font-face { font-family: 'NotoSansArabic'; src: local('Noto Sans Arabic'); }
      * { box-sizing: border-box; }
      body {
        font-family: ${ar ? 'NotoSansArabic, Arial, sans-serif' : 'Inter, Arial, sans-serif'};
        direction:${dir};
        margin: 0;
        padding: 28px;
        background: #ffffff;
        color: #111827;
        line-height: 1.65;
      }
      .card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 16px;
        padding: 28px;
        box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
      }
      h1 { font-size: 24px; margin: 0 0 14px; color: #0f172a; }
      h2 { font-size: 15px; margin: 18px 0 8px; color: #374151; letter-spacing: 0.2px; }
      h3 { font-size: 14px; margin: 10px 0 6px; color: #1f2937; }
      p { margin: 0 0 10px; }
      .tag {
        display: inline-block;
        padding: 5px 12px;
        border-radius: 9999px;
        background: #eef2ff;
        font-size: 11px;
        color: #4338ca;
        margin-${ar?'left':'right'}: 10px;
        border: 1px solid #e0e7ff;
      }
      .section-label { font-weight: 700; color: #111827; }
      .muted { color: #4b5563; }
      .divider { height: 1px; background: #f1f5f9; margin: 16px 0; border: 0; }
      ul { margin: 8px 0 8px ${ar?'0':'18px'}; padding: 0; }
      li { margin: 4px 0; }
      .chip {
        display: inline-block;
        background: #f3f4f6;
        color: #374151;
        padding: 3px 10px;
        border-radius: 9999px;
        margin: 3px;
        font-size: 11px;
        border: 1px solid #e5e7eb;
      }
      .accent-red h1, .accent-red .section-label { color: #b91c1c; }
      .accent-green h1, .accent-green .section-label { color: #166534; }
      .accent-purple h1, .accent-purple .section-label { color: #6b21a8; }
      .accent-blue h1, .accent-blue .section-label { color: #1d4ed8; }
      .accent-teal h1, .accent-teal .section-label { color: #0f766e; }
    `

    const safeText = (t: any) => (t ?? '').toString()

    let html = ''
    if (platform === 'youtube') {
      html = `
        <div class="card accent-red">
          <div><span class="tag">YOUTUBE</span></div>
          <h1>${safeText(contentObj?.title || title || '')}</h1>
          <h2 class="section-label">${getLocalizedText('TL;DR', ar, fr)}</h2>
          <p class="muted">${safeText(contentObj?.tldr || '')}</p>
          <h2 class="section-label">${getLocalizedText('Description', ar, fr)}</h2>
          <p>${safeText(contentObj?.description || '')}</p>
          ${Array.isArray(contentObj?.tags) ? `<h2 class="section-label">${getLocalizedText('Tags', ar, fr)}</h2><div>${contentObj.tags.map((tg: string)=>`<span class="chip">${tg}</span>`).join('')}</div>` : ''}
        </div>
      `
    } else if (platform === 'short_article') {
      html = `
        <div class="card accent-green">
          <div><span class="tag">SHORT ARTICLE</span></div>
          <h1>${safeText(contentObj?.title || title || '')}</h1>
          <h2 class="section-label">${getLocalizedText('TL;DR', ar, fr)}</h2>
          <p class="muted">${safeText(contentObj?.tldr || '')}</p>
          <h2 class="section-label">${getLocalizedText('Introduction', ar, fr)}</h2>
          <p>${safeText(contentObj?.intro || '')}</p>
          ${Array.isArray(contentObj?.takeaways) ? `<h2 class="section-label">${getLocalizedText('Key Takeaways', ar, fr)}</h2>${contentObj.takeaways.map((t: any)=>`<h3>${safeText(t.heading)}</h3><p>${safeText(t.content)}</p>`).join('')}`:''}
          <h2 class="section-label">${getLocalizedText('Conclusion', ar, fr)}</h2>
          <p>${safeText(contentObj?.conclusion || '')}</p>
        </div>
      `
    } else if (platform === 'long_article') {
      const sections = Array.isArray(contentObj?.sections) ? contentObj.sections : []
      html = `
        <div class="card accent-purple">
          <div><span class="tag">LONG ARTICLE</span></div>
          <h1>${safeText(contentObj?.title || title || '')}</h1>
          <h2 class="section-label">${getLocalizedText('TL;DR', ar, fr)}</h2>
          <p class="muted">${safeText(contentObj?.tldr || '')}</p>
          <h2 class="section-label">${getLocalizedText('Introduction', ar, fr)}</h2>
          <p>${safeText(contentObj?.introduction || '')}</p>
          ${sections.length ? `<h2 class="section-label">${getLocalizedText('Sections', ar, fr)}</h2>` : ''}
          ${sections.map((s: any)=>`<h3>${safeText(s.heading)}</h3><p>${safeText(s.content)}</p>`).join('')}
          <h2 class="section-label">${getLocalizedText('Conclusion', ar, fr)}</h2>
          <p>${safeText(contentObj?.conclusion || '')}</p>
        </div>
      `
    } else if (platform === 'twitter' || platform === 'telegram') {
      const posts = Array.isArray(contentObj) ? contentObj : (contentObj?.posts || [])
      html = `
        <div class="card ${platform==='twitter'?'accent-blue':'accent-teal'}">
          <div><span class="tag">${platform.toUpperCase()}</span></div>
          <h1>${platform === 'twitter' ? getLocalizedText('Tweet', ar, fr) : getLocalizedText('Post', ar, fr)}</h1>
          ${posts.map((p: string, i: number)=>`<h2 class="section-label">${platform === 'twitter' ? getLocalizedText('Tweet', ar, fr) : getLocalizedText('Post', ar, fr)} #${i+1}</h2><p>${safeText(p)}</p>`).join('')}
        </div>
      `
    } else {
      html = `<div class="card"><h1>${safeText(title || platform)}</h1><pre style="background:#f9fafb;color:#111827;border:1px solid #e5e7eb;border-radius:10px;padding:12px">${safeText(typeof content === 'string' ? content : JSON.stringify(content, null, 2))}</pre></div>`
    }

    // Render to PDF via Puppeteer Core + Chromium
    // Handle Vercel deployment vs local development
    let executablePath: string | undefined
    
    if (process.env.VERCEL) {
      // Vercel environment - use @sparticuz/chromium
      try {
        executablePath = await chromium.executablePath()
      } catch (error) {
        console.error('Failed to get Chromium executable path on Vercel:', error)
        return NextResponse.json({ success: false, error: 'Chromium not available on Vercel' }, { status: 500 })
      }
    } else {
      // Local development - try various Chrome paths
      const userPath = 'C://Program Files//Google//Chrome//Application//chrome.exe'
      if (process.platform === 'win32' && existsSync(userPath)) {
        executablePath = userPath
      }
      if (!executablePath && process.env.CHROMIUM_PATH && existsSync(process.env.CHROMIUM_PATH)) {
        executablePath = process.env.CHROMIUM_PATH
      }
      if (!executablePath) {
        try {
          const ep = await chromium.executablePath()
          if (ep && existsSync(ep)) executablePath = ep
        } catch {}
      }
      if (!executablePath) {
        const winCandidates = [
          'C://Program Files//Google//Chrome//Application//chrome.exe',
          'C://Program Files (x86)//Google//Chrome//Application//chrome.exe',
          'C://Program Files/Google/Chrome/Application/chrome.exe',
          'C://Program Files (x86)/Google/Chrome/Application/chrome.exe',
        ]
        const macCandidates = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
        const candidates = process.platform === 'win32' ? winCandidates : macCandidates
        for (const p of candidates) { if (existsSync(p)) { executablePath = p; break } }
      }
      if (!executablePath) {
        console.error('No Chrome/Chromium executable found. Set CHROMIUM_PATH env to your chrome.exe path.')
        return NextResponse.json({ success: false, error: 'Chrome/Chromium not found on server. Set CHROMIUM_PATH env to your Chrome path.' }, { status: 500 })
      }
    }

    const browser = await puppeteer.launch({
      args: process.env.VERCEL 
        ? [...chromium.args, '--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--disable-extensions', '--no-first-run', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding']
        : [...chromium.args, '--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu'],
      defaultViewport: {
        width: 1920,
        height: 1080,
        deviceScaleFactor: 1,
        hasTouch: false,
        isLandscape: true,
        isMobile: false
      },
      executablePath,
      headless: true,
    })
    const page = await browser.newPage()
    await page.setContent(`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>${css}</style></head><body dir="${dir}">${html}</body></html>`, { waitUntil: 'networkidle0' })
    const pdfBuffer = await page.pdf({ format: 'A4', printBackground: true, margin: { top: '20mm', bottom: '20mm', left: '15mm', right: '15mm' } })
    await browser.close()

    const filenameSafe = `${platform}_${Date.now()}.pdf`
    return new NextResponse(pdfBuffer as any, {
      status: 200,
      headers: {
        'Content-Type': 'application/pdf',
        'Content-Disposition': `attachment; filename="${filenameSafe}"`
      }
    })
  } catch (error) {
    console.error('PDF generation error:', error)
    return NextResponse.json({ success: false, error: 'Failed to generate PDF' }, { status: 500 })
  }
}


