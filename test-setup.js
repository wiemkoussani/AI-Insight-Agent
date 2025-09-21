#!/usr/bin/env node

const Database = require('./lib/database')
const fs = require('fs')
const path = require('path')

async function testSetup() {
  console.log('🧪 Testing AI Insight Agent setup...')
  
  try {
    // Test database initialization
    console.log('📊 Testing database...')
    const db = new Database()
    await db.init()
    
    const stats = await db.getStatistics()
    console.log('✅ Database working:', stats)
    
    const content = await db.getAllContentOutputs()
    console.log('✅ Content loaded:', content.length, 'items')
    
    db.close()
    
    // Test file structure
    console.log('📁 Checking file structure...')
    const requiredFiles = [
      'package.json',
      'next.config.js',
      'tailwind.config.js',
      'app/layout.tsx',
      'app/page.tsx',
      'components/layout/Sidebar.tsx',
      'lib/database.js'
    ]
    
    for (const file of requiredFiles) {
      if (fs.existsSync(file)) {
        console.log(`✅ ${file} exists`)
      } else {
        console.log(`❌ ${file} missing`)
      }
    }
    
    console.log('🎉 Setup test completed successfully!')
    console.log('')
    console.log('To start the application:')
    console.log('  npm run dev')
    console.log('')
    console.log('Or use the start script:')
    console.log('  node start.js')
    
  } catch (error) {
    console.error('❌ Setup test failed:', error.message)
    process.exit(1)
  }
}

testSetup()
