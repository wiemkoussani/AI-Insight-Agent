#!/usr/bin/env python3
"""
Pinecone client for vector database operations
Handles index management and vector operations for content embeddings
"""

import os
import logging
import time
from typing import Dict, Any, List, Optional
from pinecone import Pinecone, ServerlessSpec
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class PineconeClient:
    """Client for Pinecone vector database operations"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.pc = None
        self.indexes = {}
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Pinecone client"""
        try:
            api_key = os.getenv('PINECONE_API_KEY')
            if not api_key:
                raise ValueError("PINECONE_API_KEY not found in environment variables")
            
            self.pc = Pinecone(api_key=api_key)
            logger.info("Pinecone client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Pinecone client: {e}")
            raise
    
    def create_or_connect_index(self, index_name: str, dimension: int = 4096, 
                               metric: str = "cosine") -> Any:
        """Create or connect to a Pinecone index"""
        try:
            # Check if index exists
            existing_indexes = [idx.name for idx in self.pc.list_indexes()]
            
            if index_name not in existing_indexes:
                logger.info(f"Creating Pinecone index: {index_name}")
                self.pc.create_index(
                    name=index_name,
                    dimension=dimension,
                    metric=metric,
                    spec=ServerlessSpec(
                        cloud="aws",
                        region="us-east-1"
                    )
                )
                
                # Wait for index to be ready
                self._wait_for_index_ready(index_name)
            
            # Connect to index
            index = self.pc.Index(index_name)
            self.indexes[index_name] = index
            
            logger.info(f"Connected to Pinecone index: {index_name}")
            return index
            
        except Exception as e:
            logger.error(f"Failed to create/connect to index {index_name}: {e}")
            raise
    
    def _wait_for_index_ready(self, index_name: str, max_wait: int = 120):
        """Wait for index to be ready"""
        wait_time = 0
        while wait_time < max_wait:
            try:
                index_info = self.pc.describe_index(index_name)
                if index_info.status['ready']:
                    logger.info(f"Index {index_name} is ready")
                    return
            except Exception as e:
                logger.warning(f"Waiting for index {index_name} to be ready: {e}")
            
            time.sleep(5)
            wait_time += 5
        
        raise Exception(f"Index {index_name} did not become ready within {max_wait} seconds")
    
    def get_index(self, index_name: str) -> Any:
        """Get existing index connection"""
        if index_name not in self.indexes:
            return self.create_or_connect_index(index_name)
        return self.indexes[index_name]
    
    def upsert_vectors(self, index_name: str, vectors: List[Dict[str, Any]], 
                      namespace: str = "") -> bool:
        """Upsert vectors to index"""
        try:
            index = self.get_index(index_name)
            
            # Split into chunks if needed (Pinecone limit is 100)
            chunk_size = 100
            for i in range(0, len(vectors), chunk_size):
                chunk = vectors[i:i + chunk_size]
                index.upsert(vectors=chunk, namespace=namespace)
            
            logger.info(f"Upserted {len(vectors)} vectors to {index_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to upsert vectors to {index_name}: {e}")
            return False
    
    def query_vectors(self, index_name: str, vector: List[float], 
                     top_k: int = 10, namespace: str = "",
                     filter_dict: Optional[Dict] = None,
                     include_metadata: bool = True) -> Dict[str, Any]:
        """Query vectors from index"""
        try:
            index = self.get_index(index_name)
            
            result = index.query(
                vector=vector,
                top_k=top_k,
                namespace=namespace,
                filter=filter_dict,
                include_metadata=include_metadata
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to query vectors from {index_name}: {e}")
            return {}
    
    def delete_vectors(self, index_name: str, ids: List[str], 
                      namespace: str = "") -> bool:
        """Delete vectors from index"""
        try:
            index = self.get_index(index_name)
            index.delete(ids=ids, namespace=namespace)
            
            logger.info(f"Deleted {len(ids)} vectors from {index_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete vectors from {index_name}: {e}")
            return False
    
    def get_index_stats(self, index_name: str) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            index = self.get_index(index_name)
            stats = index.describe_index_stats()
            
            return {
                'total_vector_count': stats.total_vector_count,
                'dimension': stats.dimension,
                'index_fullness': stats.index_fullness,
                'namespaces': dict(stats.namespaces) if hasattr(stats, 'namespaces') else {}
            }
            
        except Exception as e:
            logger.error(f"Failed to get stats for {index_name}: {e}")
            return {}
    
    def list_indexes(self) -> List[str]:
        """List all available indexes"""
        try:
            return [idx.name for idx in self.pc.list_indexes()]
        except Exception as e:
            logger.error(f"Failed to list indexes: {e}")
            return []
    
    def delete_index(self, index_name: str) -> bool:
        """Delete an index"""
        try:
            self.pc.delete_index(index_name)
            if index_name in self.indexes:
                del self.indexes[index_name]
            
            logger.info(f"Deleted index: {index_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete index {index_name}: {e}")
            return False

# Default indexes configuration
DEFAULT_INDEXES = {
    'brand-embeddings': {
        'dimension': 4096,
        'metric': 'cosine'
    },
    'content-embeddings': {
        'dimension': 4096, 
        'metric': 'cosine'
    }
}

def initialize_default_indexes(config: Dict[str, Any]) -> Dict[str, Any]:
    """Initialize default Pinecone indexes"""
    try:
        client = PineconeClient(config)
        indexes = {}
        
        for index_name, index_config in DEFAULT_INDEXES.items():
            index = client.create_or_connect_index(
                index_name=index_name,
                dimension=index_config['dimension'],
                metric=index_config['metric']
            )
            indexes[index_name] = index
        
        logger.info("Default Pinecone indexes initialized")
        return indexes
        
    except Exception as e:
        logger.error(f"Failed to initialize default indexes: {e}")
        return {}

if __name__ == "__main__":
    # Test the Pinecone client
    import json
    
    try:
        with open('config/config.json', 'r') as f:
            config = json.load(f)
        
        client = PineconeClient(config)
        
        # Test creating/connecting to brand embeddings index
        index = client.create_or_connect_index("brand-embeddings")
        
        # Get stats
        stats = client.get_index_stats("brand-embeddings")
        print(f"Index stats: {stats}")
        
        print("Pinecone client test completed successfully")
        
    except Exception as e:
        print(f"Pinecone client test failed: {e}")