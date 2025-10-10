import streamlit as st
import weaviate
from weaviate.classes.config import Configure, Property, DataType
from weaviate.classes.query import MetadataQuery
from groq import Groq
from sentence_transformers import SentenceTransformer
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize session state
if 'client' not in st.session_state:
    st.session_state.client = None
if 'groq_client' not in st.session_state:
    st.session_state.groq_client = None
if 'embedding_model' not in st.session_state:
    st.session_state.embedding_model = None
if 'collection' not in st.session_state:
    st.session_state.collection = None

st.set_page_config(page_title="RAG Assistant", page_icon="🤖", layout="wide")

st.title("🤖 Weaviate RAG Assistant with Groq")
st.markdown("Upload articles and ask questions using hybrid search + Groq generation")

# Sidebar for configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # Get API keys from env or user input
    default_groq_key = os.getenv("GROQ_API_KEY", "")
    default_weaviate_url = os.getenv("WEAVIATE_URL", "http://localhost:8080")
    
    groq_api_key = st.text_input("Groq API Key", value=default_groq_key, type="password")
    weaviate_url = st.text_input("Weaviate URL", value=default_weaviate_url)
    
    if st.button("🔌 Connect", type="primary"):
        if not groq_api_key:
            st.error("⚠️ Groq API Key is required!")
        else:
            try:
                # Initialize Groq client
                st.session_state.groq_client = Groq(api_key=groq_api_key)
                
                # Load embedding model (Hugging Face)
                with st.spinner("Loading embedding model..."):
                    st.session_state.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                
                # FIXED: Connect to Weaviate - use direct connection instead of local
                st.session_state.client = weaviate.WeaviateClient(
                    connection_params=weaviate.connect.ConnectionParams.from_url(
                        weaviate_url, grpc_port=50051
                    )
                )
                st.session_state.client.connect()
                
                # Create or get collection
                collection_name = "Articles"
                
                if st.session_state.client.collections.exists(collection_name):
                    st.session_state.collection = st.session_state.client.collections.get(collection_name)
                    st.info(f"📚 Using existing collection: {collection_name}")
                else:
                    # FIXED: Create collection with proper configuration
                    st.session_state.collection = st.session_state.client.collections.create(
                        name=collection_name,
                        # Remove vectorizer_config since we're providing our own vectors
                        properties=[
                            Property(name="title", data_type=DataType.TEXT),
                            Property(name="content", data_type=DataType.TEXT),
                        ]
                    )
                    st.info(f"📖 Created new collection: {collection_name}")
                
                st.success("✅ Connected successfully!")
                st.info("🤗 Using Hugging Face sentence-transformers for embeddings")
                
            except Exception as e:
                st.error(f"❌ Connection failed: {str(e)}")
                st.code("""
# To run Weaviate locally with Docker:
docker run -d -p 8080:8080 -p 50051:50051 \\
  -e ENABLE_API_BASED_FUNCTIONS=true \\
  -e ENABLE_MODULES=text2vec-openai \\
  cr.weaviate.io/semitechnologies/weaviate:latest
""")

    st.markdown("---")
    st.markdown("### 📊 Status")
    if st.session_state.client:
        st.success("🟢 Weaviate Connected")
    else:
        st.error("🔴 Weaviate Disconnected")
    
    if st.session_state.groq_client:
        st.success("🟢 Groq Connected")
    else:
        st.error("🔴 Groq Disconnected")
        
    if st.session_state.embedding_model:
        st.success("🟢 Embedding Model Loaded")
    else:
        st.error("🔴 Embedding Model Not Loaded")

# Main content area
tab1, tab2 = st.tabs(["📄 Add Articles", "💬 Ask Questions"])

with tab1:
    st.header("Add Articles to Knowledge Base")
    
    num_articles = st.number_input("Number of articles to add", min_value=1, max_value=10, value=3)
    
    articles = []
    for i in range(num_articles):
        with st.expander(f"📰 Article {i+1}", expanded=(i==0)):
            title = st.text_input(f"Title {i+1}", key=f"title_{i}", placeholder="Enter article title...")
            content = st.text_area(f"Content {i+1}", height=200, key=f"content_{i}", placeholder="Enter article content...")
            if title and content:
                articles.append({"title": title, "content": content})
    
    if st.button("➕ Add Articles to Weaviate", type="primary"):
        if st.session_state.client is None:
            st.error("⚠️ Please connect to Weaviate first (in the sidebar)")
        elif st.session_state.embedding_model is None:
            st.error("⚠️ Embedding model not loaded. Please connect first.")
        elif not articles:
            st.warning("⚠️ Please add at least one article with title and content")
        else:
            try:
                progress_bar = st.progress(0)
                status_text = st.empty()
                added_count = 0
                
                for idx, article in enumerate(articles):
                    status_text.text(f"Processing article {idx+1}/{len(articles)}: {article['title']}")
                    
                    # Generate embedding using Hugging Face model
                    text_to_embed = f"{article['title']} {article['content']}"
                    embedding = st.session_state.embedding_model.encode(text_to_embed).tolist()
                    
                    # FIXED: Insert into Weaviate with vector
                    try:
                        st.session_state.collection.data.insert(
                            properties={
                                "title": article["title"],
                                "content": article["content"]
                            },
                            vector=embedding
                        )
                        added_count += 1
                    except Exception as insert_error:
                        st.error(f"Failed to insert article {idx+1}: {str(insert_error)}")
                        continue
                    
                    progress_bar.progress((idx + 1) / len(articles))
                
                status_text.empty()
                progress_bar.empty()
                if added_count > 0:
                    st.success(f"✅ Successfully added {added_count} articles!")
                else:
                    st.error("❌ Failed to add any articles")
                
            except Exception as e:
                st.error(f"❌ Error adding articles: {str(e)}")

with tab2:
    st.header("Ask Questions")
    
    query = st.text_input("🔍 Enter your question:", placeholder="What would you like to know?")
    
    col1, col2, col3 = st.columns([2, 2, 3])
    with col1:
        alpha = st.slider("Hybrid Search Alpha", 0.0, 1.0, 0.75, 0.05, 
                         help="0 = keyword only, 1 = vector only, 0.5 = balanced")
    with col2:
        num_results = st.number_input("Results", 1, 10, 3)
    with col3:
        model = st.selectbox("Groq Model", 
                            ["llama-3.3-70b-versatile", 
                             "llama-3.1-70b-versatile", 
                             "mixtral-8x7b-32768",
                             "llama-3.1-8b-instant"])
    
    if st.button("🚀 Search & Generate Answer", type="primary"):
        if st.session_state.client is None or st.session_state.groq_client is None:
            st.error("⚠️ Please connect to Weaviate and Groq first (sidebar)")
        elif st.session_state.embedding_model is None:
            st.error("⚠️ Embedding model not loaded")
        elif not query:
            st.warning("⚠️ Please enter a question")
        else:
            try:
                with st.spinner("🔍 Searching knowledge base..."):
                    # Generate query embedding
                    query_vector = st.session_state.embedding_model.encode(query).tolist()
                    
                    # FIXED: Perform hybrid search with proper parameters
                    response = st.session_state.collection.query.hybrid(
                        query=query,
                        query_properties=["title", "content"],
                        vector=query_vector,
                        alpha=alpha,
                        limit=num_results,
                        return_metadata=MetadataQuery(score=True, distance=True)
                    )
                    
                    # Display search results
                    st.subheader("🔍 Retrieved Context")
                    context_parts = []
                    
                    if not response.objects or len(response.objects) == 0:
                        st.warning("⚠️ No articles found. Please add some articles first.")
                    else:
                        for i, obj in enumerate(response.objects):
                            score = obj.metadata.score if obj.metadata and obj.metadata.score else 0
                            with st.expander(f"📄 Result {i+1}: {obj.properties['title']} (Score: {score:.3f})", expanded=(i==0)):
                                st.markdown(f"**Title:** {obj.properties['title']}")
                                st.markdown(f"**Content:**")
                                st.write(obj.properties['content'])
                            context_parts.append(f"Title: {obj.properties['title']}\nContent: {obj.properties['content']}")
                        
                        # Generate answer using Groq
                        st.subheader("🤖 AI Generated Answer")
                        with st.spinner("💭 Generating answer with Groq..."):
                            context = "\n\n---\n\n".join(context_parts)
                            
                            prompt = f"""You are a helpful AI assistant. Based on the provided context from articles, answer the user's question accurately and concisely.

Context from knowledge base:
{context}

User Question: {query}

Instructions:
- Answer based ONLY on the provided context
- If the answer is not in the context, say "I don't have enough information in the knowledge base to answer this question."
- Be specific and cite which article(s) you're referencing
- Keep your answer clear and concise

Answer:"""
                            
                            completion = st.session_state.groq_client.chat.completions.create(
                                model=model,
                                messages=[
                                    {"role": "system", "content": "You are a helpful assistant that answers questions based only on the provided context."},
                                    {"role": "user", "content": prompt}
                                ],
                                temperature=0.3,
                                max_tokens=1024,
                                top_p=0.9
                            )
                            
                            answer = completion.choices[0].message.content
                            st.markdown(answer)
                            
                            # Show model info
                            st.caption(f"Model: {model} | Temperature: 0.3")
                        
            except Exception as e:
                st.error(f"❌ Error: {str(e)}")
                # Only show full exception in debug mode
                if st.checkbox("Show detailed error"):
                    st.exception(e)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center'>
    <p>💡 <b>Tips:</b></p>
    <ul style='text-align: left; display: inline-block;'>
        <li>Alpha = 0.0: Pure keyword/BM25 search (exact matches)</li>
        <li>Alpha = 1.0: Pure vector/semantic search (meaning-based)</li>
        <li>Alpha = 0.5-0.75: Balanced hybrid search (recommended)</li>
    </ul>
</div>
""", unsafe_allow_html=True)