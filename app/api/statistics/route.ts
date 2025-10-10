import { NextResponse } from 'next/server'
import Database from '@/lib/database'

export async function GET() {
  try {
    const db = new Database()
    await db.init()

    const stats = await db.getStatistics()

    return NextResponse.json({ 
      success: true, 
      data: stats 
    })

  } catch (error) {
    console.error('Statistics error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Failed to fetch statistics' 
    }, { status: 500 })
  }
}
