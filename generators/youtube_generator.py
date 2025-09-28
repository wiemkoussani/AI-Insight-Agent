#!/usr/bin/env python3
"""
Clean YouTube Content Generator using Groq API
Creates essential metadata only: title, description, tldr, tags
Simplified JSON output without bloat
"""

import json
import logging
import time
from typing import Dict, Any, Optional, List
from groq import Groq

logger = logging.getLogger(__name__)

class YouTubeGenerator:
    def __init__(self, config: Dict[str, Any] , language: str = None):
        """Initialize the YouTube content generator"""
        self.config = config
        self.client = Groq(api_key=config['groq']['api_key'])
        
        self.max_retries = config['processing']['max_retries']
        self.retry_delay = config['processing']['retry_delay']
        # Language-specific model selection
        if language == "arabic" and "arabic" in config:
         self.primary_model = config['arabic']['models']['youtube']
         self.fallback_models = config['arabic']['fallback_models']['youtube']
        else:
         self.primary_model = config['groq']['models']['youtube']
         self.fallback_models = config['groq']['fallback_models']['youtube']
        
    def _create_youtube_prompt(self, summary: Dict[str, Any], transcript: str) -> str:
        """Create prompt for YouTube metadata generation"""
        language_instruction = "Respond in the same language as the input transcript."
        return f"""You are an expert YouTube content strategist. Based on the following transcript summary and content, create compelling YouTube metadata.

TRANSCRIPT SUMMARY:
{json.dumps(summary, indent=2)}

FULL TRANSCRIPT (for context):
{transcript[:2000]}... [truncated]

LANGUAGE: {language_instruction}
CRITICAL: You MUST respond with ONLY valid JSON. No additional text before or after the JSON.

Please generate YouTube-optimized metadata in exactly this JSON format:

{{
    "title": "Compelling, SEO-optimized title under 60 characters",
    "description": "Detailed YouTube description with key points, value propositions, and engaging content that encourages viewers to watch and subscribe. Include relevant keywords naturally and provide context about what viewers will learn or gain from watching this video.",
    "tldr": "Quick 1-2 sentence hook that captures the core value and makes viewers want to click. Should answer 'What will I get from watching this?' in the most compelling way possible.",
    "tags": ["relevant", "seo", "keywords", "for", "discovery"]
}}

Requirements:
1. Title: Under 60 characters, compelling and SEO-optimized
2. Description: 300-800 characters, engaging and informative
3. TL;DR: 1-2 sentences (max 150 characters) that serve as an instant hook - think of it as your elevator pitch that makes people stop scrolling and click. Should highlight the main benefit, insight, or transformation viewers will get.
4. Tags: 5-10 relevant keywords for discoverability
5. Focus on click-through rate optimization
6. Include value propositions in the description
7. Use keywords naturally throughout
8. Make content that encourages engagement
9. IMPORTANT: All content (title, description, tldr, tags) must be in the SAME LANGUAGE as the input transcript
10. If the transcript is in Arabic, all output must be in Arabic
11. If the transcript is in French, all output must be in French
12. If the transcript is in English, all output must be in English

TL;DR EXAMPLES (English):
- "Learn 3 proven strategies that increased my productivity by 300% in just 30 days."
- "The psychology trick that makes people instantly trust you - backed by science."
- "Why everything you know about [topic] is wrong, and what actually works."

RESPOND WITH ONLY THE JSON OBJECT - NO OTHER TEXT."""

    def _call_groq_api(self, prompt: str, model: str, retries: int = 0) -> Optional[str]:
        """Make API call to Groq with retry logic"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a YouTube SEO expert. Always respond with valid JSON format as requested. No explanations, no markdown - ONLY the JSON object."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=1500,
                top_p=0.9
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Groq API call failed with model {model} (attempt {retries + 1}): {e}")
            
            if retries < self.max_retries:
                wait_time = self.retry_delay * (2 ** retries)
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
                return self._call_groq_api(prompt, model, retries + 1)
            else:
                logger.error(f"Max retries ({self.max_retries}) exceeded for model {model}")
                return None
                
    def _call_groq_with_fallback(self, prompt: str, models: List[str]) -> Optional[str]:
        """Try multiple models in order until one succeeds"""
        for model in models:
            logger.info(f"Trying model: {model}")
            response = self._call_groq_api(prompt, model)
            if response:
                return response
            logger.warning(f"Model {model} failed, trying next fallback")
        return None
                
    def _parse_youtube_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse and validate the YouTube content response"""
        try:
            # Extract JSON from response
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                logger.error("No JSON found in YouTube response")
                return None
                
            json_str = response[json_start:json_end]
            youtube_content = json.loads(json_str)
            
            # Validate required fields
            required_fields = ['title', 'description', 'tldr', 'tags']
            for field in required_fields:
                if field not in youtube_content:
                    logger.warning(f"Missing required field: {field}")
                    # Provide defaults
                    if field == 'title':
                        youtube_content[field] = "Engaging Content You Need to See"
                    elif field == 'description':
                        youtube_content[field] = "Discover valuable insights and actionable information in this comprehensive video. Learn something new and expand your knowledge on this important topic."
                    elif field == 'tldr':
                        youtube_content[field] = "Quick insights that will change how you think about this topic."
                    elif field == 'tags':
                        youtube_content[field] = ["content", "education", "insights", "valuable", "learning"]
            
            # Ensure title length is within limits
            max_title_length = self.config['content_generation']['youtube']['max_title_length']
            if len(youtube_content.get('title', '')) > max_title_length:
                youtube_content['title'] = youtube_content['title'][:max_title_length].rstrip()
                
            # Ensure description length is within limits  
            max_desc_length = self.config['content_generation']['youtube']['max_description_length']
            if len(youtube_content.get('description', '')) > max_desc_length:
                youtube_content['description'] = youtube_content['description'][:max_desc_length].rstrip()
                
            # Ensure TL;DR length is within limits (max 150 characters)
            max_tldr_length = 150
            if len(youtube_content.get('tldr', '')) > max_tldr_length:
                youtube_content['tldr'] = youtube_content['tldr'][:max_tldr_length].rstrip()
                
            # Limit number of tags
            max_tags = self.config['content_generation']['youtube']['max_tags']
            if len(youtube_content.get('tags', [])) > max_tags:
                youtube_content['tags'] = youtube_content['tags'][:max_tags]
            elif len(youtube_content.get('tags', [])) < 3:
                # Ensure minimum tags
                current_tags = youtube_content.get('tags', [])
                default_tags = ["content", "education", "insights", "learning", "valuable"]
                while len(current_tags) < 5 and len(current_tags) < len(default_tags):
                    if default_tags[len(current_tags)] not in current_tags:
                        current_tags.append(default_tags[len(current_tags)])
                youtube_content['tags'] = current_tags
                
            logger.info("Successfully parsed YouTube metadata")
            return youtube_content
            
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in YouTube response: {e}")
            logger.debug(f"Response content: {response}")
            return self._create_fallback_content()
        except Exception as e:
            logger.error(f"Error parsing YouTube response: {e}")
            return self._create_fallback_content()
    
    def _create_fallback_content(self) -> Dict[str, Any]:
        """Create fallback content when parsing fails"""
        logger.info("Creating fallback YouTube content")
        
        return {
            "title": "Essential Insights You Need to Know",
            "description": "Discover valuable insights and practical information that can make a real difference. This content provides actionable knowledge and fresh perspectives on important topics. Learn something new and gain valuable understanding that you can apply right away.",
            "tldr": "Transform your understanding with actionable insights you can use immediately.",
            "tags": ["insights", "education", "learning", "valuable", "content", "knowledge", "practical", "actionable"]
        }
            
    def generate(self, summary: Dict[str, Any], transcript: str) -> Optional[Dict[str, Any]]:
        """Generate YouTube-optimized metadata from transcript summary"""
        try:
            logger.info("Generating YouTube metadata...")
            
            prompt = self._create_youtube_prompt(summary, transcript)
            
            # Try primary model first, then fallbacks
            models_to_try = [self.primary_model] + self.fallback_models
            response = self._call_groq_with_fallback(prompt, models_to_try)
            
            if not response:
                logger.error("Failed to get response from any model for YouTube content")
                return self._create_fallback_content()
                
            youtube_content = self._parse_youtube_response(response)
            
            if youtube_content:
                logger.info("Successfully generated YouTube metadata")
                return youtube_content
            else:
                logger.error("Failed to parse YouTube content response, using fallback")
                return self._create_fallback_content()
                
        except Exception as e:
            logger.error(f"YouTube content generation failed: {e}")
            return self._create_fallback_content()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Test functionality not implemented in this version")
        print("Import and use YouTubeGenerator class")
    else:
        print("Usage: python clean_youtube_generator.py test")
        print("Or import and use YouTubeGenerator class")