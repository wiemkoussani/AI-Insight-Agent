#!/usr/bin/env python3
"""
Complete Fixed Telegram Generator with all original functionality plus fixes
"""
import json
import logging
import time
import re
import unicodedata
from typing import Dict, Any, Optional, List
from groq import Groq

logger = logging.getLogger(__name__)

class TelegramGenerator:
    def __init__(self, config: Dict[str, Any], language: str = None):
        """Initialize the telegram generator"""
        self.config = config
        self.client = Groq(api_key=config['groq']['api_key'])
        # Language-specific model selection
        if language == "arabic" and "arabic" in config:
         self.primary_model = config['arabic']['models']['telegram']
         self.fallback_models = config['arabic']['fallback_models']['telegram']
        else:
         self.primary_model = config['groq']['models']['telegram']
         self.fallback_models = config['groq']['fallback_models']['telegram']
        self.max_retries = config['processing']['max_retries']
        self.retry_delay = config['processing']['retry_delay']

    def _normalize_unicode_text(self, text: str) -> str:
        """Normalize Unicode text to handle encoding issues"""
        try:
            # Normalize Unicode to composed form
            text = unicodedata.normalize('NFC', text)
            
            # Replace problematic Unicode characters with ASCII equivalents
            replacements = {
                '\u2013': '-',      # En dash
                '\u2014': '-',      # Em dash
                '\u2015': '-',      # Horizontal bar
                '\u2018': "'",      # Left single quotation mark
                '\u2019': "'",      # Right single quotation mark
                '\u201C': '"',      # Left double quotation mark
                '\u201D': '"',      # Right double quotation mark
                '\u2022': '*',      # Bullet
                '\u2026': '...',    # Horizontal ellipsis
                '\u00A0': ' ',      # Non-breaking space
                '\u00A9': '(c)',    # Copyright sign
                '\u00AE': '(R)',    # Registered sign
                '\u00B0': 'deg',    # Degree sign
                '\u00B1': '+-',     # Plus-minus sign
            }
            
            for unicode_char, replacement in replacements.items():
                text = text.replace(unicode_char, replacement)
            
            
            
            return text
            
        except Exception as e:
            logger.error(f"Error normalizing Unicode text: {e}")
            return text

    def _clean_json_response(self, response: str) -> str:
        """Clean the response string to fix JSON parsing issues"""
        try:
            # First normalize Unicode characters
            response = self._normalize_unicode_text(response)
            
            # Remove or replace control characters (except whitespace)
            response = ''.join(char for char in response if 
                             unicodedata.category(char)[0] != 'C' or char in '\n\r\t ')
            
            # Fix common JSON formatting issues
            response = re.sub(r'[\u0000-\u001F\u007F-\u009F]', '', response)  # Remove control chars
            response = re.sub(r'\\+n', '\\n', response)  # Fix multiple backslashes before n
            response = re.sub(r'\\+r', '\\r', response)  # Fix multiple backslashes before r
            response = re.sub(r'\\+t', '\\t', response)  # Fix multiple backslashes before t
            
            # Remove trailing commas before closing brackets/braces
            response = re.sub(r',(\s*[}\]])', r'\1', response)
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Error cleaning JSON response: {e}")
            return response

    def _extract_json_from_response(self, response: str) -> Optional[str]:
        """Extract JSON object from response text"""
        try:
            # Find JSON boundaries
            json_start = response.find('{')
            if json_start == -1:
                logger.error("No opening brace found in response")
                return None
            
            # Find matching closing brace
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
                return None
                
            json_str = response[json_start:json_end]
            return json_str
            
        except Exception as e:
            logger.error(f"Error extracting JSON: {e}")
            return None

    def _validate_telegram_content(self, content: Dict[str, Any]) -> bool:
        """Validate the structure and content of telegram posts"""
        try:
            if not isinstance(content, dict):
                logger.error("Content is not a dictionary")
                return False
                
            if 'posts' not in content:
                logger.error("No 'posts' key found")
                return False
                
            posts = content['posts']
            if not isinstance(posts, list):
                logger.error("Posts is not a list")
                return False
                
            if len(posts) == 0:
                logger.error("Posts list is empty")
                return False
                
            # Validate each post
            valid_posts = 0
            for i, post in enumerate(posts):
                if not isinstance(post, str):
                    logger.warning(f"Post {i} is not a string, skipping")
                    continue
                    
                if len(post.strip()) < 10:
                    logger.warning(f"Post {i} is too short, skipping")
                    continue
                    
                valid_posts += 1
                    
            if valid_posts == 0:
                logger.error("No valid posts found after validation")
                return False
                
            logger.info(f"Successfully validated {valid_posts} telegram posts")
            return True
            
        except Exception as e:
            logger.error(f"Error validating telegram content: {e}")
            return False

    def _create_telegram_prompt(self, summary: Dict[str, Any], transcript: str) -> str:
        """Create simplified, more reliable prompt for telegram content generation"""
        language_instruction = "Respond in the same language as the input transcript."
        # Clean inputs to prevent encoding issues
        try:
            transcript_clean = self._normalize_unicode_text(transcript[:2000])
        except Exception:
            transcript_clean = transcript[:2000]
        
        try:
            summary_clean = json.dumps(summary, ensure_ascii=True)
        except Exception:
            summary_clean = str(summary)
        
        return f"""Create 5 engaging Telegram posts based on this content.

SUMMARY: {summary_clean}

CONTENT: {transcript_clean}

LANGUAGE: {language_instruction}

RESPOND WITH ONLY THIS EXACT JSON FORMAT - NO OTHER TEXT:

{{
    "posts": [
        "Post 1 content here",
        "Post 2 content here", 
        "Post 3 content here",
        "Post 4 content here",
        "Post 5 content here"
    ]
}}

REQUIREMENTS:
- Each post: 150-250 words
- Use 2-3 emojis per post
- Include **bold** formatting
- Add 3-4 hashtags per post
- Make posts engaging and actionable
- Ask questions to encourage interaction
- Use only standard ASCII characters
- Valid JSON syntax only
- IMPORTANT: All content must be in the SAME LANGUAGE as the input transcript
- If the transcript is in Arabic, all posts must be in Arabic
- If the transcript is in French, all posts must be in French
- If the transcript is in English, all posts must be in English

RESPOND WITH ONLY THE JSON OBJECT."""

    def _call_groq_api(self, prompt: str, model: str, retries: int = 0) -> Optional[str]:
        """Make API call to Groq with comprehensive error handling"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a professional Telegram content creator. ALWAYS respond with valid JSON format. Use only ASCII characters and standard emojis. No explanations, no thinking tags, no extra text - ONLY the JSON object starting with { and ending with }."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=2500,
                top_p=0.9
            )
            
            content = response.choices[0].message.content.strip()
            
            # Remove any thinking tags or extra content
            if '<think>' in content:
                content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
                content = content.strip()
            
            # Extract JSON portion only
            json_start = content.find('{')
            json_end = content.rfind('}') + 1
            
            if json_start >= 0 and json_end > json_start:
                content = content[json_start:json_end]
            
            # Basic validation that response looks like JSON
            if not (content.startswith('{') and content.endswith('}')):
                logger.warning(f"Response doesn't look like JSON: {content[:100]}...")
                return None
                
            return content
            
        except Exception as e:
            error_msg = str(e).lower()
            logger.error(f"Groq API call failed with model {model} (attempt {retries + 1}): {e}")
            
            # Handle rate limiting
            if "429" in error_msg or "rate limit" in error_msg:
                wait_time = 60 + (retries * 30)
                logger.warning(f"Rate limit detected, waiting {wait_time} seconds...")
                time.sleep(wait_time)
            
            if retries < self.max_retries:
                wait_time = self.retry_delay * (2 ** retries)
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
                return self._call_groq_api(prompt, model, retries + 1)
            else:
                logger.error(f"Max retries ({self.max_retries}) exceeded for model {model}")
                return None

    def _parse_telegram_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse and validate telegram response with comprehensive error handling"""
        try:
            # Step 1: Clean the response
            cleaned_response = self._clean_json_response(response)
            
            # Step 2: Extract JSON
            json_str = self._extract_json_from_response(cleaned_response)
            if not json_str:
                logger.error("Could not extract JSON from response")
                return None
            
            # Step 3: Attempt to parse JSON with multiple strategies
            telegram_content = None
            
            # Strategy 1: Direct parsing
            try:
                telegram_content = json.loads(json_str)
                logger.info("Successfully parsed JSON on first attempt")
                
            except json.JSONDecodeError as first_error:
                logger.warning(f"First JSON parse attempt failed: {first_error}")
                
                # Strategy 2: Additional cleaning
                try:
                    # More aggressive cleaning
                    json_str_clean = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', json_str)
                    json_str_clean = json_str_clean.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
                    
                    telegram_content = json.loads(json_str_clean)
                    logger.info("Successfully parsed JSON after additional cleaning")
                    
                except json.JSONDecodeError as second_error:
                    logger.error(f"Second JSON parse attempt failed: {second_error}")
                    
                    # Strategy 3: Try to fix common JSON issues
                    try:
                        # Fix trailing commas and other common issues
                        json_str_fixed = re.sub(r',(\s*[}\]])', r'\1', json_str_clean)
                        json_str_fixed = re.sub(r'(["\w])\s*\n\s*(["\w])', r'\1 \2', json_str_fixed)
                        
                        telegram_content = json.loads(json_str_fixed)
                        logger.info("Successfully parsed JSON after fixing common issues")
                        
                    except json.JSONDecodeError as third_error:
                        logger.error(f"All JSON parse attempts failed: {third_error}")
                        
                        # Log the problematic content safely
                        try:
                            safe_content = json_str[:500]
                            logger.error(f"Failed JSON content preview: {safe_content}...")
                        except Exception:
                            logger.error("Could not safely log JSON content")
                        
                        return None
            
            # Step 4: Validate the parsed content
            if telegram_content and self._validate_telegram_content(telegram_content):
                return telegram_content
            else:
                logger.error("Parsed content failed validation")
                return None
                
        except Exception as e:
            logger.error(f"Unexpected error parsing telegram response: {e}")
            return None

    def _call_groq_with_fallback(self, prompt: str, models: List[str]) -> Optional[Dict[str, Any]]:
        """Try multiple models in order until one succeeds AND produces parseable content"""
        for model in models:
            logger.info(f"Trying model: {model}")
            response = self._call_groq_api(prompt, model)
            
            if response:
                # Immediately try to parse the response
                telegram_content = self._parse_telegram_response(response)
                if telegram_content:
                    logger.info(f"Model {model} succeeded with valid parseable response")
                    return telegram_content
                else:
                    logger.warning(f"Model {model} returned unparseable response, trying next model")
            else:
                logger.warning(f"Model {model} failed to respond, trying next fallback")
                
        logger.error("All models failed to generate valid, parseable content")
        return None

    def _post_process_content(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """Post-process content to ensure quality and consistency"""
        try:
            processed_posts = []
            
            for i, post in enumerate(content['posts']):
                if isinstance(post, str):
                    # Clean up the post
                    processed_post = post.strip()
                    
                    # Ensure proper formatting
                    processed_post = processed_post.replace('\\n', '\n')
                    processed_post = processed_post.replace('\\r', '\r')
                    processed_post = processed_post.replace('\\t', '\t')
                    
                    # Remove any remaining problematic characters
                    processed_post = self._normalize_unicode_text(processed_post)
                    
                    # Ensure minimum quality
                    if len(processed_post.strip()) >= 50:  # Minimum meaningful length
                        processed_posts.append(processed_post)
                    else:
                        logger.warning(f"Post {i} too short after processing, using fallback")
                        processed_posts.append(self._create_fallback_post(i))
                else:
                    logger.warning(f"Post {i} is not a string, using fallback")
                    processed_posts.append(self._create_fallback_post(i))
            
            # Ensure we have at least some posts
            if len(processed_posts) == 0:
                logger.error("No valid posts after processing")
                return self._create_fallback_content()
            
            # Pad with fallback content if needed
            while len(processed_posts) < 5:
                processed_posts.append(self._create_fallback_post(len(processed_posts)))
            
            return {"posts": processed_posts[:5]}  # Ensure exactly 5 posts
            
        except Exception as e:
            logger.error(f"Error post-processing content: {e}")
            return self._create_fallback_content()

    def _create_fallback_post(self, index: int) -> str:
        """Create a single fallback post"""
        fallback_posts = [
            "**Transform Your Approach with AI** Ready to revolutionize your workflow? AI isn't just a tool—it's your competitive advantage. From automating repetitive tasks to generating insights you never saw coming, the possibilities are endless. What's the first process you'd automate? Share in the comments! #AI #Productivity #Innovation #Business",
            
            "**Data-Driven Success Starts Here** Your data tells a story, but are you listening? The most successful teams don't just collect information—they act on it. Clean, consistent data leads to clear, confident decisions. Quick tip: Start with one data source, clean it up, then expand. Quality over quantity every time! #DataStrategy #BusinessIntelligence #Analytics #Success",
            
            "**Small Steps, Big Results** Want to implement change without overwhelming your team? Start with pilot projects. Test, learn, iterate. This approach reduces risk while building confidence and buy-in. Pick one high-impact, low-risk area to pilot your next initiative. What would you choose? #ChangeManagement #Strategy #Growth #Leadership",
            
            "**Culture Beats Strategy Every Time** You can have the best technology and perfect processes, but without the right culture, innovation stalls. Invest in your people, encourage experimentation, and celebrate both wins and intelligent failures. How are you building an innovation-friendly culture in your organization? #Leadership #Culture #Innovation #TeamBuilding",
            
            "**Ready to Take Action?** Knowledge without action is just entertainment. Take these insights and make them count: 1. Choose one area to focus on 2. Start small with a pilot 3. Measure, learn, and scale. What's your first move? Let's make it happen! #ActionPlan #Growth #Success #Implementation"
        ]
        return fallback_posts[index % len(fallback_posts)]

    def _create_fallback_content(self) -> Dict[str, Any]:
        """Create comprehensive fallback content when parsing fails"""
        logger.info("Creating fallback Telegram content")
        
        return {
            "posts": [
                self._create_fallback_post(0),
                self._create_fallback_post(1),
                self._create_fallback_post(2),
                self._create_fallback_post(3),
                self._create_fallback_post(4)
            ]
        }

    def generate(self, summary: Dict[str, Any], transcript: str) -> Optional[Dict[str, Any]]:
        """Generate telegram content from transcript summary"""
        try:
            logger.info("Generating telegram content...")
            
            # Create prompt with encoding safeguards
            prompt = self._create_telegram_prompt(summary, transcript)
            
            # Try primary model first, then fallbacks - now includes parsing validation
            models_to_try = [self.primary_model] + self.fallback_models
            telegram_content = self._call_groq_with_fallback(prompt, models_to_try)
            
            if telegram_content:
                # Post-process to ensure quality
                final_content = self._post_process_content(telegram_content)
                logger.info(f"Successfully generated {len(final_content['posts'])} Telegram posts")
                return final_content
            else:
                logger.error("All models failed to generate valid content, using fallback")
                return self._create_fallback_content()
                
        except Exception as e:
            logger.error(f"Telegram generation failed: {e}")
            return self._create_fallback_content()


def test_unicode_handling():
    """Test function for Unicode handling"""
    config = {
        'groq': {
            'api_key': 'test_key',
            'models': {'telegram': 'openai/gpt-oss-20b'},
            'fallback_models': {'telegram': ['openai/gpt-oss-120b']}
        },
        'processing': {
            'max_retries': 3,
            'retry_delay': 5
        }
    }
    
    generator = TelegramGenerator(config)
    
    # Test problematic Unicode strings
    test_strings = [
        "العربية مع علامات استفهام؟؟؟",  # Arabic with question marks
        'Test with "smart quotes" and —dashes—',
        "Control chars: \x08\x0C\x1F test",
        "Mixed: Hello мир world שלום"
    ]
    
    print("Testing Unicode normalization:")
    for test_str in test_strings:
        cleaned = generator._normalize_unicode_text(test_str)
        print(f"Original: {repr(test_str)}")
        print(f"Cleaned:  {repr(cleaned)}")
        print()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_unicode_handling()
    else:
        print("Usage: python telegram_generator.py test")
        print("Or import and use TelegramGenerator class") 