const Database = require('better-sqlite3')
const { join } = require('path')
const { existsSync, mkdirSync } = require('fs')

class DatabaseManager {
  constructor() {
    this.db = null
    this.dbPath = join(process.cwd(), 'data', 'content.db')
  }

  async init() {
    try {
      // Ensure data directory exists
      const dataDir = join(process.cwd(), 'data')
      if (!existsSync(dataDir)) {
        mkdirSync(dataDir, { recursive: true })
      }

      // Initialize database
      this.db = new Database(this.dbPath)
      
      // Create tables if they don't exist (matching the original schema)
      this.createTables()
      
      // Insert sample data if database is empty
      this.insertSampleData()
      
      console.log('Database initialized successfully')
    } catch (error) {
      console.error('Database initialization failed:', error)
      throw error
    }
  }

  createTables() {
    if (!this.db) return

    // Jobs table
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        transcript_path TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        error_log TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
      )
    `)

    // Content outputs table
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS content_outputs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT NOT NULL,
        platform TEXT NOT NULL,
        content TEXT NOT NULL,
        pinecone_id TEXT,
        brand_score REAL,
        generation_time INTEGER,
        content_hash TEXT,
        status TEXT DEFAULT 'pending',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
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
  }

  insertSampleData() {
    if (!this.db) return

    // Check if we already have data
    const jobCount = this.db.prepare('SELECT COUNT(*) as count FROM jobs').get()
    if (jobCount.count > 0) return

    // Skip inserting sample data to avoid showing sample files in content gallery
    console.log('Skipping sample data insertion to avoid showing sample files in content gallery')
    return

    // Insert sample jobs
    const insertJob = this.db.prepare(`
      INSERT INTO jobs (id, transcript_path, status, created_at)
      VALUES (?, ?, ?, ?)
    `)

    const insertContent = this.db.prepare(`
      INSERT OR REPLACE INTO content_outputs (job_id, platform, content, brand_score, generation_time, created_at)
      VALUES (?, ?, ?, ?, ?, ?)
    `)

    // Sample job 1
    const job1Id = 'sample_podcast_001'
    insertJob.run(job1Id, 'transcripts/sample_podcast.txt', 'completed', '2024-01-15 10:30:00')

    // Sample content for job 1
    insertContent.run(job1Id, 'twitter', JSON.stringify({
      tweets: [
        "Just finished an amazing podcast about AI and machine learning! The insights on neural networks were mind-blowing. #AI #MachineLearning #TechTalk",
        "Key takeaway from today's podcast: AI isn't replacing humans, it's augmenting our capabilities. The future is collaborative! #FutureOfWork #AI",
        "The discussion on ethical AI really got me thinking. We need responsible development practices more than ever. #EthicalAI #ResponsibleTech"
      ]
    }), 0.85, 12, '2024-01-15 10:35:00')

    insertContent.run(job1Id, 'telegram', JSON.stringify({
      posts: [
        "Podcast Summary: AI & Machine Learning Deep Dive\n\nJust wrapped up an incredible discussion about the latest developments in AI and machine learning. The conversation covered everything from neural network architectures to practical applications in real-world scenarios.\n\nKey highlights:\n• Neural network optimization techniques\n• Real-world AI implementation challenges\n• Future trends in machine learning\n\nThis is definitely worth a listen for anyone interested in the cutting edge of technology!",
        "Ethical AI Discussion\n\nThe ethical implications of AI development were a major focus of today's podcast. We explored how to build AI systems that are not only powerful but also responsible and fair.\n\nImportant points covered:\n• Bias detection and mitigation\n• Transparency in AI decision-making\n• Regulatory considerations\n• The role of developers in ethical AI\n\nA must-listen for anyone working in or interested in AI development!"
      ]
    }), 0.92, 15, '2024-01-15 10:36:00')

    insertContent.run(job1Id, 'youtube', JSON.stringify({
      title: "AI & Machine Learning: The Future is Here | Podcast Deep Dive",
      description: "In this comprehensive discussion, we explore the latest developments in AI and machine learning. From neural network architectures to ethical considerations, this podcast covers everything you need to know about the current state of AI technology.\n\nTimestamps:\n00:00 - Introduction\n05:30 - Neural Network Fundamentals\n15:45 - Real-world Applications\n25:20 - Ethical AI Discussion\n35:10 - Future Trends\n45:00 - Q&A Session\n\n#AI #MachineLearning #Technology #Podcast #Innovation",
      tags: ["AI", "Machine Learning", "Technology", "Podcast", "Innovation", "Neural Networks", "Ethical AI", "Future Tech"]
    }), 0.88, 18, '2024-01-15 10:37:00')

    insertContent.run(job1Id, 'short_article', JSON.stringify({
      title: "The AI Revolution: How Machine Learning is Transforming Industries",
      content: "Artificial Intelligence and machine learning are no longer futuristic concepts—they're here, and they're transforming industries at an unprecedented pace. From healthcare to finance, from transportation to entertainment, AI is reshaping how we work, live, and interact with technology.\n\nIn a recent podcast discussion, experts highlighted the key developments driving this transformation. Neural network architectures have become more sophisticated, enabling breakthroughs in natural language processing, computer vision, and predictive analytics.\n\nHowever, with great power comes great responsibility. The conversation emphasized the critical importance of ethical AI development, including bias detection, transparency in decision-making, and the need for regulatory frameworks that keep pace with technological advancement.\n\nAs we look to the future, the potential for AI to augment human capabilities rather than replace them offers exciting possibilities for collaborative innovation across all sectors."
    }), 0.90, 20, '2024-01-15 10:38:00')

    insertContent.run(job1Id, 'long_article', JSON.stringify({
      title: "The Comprehensive Guide to AI and Machine Learning: From Fundamentals to Future Applications",
      content: "Artificial Intelligence (AI) and Machine Learning (ML) represent one of the most significant technological revolutions of our time. This comprehensive exploration delves into the current state of these technologies, their practical applications, and the ethical considerations that must guide their development.\n\n## The Foundation of Modern AI\n\nMachine learning, a subset of artificial intelligence, has evolved dramatically over the past decade. The development of deep learning architectures, particularly neural networks, has enabled computers to perform tasks that were once considered exclusively human domains.\n\nNeural networks, inspired by the structure of the human brain, consist of interconnected nodes (neurons) that process information through weighted connections. These networks can learn patterns from data, making them incredibly powerful tools for tasks ranging from image recognition to natural language processing.\n\n## Real-World Applications\n\nThe practical applications of AI and ML are vast and growing. In healthcare, machine learning algorithms are being used to diagnose diseases, predict patient outcomes, and accelerate drug discovery. In finance, AI systems analyze market trends, detect fraudulent transactions, and optimize trading strategies.\n\nTransportation is being revolutionized by autonomous vehicles, while the entertainment industry uses AI for content recommendation, music composition, and even scriptwriting. The possibilities seem limitless, but they also raise important questions about the future of work and human agency.\n\n## The Ethical Imperative\n\nAs AI systems become more powerful and pervasive, the ethical implications of their development and deployment become increasingly critical. Bias in AI systems can perpetuate and amplify existing social inequalities. Transparency in AI decision-making is essential for building trust and ensuring accountability.\n\nRegulatory frameworks must evolve to address these challenges while fostering innovation. The role of developers in creating ethical AI systems cannot be overstated—every decision in the development process has ethical implications.\n\n## Looking Forward\n\nThe future of AI and ML is not about replacing humans but augmenting human capabilities. The most successful applications will be those that enhance human creativity, decision-making, and problem-solving rather than simply automating existing processes.\n\nAs we continue to push the boundaries of what's possible with AI, we must remain committed to developing these technologies responsibly, ensuring they serve the common good and contribute to a more equitable and sustainable future.\n\n## Conclusion\n\nThe AI revolution is here, and it's transforming every aspect of our lives. By understanding both the potential and the challenges of these technologies, we can work together to create a future where AI serves humanity's best interests. The key is to approach this transformation with both excitement and caution, embracing the possibilities while remaining vigilant about the risks.\n\nAs we move forward, the conversation about AI and ML must continue to evolve, incorporating diverse perspectives and ensuring that the benefits of these technologies are shared by all members of society."
    }), 0.95, 25, '2024-01-15 10:39:00')

    // Sample job 2
    const job2Id = 'tech_interview_002'
    insertJob.run(job2Id, 'transcripts/tech_interview.txt', 'completed', '2024-01-16 14:20:00')

    // Sample content for job 2
    insertContent.run(job2Id, 'twitter', JSON.stringify({
      tweets: [
        "Just had an incredible tech interview! The discussion about cloud architecture and microservices was absolutely fascinating. #CloudComputing #TechInterview",
        "💭 One thing that really stood out: the importance of scalability in modern applications. Great insights on distributed systems! #Scalability #DistributedSystems",
        "The future of software development is clearly in the cloud. Exciting times ahead for developers! #SoftwareDevelopment #CloudFirst"
      ]
    }), 0.82, 10, '2024-01-16 14:25:00')

    insertContent.run(job2Id, 'telegram', JSON.stringify({
      posts: [
        "**Tech Interview Insights: Cloud Architecture Deep Dive**\n\nJust wrapped up an incredible tech interview focused on cloud architecture and modern development practices. The discussion was absolutely fascinating and highlighted key trends shaping the industry.\n\nKey highlights:\n• Cloud-first approach is fundamental\n• Microservices architecture benefits\n• Scalability planning strategies\n• Distributed systems complexity\n\n#CloudComputing #TechInterview #Architecture",
        "**Modern Development Practices**\n\nThe conversation emphasized how cloud-native applications are changing software development. Breaking down monolithic applications into manageable services is crucial for scalability.\n\nImportant points:\n• Planning for growth from day one\n• Designing systems for increasing loads\n• Understanding distributed systems\n• Improving developer productivity\n\n#SoftwareDevelopment #Microservices #Scalability",
        "**The Future of Software Development**\n\nWe're living in an exciting time for software development. The tools and technologies available today enable us to build more robust, scalable, and maintainable applications than ever before.\n\nWhat are your thoughts on current cloud architecture trends?\n\n#FutureOfTech #CloudFirst #DeveloperExperience"
      ]
    }), 0.89, 16, '2024-01-16 14:26:00')

    insertContent.run(job2Id, 'youtube', JSON.stringify({
      title: "Cloud Architecture & Modern Development: Tech Interview Insights",
      description: "In this comprehensive tech interview, we explore the latest trends in cloud architecture and modern software development practices. From microservices to scalability considerations, this discussion covers everything developers need to know about building cloud-native applications.\n\nKey Topics Covered:\n• Cloud-first development approach\n• Microservices architecture benefits\n• Scalability planning strategies\n• Distributed systems design\n• Developer experience optimization\n\nPerfect for developers, architects, and anyone interested in modern software development practices.\n\n#CloudComputing #SoftwareDevelopment #TechInterview #Microservices #Scalability",
      tldr: "Master cloud architecture and modern development practices with insights from industry experts",
      tags: ["Cloud Computing", "Software Development", "Tech Interview", "Microservices", "Scalability", "Architecture", "Developer Experience"]
    }), 0.87, 14, '2024-01-16 14:27:00')

    insertContent.run(job2Id, 'short_article', JSON.stringify({
      title: "Cloud Architecture Mastery: Key Insights from Tech Industry Leaders",
      tldr: "Discover the essential cloud architecture strategies and modern development practices that are reshaping the software industry.",
      intro: "The software development landscape is undergoing a fundamental transformation, driven by cloud-first approaches and modern architectural patterns. In a recent tech interview with industry leaders, we uncovered the key strategies and practices that are defining the future of software development.",
      takeaways: [
        {
          heading: "Cloud-First Development Strategy",
          content: "The shift towards cloud-native applications represents more than just a technological trend—it's a fundamental change in how we approach software architecture. Organizations that embrace cloud-first development from the beginning are seeing significant advantages in scalability, maintainability, and cost-effectiveness."
        },
        {
          heading: "Microservices Architecture Benefits",
          content: "Breaking down monolithic applications into smaller, manageable services is crucial for modern software development. Microservices enable teams to work independently, scale components individually, and adopt different technologies as needed, leading to more flexible and maintainable systems."
        },
        {
          heading: "Scalability Planning from Day One",
          content: "Planning for growth from the very beginning is essential for long-term success. This involves designing systems that can handle increasing loads gracefully, implementing proper monitoring and alerting, and building in the flexibility to adapt to changing requirements."
        }
      ],
      conclusion: "The future of software development lies in embracing cloud-first approaches, microservices architecture, and proactive scalability planning. By implementing these strategies, development teams can build more robust, flexible, and maintainable applications that can adapt to the ever-changing demands of the digital landscape."
    }), 0.91, 18, '2024-01-16 14:28:00')

    insertContent.run(job2Id, 'long_article', JSON.stringify({
      title: "The Complete Guide to Cloud Architecture and Modern Software Development: Strategies, Implementation, and Future Trends",
      tldr: "Master the art of cloud architecture and modern software development through proven strategies, practical implementation techniques, and forward-thinking approaches that deliver scalable, maintainable applications.",
      introduction: "The software development industry is experiencing a paradigm shift that is fundamentally changing how we build, deploy, and maintain applications. Cloud architecture and modern development practices are no longer optional—they are essential for organizations that want to remain competitive in today's fast-paced digital landscape. This comprehensive guide explores the strategies, implementation techniques, and future trends that are shaping the future of software development.",
      sections: [
        {
          heading: "The Foundation of Cloud-First Development",
          content: "Cloud-first development represents a fundamental shift in how organizations approach software architecture and deployment. This approach prioritizes cloud-native solutions from the beginning of the development process, rather than treating cloud migration as an afterthought. The benefits of this approach include improved scalability, reduced infrastructure management overhead, and enhanced developer productivity. Organizations that adopt cloud-first strategies early are better positioned to take advantage of emerging technologies and market opportunities.",
          case_study: "A Fortune 500 e-commerce company successfully migrated to a cloud-first architecture, reducing infrastructure costs by 40% while improving application performance by 60% and enabling rapid scaling during peak shopping seasons.",
          key_quote: "Cloud-first isn't just about technology—it's about fundamentally reimagining how we build and deliver software solutions.",
          highlights: ["Early cloud adoption", "Reduced infrastructure overhead", "Enhanced developer productivity", "Improved scalability"]
        },
        {
          heading: "Microservices Architecture: Building Scalable Systems",
          content: "Microservices architecture has emerged as the preferred approach for building large-scale, maintainable applications. By breaking down monolithic applications into smaller, independent services, organizations can achieve better scalability, fault tolerance, and team autonomy. Each microservice can be developed, deployed, and scaled independently, allowing teams to work in parallel and adopt different technologies as needed. However, implementing microservices requires careful planning around service boundaries, data consistency, and inter-service communication.",
          case_study: "A leading fintech company implemented microservices architecture across their payment processing platform, reducing deployment time from weeks to hours and enabling independent scaling of different service components based on demand.",
          key_quote: "Microservices enable organizations to scale not just their applications, but their development teams and processes as well.",
          highlights: ["Independent service development", "Improved fault tolerance", "Team autonomy", "Technology diversity"]
        },
        {
          heading: "Scalability Planning and Performance Optimization",
          content: "Effective scalability planning requires a proactive approach that considers both current needs and future growth. This involves implementing horizontal scaling strategies, optimizing database performance, and building in monitoring and alerting systems. Performance optimization should be considered throughout the development process, not just as an afterthought. This includes implementing caching strategies, optimizing database queries, and using content delivery networks (CDNs) to improve user experience.",
          case_study: "A social media platform implemented comprehensive scalability planning, enabling them to handle 10x traffic growth during viral events while maintaining sub-second response times and 99.9% uptime.",
          key_quote: "Scalability is not just about handling more users—it's about maintaining performance and reliability as you grow.",
          highlights: ["Horizontal scaling strategies", "Database optimization", "Performance monitoring", "CDN implementation"]
        },
        {
          heading: "The Future of Software Development: Emerging Trends and Technologies",
          content: "The future of software development is being shaped by emerging technologies and evolving practices. Serverless computing, edge computing, and artificial intelligence are becoming integral parts of modern application architecture. The rise of low-code and no-code platforms is democratizing software development, while DevOps practices continue to evolve with new tools and methodologies. Organizations must stay ahead of these trends to remain competitive and deliver value to their users.",
          case_study: "A healthcare technology company integrated AI and edge computing into their patient monitoring platform, reducing data processing time by 80% while improving accuracy and enabling real-time decision making.",
          key_quote: "The organizations that will thrive in the future are those that can adapt to and leverage emerging technologies effectively.",
          highlights: ["Serverless computing adoption", "Edge computing integration", "AI-powered applications", "Low-code platforms"]
        }
      ],
      conclusion: "The transformation of software development through cloud architecture and modern practices represents both an opportunity and a challenge for organizations worldwide. By embracing cloud-first development, implementing microservices architecture, and planning for scalability from the beginning, organizations can build more robust, flexible, and maintainable applications. The future belongs to those who can adapt to these changes while maintaining focus on delivering value to users and stakeholders. As we continue to evolve in this digital age, the principles of modern software development will remain constant: build for scale, plan for change, and always prioritize user value."
    }), 0.93, 22, '2024-01-16 14:29:00')

    console.log('Sample data inserted successfully')
  }

  async getStatistics() {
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
      `).get()
      
      // Completed jobs (excluding sample files) - same as total jobs now
      const completedJobs = this.db.prepare(`
        SELECT COUNT(*) as count FROM jobs 
        WHERE status = ? 
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
      `).get('completed')

      // Active jobs = pending + processing (excluding sample files)
      const activeJobs = this.db.prepare(`
        SELECT COUNT(*) as count FROM jobs 
        WHERE status IN ('pending', 'processing')
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
      `).get()
      
      // Total content (excluding sample files)
      const totalContent = this.db.prepare(`
        SELECT COUNT(*) as count 
        FROM content_outputs c
        JOIN jobs j ON c.job_id = j.id
        WHERE j.transcript_path NOT LIKE '%sample_podcast%'
        AND j.transcript_path NOT LIKE '%tech_interview%'
      `).get()
      
      // Content by platform (excluding sample files)
      const contentByPlatform = this.db.prepare(`
        SELECT platform, COUNT(*) as count 
        FROM content_outputs c
        JOIN jobs j ON c.job_id = j.id
        WHERE j.transcript_path NOT LIKE '%sample_podcast%'
        AND j.transcript_path NOT LIKE '%tech_interview%'
        GROUP BY platform
      `).all()
      
      // Recent activity (last 7 days, excluding sample files)
      const recentActivity = this.db.prepare(`
        SELECT DATE(created_at) as date, COUNT(*) as count 
        FROM jobs 
        WHERE created_at >= datetime('now', '-7 days')
        AND transcript_path NOT LIKE '%sample_podcast%'
        AND transcript_path NOT LIKE '%tech_interview%'
        GROUP BY DATE(created_at)
        ORDER BY date
      `).all()

      return {
        total_jobs: totalJobs.count,
        completed_jobs: completedJobs.count,
        active_jobs: activeJobs.count,
        total_content: totalContent.count,
        content_by_platform: contentByPlatform.reduce((acc, item) => {
          acc[item.platform] = item.count
          return acc
        }, {}),
        recent_activity: recentActivity.map(item => [item.date, item.count])
      }
    } catch (error) {
      console.error('Error fetching statistics:', error)
      throw error
    }
  }

  async getAllContentOutputs() {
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
      
      const results = this.db.prepare(query).all()
      return results
    } catch (error) {
      console.error('Error fetching content outputs:', error)
      throw error
    }
  }

  async insertJob(transcriptPath, status = 'pending', errorMessage, jobId = null) {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      // Generate job ID if not provided
      if (!jobId) {
        const timestamp = Date.now()
        const hash = require('crypto').createHash('md5').update(`${transcriptPath}_${timestamp}`).digest('hex')
        jobId = hash.substring(0, 12)
      }

      const stmt = this.db.prepare(`
        INSERT INTO jobs (id, transcript_path, status, error_log)
        VALUES (?, ?, ?, ?)
      `)
      
      const result = stmt.run(jobId, transcriptPath, status, errorMessage || null)
      return jobId
    } catch (error) {
      console.error('Error inserting job:', error)
      throw error
    }
  }

  async insertContentOutput(jobId, platform, content, brandScore, generationTime) {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const stmt = this.db.prepare(`
        INSERT OR REPLACE INTO content_outputs (job_id, platform, content, brand_score, generation_time)
        VALUES (?, ?, ?, ?, ?)
      `)
      
      const result = stmt.run(jobId, platform, content, brandScore || null, generationTime || null)
      return result.lastInsertRowid
    } catch (error) {
      console.error('Error inserting content output:', error)
      throw error
    }
  }

  async updateJobStatus(jobId, status, errorMessage) {
    if (!this.db) {
      throw new Error('Database not initialized')
    }

    try {
      const stmt = this.db.prepare(`
        UPDATE jobs 
        SET status = ?, error_log = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
      `)
      
      stmt.run(status, errorMessage || null, jobId)
    } catch (error) {
      console.error('Error updating job status:', error)
      throw error
    }
  }

  async getJobsByFile(transcriptPath) {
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
      
      const results = this.db.prepare(query).all(transcriptPath)
      return results
    } catch (error) {
      console.error('Error fetching jobs by file:', error)
      throw error
    }
  }

  async getContentOutputsByJob(jobId) {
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
      
      const results = this.db.prepare(query).all(jobId)
      return results
    } catch (error) {
      console.error('Error fetching content outputs by job:', error)
      throw error
    }
  }

  close() {
    if (this.db) {
      this.db.close()
      this.db = null
    }
  }
}

module.exports = DatabaseManager
