#!/usr/bin/env python3
"""
Clean Twitter Content Generator using Groq API
Creates 20 individual tweets (10 transcript-based + 10 general interest)
Simplified JSON output with no bloat
"""

import json
import logging
import time
import re
from typing import Dict, Any, Optional, List
from groq import Groq

logger = logging.getLogger(__name__)

class TwitterGenerator:
    def __init__(self, config: Dict[str, Any], language: str = None):
        """Initialize the Twitter content generator"""
        self.config = config
        self.client = Groq(api_key=config['groq']['api_key'])
        
        self.max_retries = config['processing']['max_retries']
        self.retry_delay = config['processing']['retry_delay']
        self.max_tweet_length = config['content_generation']['twitter']['max_tweet_length']
        # Language-specific model selection
        if language == "arabic" and "arabic" in config:
         self.primary_model = config['arabic']['models']['twitter']
         self.fallback_models = config['arabic']['fallback_models']['twitter']
        else:
         self.primary_model = config['groq']['models']['twitter']
         self.fallback_models = config['groq']['fallback_models']['twitter']
        
    def _create_twitter_prompt(self, summary: Dict[str, Any], transcript: str) -> str:
        """Create prompt for generating 20 individual tweets"""
        language_instruction = "Respond in the same language as the input transcript."
        return f"""You are an expert Twitter content creator. Based on the transcript summary and content, create exactly 20 individual tweets.

TRANSCRIPT SUMMARY:
{json.dumps(summary, indent=2)}

FULL TRANSCRIPT (for context):
{transcript[:2000]}... [truncated]

LANGUAGE: {language_instruction}
CRITICAL: You MUST respond with ONLY valid JSON. No additional text before or after the JSON.

Create exactly 20 tweets in this JSON format:

{{
    "tweets": [
        "Tweet 1: Insight directly from the transcript content...",
        "Tweet 2: Another key point from the transcript...",
        "Tweet 3: Third transcript-based insight...",
        "Tweet 4: Fourth transcript insight...",
        "Tweet 5: Fifth transcript point...",
        "Tweet 6: Sixth transcript insight...",
        "Tweet 7: Seventh transcript point...",
        "Tweet 8: Eighth transcript insight...",
        "Tweet 9: Ninth transcript point...",
        "Tweet 10: Tenth transcript insight...",
        "Tweet 11: General interest topic related to the theme...",
        "Tweet 12: Broader industry insight...",
        "Tweet 13: Educational tip for the audience...",
        "Tweet 14: Thought-provoking question...",
        "Tweet 15: Industry trend observation...",
        "Tweet 16: Practical advice for followers...",
        "Tweet 17: Motivational insight...",
        "Tweet 18: Future prediction or trend...",
        "Tweet 19: Call to action for engagement...",
        "Tweet 20: Closing thought or summary..."
    ]
}}

Requirements:
1. EXACTLY 20 tweets total
2. First 10 tweets: Direct insights from the transcript content
3. Last 10 tweets: General interest topics related to the theme
4. Each tweet under {self.max_tweet_length} characters
5. Make tweets engaging and valuable
6. Include relevant hashtags naturally in the tweet text
7. Focus on actionable insights and engaging content
8. IMPORTANT: All content must be in the SAME LANGUAGE as the input transcript
9. If the transcript is in Arabic, all tweets must be in Arabic
10. If the transcript is in French, all tweets must be in French
11. If the transcript is in English, all tweets must be in English

RESPOND WITH ONLY THE JSON OBJECT - NO OTHER TEXT."""

    def _call_groq_api(self, prompt: str, model: str, retries: int = 0) -> Optional[str]:
        """Make API call to Groq with retry logic"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a Twitter expert. You MUST respond with ONLY valid JSON format. No explanations, no markdown, no additional text - ONLY the JSON object with exactly 20 tweets."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.8,
                max_tokens=3000,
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

    def _clean_json_response(self, response: str) -> str:
        """Clean and prepare the response for JSON parsing"""
        # Remove any markdown formatting
        response = re.sub(r'```json\s*', '', response)
        response = re.sub(r'```\s*$', '', response)
        
        # Remove any leading/trailing whitespace
        response = response.strip()
        
        # Find JSON boundaries
        json_start = response.find('{')
        if json_start == -1:
            logger.error("No opening brace found in response")
            return response
        
        # Count braces to find the matching closing brace
        brace_count = 0
        json_end = -1
        
        for i, char in enumerate(response[json_start:], json_start):
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0:
                    json_end = i + 1
                    break
        
        if json_end == -1:
            logger.error("No matching closing brace found")
            return response
        
        clean_json = response[json_start:json_end]
        
        # Fix common JSON issues
        clean_json = re.sub(r',\s*}', '}', clean_json)  # Remove trailing commas before }
        clean_json = re.sub(r',\s*]', ']', clean_json)  # Remove trailing commas before ]
        
        return clean_json
                
    def _parse_twitter_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse and validate the Twitter response"""
        try:
            logger.debug(f"Raw response: {response}")
            
            # Clean the response
            clean_json = self._clean_json_response(response)
            logger.debug(f"Cleaned JSON: {clean_json}")
            
            # Parse JSON
            twitter_content = json.loads(clean_json)
            
            # Validate structure
            if 'tweets' not in twitter_content:
                logger.error("No 'tweets' field found in response")
                return None
                
            tweets = twitter_content['tweets']
            if not isinstance(tweets, list):
                logger.error("'tweets' field is not a list")
                return None
                
            # Clean and validate tweets
            cleaned_tweets = []
            for i, tweet in enumerate(tweets):
                if isinstance(tweet, str):
                    tweet_text = tweet.strip()
                    
                    # Ensure length limits
                    if len(tweet_text) > self.max_tweet_length:
                        tweet_text = tweet_text[:self.max_tweet_length-3] + "..."
                        
                    if len(tweet_text) > 10:  # Only keep meaningful tweets
                        cleaned_tweets.append(tweet_text)
                else:
                    logger.warning(f"Tweet {i} is not a string, skipping")
                    
            # Ensure we have exactly 20 tweets
            if len(cleaned_tweets) < 20:
                logger.warning(f"Only got {len(cleaned_tweets)} tweets, padding to 20")
                # Add fallback tweets to reach 20
                while len(cleaned_tweets) < 20:
                    fallback_tweet = f"Valuable insight #{len(cleaned_tweets) + 1} about the topic discussed."
                    cleaned_tweets.append(fallback_tweet)
            elif len(cleaned_tweets) > 20:
                logger.info(f"Got {len(cleaned_tweets)} tweets, trimming to 20")
                cleaned_tweets = cleaned_tweets[:20]
                
            # Return clean structure
            return {"tweets": cleaned_tweets}
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            logger.error(f"Failed JSON content: {response}")
            return self._create_fallback_tweets()
            
        except Exception as e:
            logger.error(f"Error parsing Twitter response: {e}")
            return self._create_fallback_tweets()
    
    def _create_fallback_tweets(self) -> Dict[str, Any]:
        """Create fallback tweets when parsing fails"""
        logger.info("Creating fallback Twitter content")
        
        fallback_tweets = [
            "Here's an interesting insight worth sharing with everyone.",
            "This perspective really changes how we think about things.",
            "The data shows some fascinating trends emerging.",
            "Innovation happens when we challenge conventional thinking.",
            "Quality insights make all the difference in understanding.",
            "Focus on what truly matters for long-term success.",
            "Building expertise requires consistent learning and practice.",
            "Excellence comes from attention to detail and dedication.",
            "Looking deeper reveals patterns others might miss.",
            "Great ideas emerge from thoughtful analysis and creativity.",
            "Growth mindset opens up unlimited possibilities for improvement.",
            "Creative solutions often come from unexpected perspectives.",
            "Speed and efficiency matter in today's competitive landscape.",
            "Global trends shape local opportunities in surprising ways.",
            "The right tools can dramatically improve productivity and outcomes.",
            "Continuous learning is the key to staying relevant and valuable.",
            "Engaging content creates meaningful connections with audiences.",
            "Success requires both strategic thinking and tactical execution.",
            "Value creation should be the focus of every business decision.",
            "Clear communication prevents misunderstandings and builds trust."
        ]
        
        return {"tweets": fallback_tweets}
            
    def generate(self, summary: Dict[str, Any], transcript: str) -> Optional[Dict[str, Any]]:
        """Generate 20 individual tweets from transcript summary"""
        try:
            logger.info("Generating 20 individual tweets...")
            
            prompt = self._create_twitter_prompt(summary, transcript)
            
            # Try primary model first, then fallbacks
            models_to_try = [self.primary_model] + self.fallback_models
            response = self._call_groq_with_fallback(prompt, models_to_try)
            
            if not response:
                logger.error("Failed to get response from any model for Twitter content")
                return self._create_fallback_tweets()
                
            twitter_content = self._parse_twitter_response(response)
            
            if twitter_content and len(twitter_content.get('tweets', [])) == 20:
                logger.info("Successfully generated 20 tweets")
                return twitter_content
            else:
                logger.error("Failed to generate proper Twitter content, using fallback")
                return self._create_fallback_tweets()
                
        except Exception as e:
            logger.error(f"Twitter content generation failed: {e}")
            return self._create_fallback_tweets()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Test functionality not implemented in this version")
        print("Import and use TwitterGenerator class")
    else:
        print("Usage: python clean_twitter_generator.py test")
        print("Or import and use TwitterGenerator class")