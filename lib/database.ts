// Type declarations for better-sqlite3
interface BetterSqlite3Database {
  exec(sql: string): void
  prepare(sql: string): BetterSqlite3Statement
  pragma(pragma: string): any
  close(): void
}

interface BetterSqlite3Statement {
  run(...params: any[]): BetterSqlite3RunResult
  get(...params: any[]): any
  all(...params: any[]): any[]
}

interface BetterSqlite3RunResult {
  changes: number
  lastInsertRowid: number | bigint
}

// Simple type declaration to avoid import issues
const DatabaseConstructor = require('better-sqlite3') as any
import { join } from 'path'
import { existsSync, mkdirSync } from 'fs'

interface Statistics {
  total_jobs: number
  completed_jobs: number
  active_jobs: number
  total_content: number
  content_by_platform: Record<string, number>
  recent_activity: Array<[string, number]>
}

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

export default class DatabaseManager {
  private db: BetterSqlite3Database | null = null
  private dbPath: string

  constructor() {
    // Use the same database path as the original Python app
    this.dbPath = join(process.cwd(), 'data', 'content.db')
  }

  async init() {
    try {
      // Ensure data directory exists
      const dataDir = join(process.cwd(), 'data')
      if (!existsSync(dataDir)) {
        mkdirSync(dataDir, { recursive: true })
      }

      // Initialize database with proper Unicode support
      this.db = new DatabaseConstructor(this.dbPath, {
        // Enable foreign keys
        foreignKeys: true,
        // Remove encoding option - let SQLite handle it naturally
      })
      
      // Set SQLite pragmas for better Unicode and performance
      this.db!.pragma('encoding = "UTF-8"')
      this.db!.pragma('journal_mode = WAL')
      this.db!.pragma('synchronous = NORMAL')
      this.db!.pragma('temp_store = MEMORY')
      this.db!.pragma('cache_size = -64000') // 64MB cache
      
      // Create tables if they don't exist (matching the original schema)
      this.createTables()
      
      console.log('Database initialized successfully with Unicode support')
    } catch (error) {
      console.error('Database initialization failed:', error)
      throw error
    }
  }

  private createTables() {
    if (!this.db) return

    try {
      // Jobs table with proper Unicode collation
      this.db.exec(`
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY,
          transcript_path TEXT NOT NULL COLLATE NOCASE,
          status TEXT NOT NULL DEFAULT 'pending',
          error_log TEXT,
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
      `)

      // Content outputs table - don't create if it already exists with different schema
      // The existing table was created by Python code with different constraints
      this.db.exec(`
        CREATE TABLE IF NOT EXISTS content_outputs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          job_id TEXT NOT NULL,
          platform TEXT NOT NULL,
          content TEXT NOT NULL,
          pinecone_id TEXT,
          brand_score REAL,
          status TEXT DEFAULT 'pending',
          generation_time REAL,
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          content_hash TEXT,
          UNIQUE(job_id, platform),
          FOREIGN KEY (job_id) REFERENCES jobs (id)
        )
      `)

      // Create indexes for better performance
      this.db.exec(`
        CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status);
        CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs (created_at);
        CREATE INDEX IF NOT EXISTS idx_content_job_id ON content_outputs (job_id);
        CREATE INDEX IF NOT EXISTS idx_content_platform ON content_outputs (platform);
        CREATE INDEX IF NOT EXISTS idx_content_created_at ON content_outputs (created_at);
      `)
    } catch (error) {
      console.error('Error creating tables:', error)
      // Continue even if table creation fails - tables might already exist
    }
  }

  async getStatistics(): Promise<Statistics> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      // Total jobs = only completed jobs (excluding sample files)
      const totalJobs = this.db.prepare(`
        SELECT COUNT(*) as count FROM jobs 
        WHERE status = 'completed'
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
      `).get() as { count: number }
      
      // Completed jobs (excluding sample files) - same as total jobs now
      const completedJobs = this.db.prepare(`
        SELECT COUNT(*) as count FROM jobs 
        WHERE status = ? 
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
      `).get('completed') as { count: number }

      // Active jobs = pending + processing (excluding sample files)
      const activeJobs = this.db.prepare(`
        SELECT COUNT(*) as count FROM jobs 
        WHERE status IN ('pending', 'processing')
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
      `).get() as { count: number }
      
      // Total content (excluding sample files)
      const totalContent = this.db.prepare(`
        SELECT COUNT(*) as count 
        FROM content_outputs c
        JOIN jobs j ON c.job_id = j.id
        WHERE j.transcript_path NOT LIKE '%sample_podcast%'
        AND j.transcript_path NOT LIKE '%tech_interview%'
      `).get() as { count: number }
      
      // Content by platform (excluding sample files)
      const contentByPlatform = this.db.prepare(`
        SELECT platform, COUNT(*) as count 
        FROM content_outputs c
        JOIN jobs j ON c.job_id = j.id
        WHERE j.transcript_path NOT LIKE '%sample_podcast%'
        AND j.transcript_path NOT LIKE '%tech_interview%'
        GROUP BY platform
      `).all() as Array<{ platform: string; count: number }>
      
      // Recent activity (last 7 days, excluding sample files)
      const recentActivity = this.db.prepare(`
        SELECT DATE(created_at) as date, COUNT(*) as count 
        FROM jobs 
        WHERE created_at >= datetime('now', '-7 days')
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
        GROUP BY DATE(created_at)
        ORDER BY date
      `).all() as Array<{ date: string; count: number }>

      return {
        total_jobs: totalJobs.count,
        completed_jobs: completedJobs.count,
        active_jobs: activeJobs.count,
        total_content: totalContent.count,
        content_by_platform: contentByPlatform.reduce((acc, item) => {
          acc[item.platform] = item.count
          return acc
        }, {} as Record<string, number>),
        recent_activity: recentActivity.map(item => [item.date, item.count])
      }
    } catch (error) {
      console.error('Error fetching statistics:', error)
      throw error
    }
  }

  async getAllContentOutputs(): Promise<ContentItem[]> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const query = `
        SELECT DISTINCT c.id, c.job_id, c.platform, c.content, c.brand_score, 
               c.generation_time, c.created_at, j.transcript_path, j.created_at as job_created
        FROM content_outputs c
        JOIN jobs j ON c.job_id = j.id
        WHERE j.status = 'completed'
        AND j.transcript_path NOT LIKE '%sample_podcast%'
        AND j.transcript_path NOT LIKE '%tech_interview%'
        GROUP BY c.id, c.platform, c.job_id
        ORDER BY j.created_at DESC, c.platform
      `
      
      const results = this.db.prepare(query).all() as ContentItem[]
      
      // Return content exactly as stored - don't convert it
      return results.map(item => ({
        ...item,
        content: item.content // Keep original content without String() conversion
      }))
    } catch (error) {
      console.error('Error fetching content outputs:', error)
      throw error
    }
  }

  async insertJob(transcriptPath: string, status: string = 'pending', errorMessage?: string, jobId?: string): Promise<string> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      // Generate job ID if not provided
      if (!jobId) {
        const timestamp = Date.now()
        const crypto = require('crypto')
        const hash = crypto.createHash('md5').update(`${transcriptPath}_${timestamp}`).digest('hex')
        jobId = hash.substring(0, 12)
      }

      const stmt = this.db.prepare(`
        INSERT INTO jobs (id, transcript_path, status, error_log)
        VALUES (?, ?, ?, ?)
      `)
      
      // Ensure all text content is properly handled
      const result = stmt.run(
        jobId, 
        this.ensureProperUnicode(transcriptPath), 
        status, 
        errorMessage ? this.ensureProperUnicode(errorMessage) : null
      )
      return jobId!
    } catch (error) {
      console.error('Error inserting job:', error)
      throw error
    }
  }

  async insertContentOutput(
    jobId: string, 
    platform: string, 
    content: string, 
    brandScore?: number, 
    generationTime?: number
  ): Promise<number> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      // First try to delete existing content for this job/platform combination
      const deleteStmt = this.db.prepare(`
        DELETE FROM content_outputs WHERE job_id = ? AND platform = ?
      `)
      deleteStmt.run(jobId, platform)
      
      // Then insert new content with all required fields
      const stmt = this.db.prepare(`
        INSERT INTO content_outputs (job_id, platform, content, pinecone_id, brand_score, status, generation_time, content_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
      `)
      
      // Generate content hash for duplicate detection
      const crypto = require('crypto')
      const contentHash = crypto.createHash('sha256').update(content).digest('hex')
      
      const result = stmt.run(
        jobId, 
        platform, 
        content, // Don't process this - store as-is
        null, // pinecone_id - will be set later if needed
        brandScore || null, 
        'completed', // Set status to completed for generated content
        generationTime || null,
        contentHash
      )
      return result.lastInsertRowid as number
    } catch (error) {
      console.error('Error inserting content output:', error)
      throw error
    }
  }

  async updateJobStatus(jobId: string, status: string, errorMessage?: string): Promise<void> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const stmt = this.db.prepare(`
        UPDATE jobs 
        SET status = ?, error_log = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
      `)
      
      stmt.run(
        status, 
        errorMessage ? this.ensureProperUnicode(errorMessage) : null, 
        jobId
      )
    } catch (error) {
      console.error('Error updating job status:', error)
      throw error
    }
  }

  async getJobsByFile(transcriptPath: string): Promise<any[]> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const query = `
        SELECT id, transcript_path, status, error_log, created_at, updated_at
        FROM jobs 
        WHERE transcript_path = ?
        ORDER BY created_at DESC
      `
      
      const results = this.db.prepare(query).all(this.ensureProperUnicode(transcriptPath)) as any[]
      
      // Ensure all text fields are properly decoded
      return results.map(job => ({
        ...job,
        transcript_path: String(job.transcript_path || ''),
        error_log: job.error_log ? String(job.error_log) : null
      }))
    } catch (error) {
      console.error('Error fetching jobs by file:', error)
      throw error
    }
  }

  async getContentOutputsByJob(jobId: string): Promise<any[]> {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const query = `
        SELECT id, job_id, platform, content, brand_score, generation_time, created_at
        FROM content_outputs 
        WHERE job_id = ?
        ORDER BY platform
      `
      
      const results = this.db.prepare(query).all(jobId) as any[]
      
      // Return content exactly as stored
      return results.map(output => ({
        ...output,
        content: output.content // Don't convert - keep as-is
      }))
    } catch (error) {
      console.error('Error fetching content outputs by job:', error)
      throw error
    }
  }

  private ensureProperUnicode(text: any): string {
    if (text === null || text === undefined) return ''
    
    // If it's already a string, return as-is
    if (typeof text === 'string') return text
    
    // If it's an object, stringify it with proper Unicode support
    if (typeof text === 'object') {
      return JSON.stringify(text, null, 0) // No pretty printing for storage
    }
    
    return String(text)
  }

  close() {
    if (this.db) {
      this.db.close()
      this.db = null
    }
  }
}