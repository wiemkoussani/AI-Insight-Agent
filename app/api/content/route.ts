import { NextResponse } from 'next/server'
import Database from '@/lib/database'

export async function GET() {
  try {
    const db = new Database()
    await db.init()

    const content = await db.getAllContentOutputs()

    return NextResponse.json({ 
      success: true, 
      data: content 
    })

  } catch (error) {
    console.error('Content fetch error:', error)
    return NextResponse.json({ 
      success: false, 
      error: 'Failed to fetch content' 
    }, { status: 500 })
  }
}
