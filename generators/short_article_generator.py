#!/usr/bin/env python3
"""
Short Article Generator using Groq API
Creates structured short articles (300-600 words) with:
- Title
- Intro paragraph
- 3-5 takeaways (H2 subheadings)
- Conclusion
JSON output format for CMS integration - MINIMAL VERSION
"""

import json
import logging
import time
from typing import Dict, Any, Optional, List
from groq import Groq

__all__ = ['ShortArticleGenerator']


logger = logging.getLogger(__name__)

class ShortArticleGenerator:
    def __init__(self, config: Dict[str, Any], language: str = None):
        """Initialize the short article generator"""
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
        
    def _create_article_prompt(self, summary: Dict[str, Any], transcript: str) -> str:
        """Create prompt for short article generation"""
        language_instruction = "Respond in the same language as the input transcript."
        return f"""You are an expert content writer specializing in creating engaging, actionable short-form articles. Based on the following transcript summary and content, create a comprehensive short article.

TRANSCRIPT SUMMARY:
{json.dumps(summary, indent=2)}

FULL TRANSCRIPT (for context):
{transcript[:3000]}... [truncated]

LANGUAGE: {language_instruction}
CRITICAL: You MUST respond with ONLY valid JSON. No additional text before or after the JSON.

Create a structured short article (300-600 words total) in exactly this JSON format:

{{
    "title": "Compelling, actionable title that promises value (under 60 characters)",
    "tldr": "Quick 1-2 sentence hook that captures the core value and makes readers want to continue reading.",
    "intro": "Engaging introduction paragraph that hooks the reader, establishes context, and clearly states what they'll learn. Should be 60-100 words.",
    "takeaways": [
        {{
            "heading": "Key Takeaway 1 Title",
            "content": "Detailed explanation with specific, actionable advice. Include examples, tips, or practical steps readers can implement immediately. 80-120 words."
        }},
        {{
            "heading": "Key Takeaway 2 Title",
            "content": "Second takeaway with concrete details and actionable insights. Focus on practical application and real-world relevance. 80-120 words."
        }},
        {{
            "heading": "Key Takeaway 3 Title",
            "content": "Third takeaway that builds on previous points or offers a new perspective. Include specific examples or methods. 80-120 words."
        }}
    ],
    "conclusion": "Strong conclusion paragraph that reinforces key points, provides a clear call-to-action, and leaves readers with actionable next steps. 60-100 words."
}}

REQUIREMENTS:
1. **Total word count**: 300-600 words
2. **TL;DR**: 1-2 sentences (max 120 characters) that serve as an instant hook
3. **Takeaways**: 3-5 takeaways (adjust based on content depth)
4. **Actionable content**: Every takeaway must provide specific, implementable advice
5. **Engaging tone**: Professional but conversational
6. **Value-focused**: Clear benefits and practical insights

CONTENT QUALITY STANDARDS:
- Each takeaway should be a standalone insight
- Use specific examples or methods when possible  
- Include numbers, statistics, or concrete details
- Make it scannable and easy to digest
- Focus on immediate applicability
- End with clear next steps

RESPOND WITH ONLY THE JSON OBJECT - NO OTHER TEXT."""

    def _call_groq_api(self, prompt: str, model: str, retries: int = 0) -> Optional[str]:
        """Make API call to Groq with retry logic"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a professional content writer and SEO expert. Always respond with valid JSON format as requested. Focus on creating actionable, valuable content that readers can immediately apply. No explanations, no markdown - ONLY the JSON object."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=2000,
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
                
    def _parse_article_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse and validate the article response"""
        try:
            # Extract JSON from response
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                logger.error("No JSON found in article response")
                return None
                
            json_str = response[json_start:json_end]
            article_content = json.loads(json_str)
            
            # Validate required fields
            required_fields = ['title', 'tldr', 'intro', 'takeaways', 'conclusion']
            for field in required_fields:
                if field not in article_content:
                    logger.warning(f"Missing required field: {field}")
                    # Provide defaults
                    if field == 'title':
                        article_content[field] = "Essential Insights You Need to Know"
                    elif field == 'tldr':
                        article_content[field] = "Quick insights that will transform your understanding and provide immediate value."
                    elif field == 'intro':
                        article_content[field] = "Discover valuable insights that can transform your understanding and provide practical solutions for immediate implementation."
                    elif field == 'takeaways':
                        article_content[field] = [
                            {
                                "heading": "Key Insight 1",
                                "content": "Essential knowledge that provides immediate value and actionable steps for practical application."
                            },
                            {
                                "heading": "Key Insight 2", 
                                "content": "Important understanding that builds on the first point and offers concrete strategies for implementation."
                            },
                            {
                                "heading": "Key Insight 3",
                                "content": "Critical takeaway that completes the foundation and provides clear direction for moving forward."
                            }
                        ]
                    elif field == 'conclusion':
                        article_content[field] = "These insights provide a solid foundation for immediate action. Start implementing these strategies today to see meaningful results."
            
            # Ensure takeaways is a list and has 3-5 items
            if not isinstance(article_content.get('takeaways'), list):
                article_content['takeaways'] = []
                
            if len(article_content.get('takeaways', [])) < 3:
                # Pad with default takeaways
                while len(article_content['takeaways']) < 3:
                    article_content['takeaways'].append({
                        "heading": f"Key Insight {len(article_content['takeaways']) + 1}",
                        "content": "Essential knowledge that provides practical value and actionable steps for immediate implementation."
                    })
            elif len(article_content.get('takeaways', [])) > 5:
                # Trim to max 5 takeaways
                article_content['takeaways'] = article_content['takeaways'][:5]
                
            logger.info("Successfully parsed short article content")
            return article_content
            
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in article response: {e}")
            logger.debug(f"Response content: {response}")
            return self._create_fallback_content()
        except Exception as e:
            logger.error(f"Error parsing article response: {e}")
            return self._create_fallback_content()
    
    def _create_fallback_content(self) -> Dict[str, Any]:
        """Create fallback content when parsing fails"""
        logger.info("Creating fallback short article content")
        
        return {
            "title": "Essential Insights for Success",
            "tldr": "Transform your approach with three proven strategies that deliver immediate results and long-term success.",
            "intro": "Discover practical strategies and actionable insights that can make a meaningful difference in your approach. These evidence-based methods provide clear direction and immediate value for implementation.",
            "takeaways": [
                {
                    "heading": "Strategic Foundation",
                    "content": "Build a solid foundation by focusing on core principles that drive results. Understanding these fundamentals provides the framework for all subsequent actions and decisions."
                },
                {
                    "heading": "Practical Implementation",
                    "content": "Transform knowledge into action through systematic implementation. Break down complex concepts into manageable steps that can be executed immediately and measured for effectiveness."
                },
                {
                    "heading": "Sustainable Growth",
                    "content": "Create systems that support long-term success and continuous improvement. Focus on building habits and processes that compound over time for lasting impact."
                }
            ],
            "conclusion": "These insights provide a comprehensive framework for immediate action and long-term success. Start by implementing one strategy at a time, measuring results, and building momentum through consistent application."
        }
            
    def generate(self, summary: Dict[str, Any], transcript: str) -> Optional[Dict[str, Any]]:
        """Generate short article from transcript summary"""
        try:
            logger.info("Generating short article...")
            
            prompt = self._create_article_prompt(summary, transcript)
            
            # Try primary model first, then fallbacks
            models_to_try = [self.primary_model] + self.fallback_models
            response = self._call_groq_with_fallback(prompt, models_to_try)
            
            if not response:
                logger.error("Failed to get response from any model for short article")
                return self._create_fallback_content()
                
            article_content = self._parse_article_response(response)
            
            if article_content:
                logger.info("Successfully generated short article")
                return article_content
            else:
                logger.error("Failed to parse short article response, using fallback")
                return self._create_fallback_content()
                
        except Exception as e:
            logger.error(f"Short article generation failed: {e}")
            return self._create_fallback_content()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Test functionality not implemented in this version")
        print("Import and use ShortArticleGenerator class")
    else:
        print("Usage: python short_article_generator.py test")
        print("Or import and use ShortArticleGenerator class")