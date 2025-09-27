# AI Insight Agent

A powerful AI-driven content generation platform that transforms transcript files into multichannel content across YouTube, Twitter, Telegram, and long-form articles. Built with Next.js frontend and Python backend, featuring real-time processing, analytics, and cloud storage integration.

## 🚀 Features

### Core Functionality
- **Multi-format Upload**: Support for VTT, SRT, TXT transcript files
- **AI-Powered Processing**: Advanced summarization and content generation using Groq AI models
- **Multichannel Content**: Generate content for YouTube, Twitter, Telegram, and long-form articles
- **Real-time Analytics**: Track processing statistics and performance metrics
- **Cloud Integration**: Wasabi S3 storage for file management
- **Vector Search**: Pinecone integration for content similarity and brand validation

### Technical Features
- **Modern UI**: Built with Next.js 14, React 18, and Tailwind CSS
- **Responsive Design**: Mobile-first approach with beautiful, modern interface
- **Real-time Updates**: Live processing status and progress tracking
- **File Management**: Upload, process, and download content with ease
- **Quality Control**: Duplicate detection and brand validation
- **Multi-language Support**: English and Arabic content generation

## 🏗️ Architecture

### Frontend (Next.js)
- **Framework**: Next.js 14 with App Router
- **UI Library**: React 18 with TypeScript
- **Styling**: Tailwind CSS with custom design system
- **Charts**: Recharts for analytics visualization
- **File Handling**: Formidable for file uploads

### Backend (Python)
- **API**: FastAPI for REST endpoints
- **AI/ML**: PyTorch, Transformers, Sentence Transformers
- **Database**: SQLite with SQLAlchemy
- **Cloud**: Boto3 for Wasabi S3 integration
- **Vector DB**: Pinecone for embeddings and similarity search

## 📋 Prerequisites

- **Node.js**: 18.x or higher
- **Python**: 3.11 or higher
- **Docker**: For containerized deployment
- **API Keys**: Groq, Pinecone, Wasabi S3

## 🛠️ Installation

### Option 1: Docker (Recommended)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd ai-insight-agent
   ```

2. **Configure environment**
   ```bash
   # Edit .env with your API keys
   ```

3. **Build and run with Docker**
   ```bash
   # Build the image
   docker build -t ai-insight-agent .

   # Run Next.js application
   docker run -p 3000:3000 ai-insight-agent nextjs

   # Run CLI tool
   docker run -it ai-insight-agent cli --help
   ```

### Option 2: Local Development

1. **Install Node.js dependencies**
   ```bash
   npm install
   ```

2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the application**
   ```bash
   # Copy and edit .env

   ```

4. **Start the development server**
   ```bash
   # Terminal 1: Start Next.js
   npm run dev

   ```

## ⚙️ Configuration

### API Keys Setup


```

### Environment Variables


```env
NEXT_PUBLIC_API_URL=http://localhost:8000
GROQ_API_KEY=your_groq_key
WASABI_ACCESS_KEY=your_wasabi_key
WASABI_SECRET_KEY=your_wasabi_secret
PINECONE_API_KEY=your_pinecone_key
```

## 🚀 Usage

### Web Interface

1. **Access the application**: Navigate to `http://localhost:3000`
2. **Upload files**: Drag and drop transcript files (VTT, SRT, TXT)
3. **Process content**: Click "Process" to generate multichannel content
4. **View analytics**: Monitor processing statistics and performance
5. **Download content**: Access generated content in the gallery

### CLI Interface

```bash
#watch and process
python cli/main.py run 
# Process a single file
python cli/main.py process --file transcript.txt

# Process all files in a directory
python cli/main.py process --directory ./uploads

# Watch for new files
python cli/main.py watch --directory ./uploads

# Generate specific content types
python cli/main.py generate --type youtube --file transcript.txt
```



## 📁 Project Structure

```
ai-insight-agent/
├── app/                    # Next.js app directory
│   ├── api/               # API routes
│   ├── globals.css        # Global styles
│   ├── layout.tsx         # Root layout
│   └── page.tsx           # Home page
├── components/            # React components
│   ├── layout/           # Layout components
│   └── sections/         # Page sections
├── cli/                   # Python CLI tools
├── core/                  # Core Python modules
├── generators/            # Content generators
├── processors/            # File processors
├── services/              # External services
├── quality/               # Quality control
├── config/                # Configuration files
├── data/                  # Database and data files
├── uploads/               # Upload directory
└── tests/                 # Test files
```









## 📊 Monitoring

### Health Checks

- **Web Interface**: `http://localhost:3000/api/health`
- **Docker Health**: Built-in Docker health checks
- **Logs**: Check `file_watcher.log` for processing logs

### Analytics

The application provides real-time analytics including:
- Processing statistics
- Content generation metrics
- File upload/download tracking
- Error rates and performance data







---

