#!/usr/bin/env python3
"""
Fixed Long Article Generator with robust multilingual support and improved JSON handling
"""

import json
import logging
import time
import re
import unicodedata
from typing import Dict, Any, Optional, List
from groq import Groq

__all__ = ['LongArticleGenerator']

logger = logging.getLogger(__name__)

class LongArticleGenerator:
    def __init__(self, config: Dict[str, Any], language: str = None):
        """Initialize the long article generator"""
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

    def _detect_language(self, text: str) -> str:
        """Detect language from text content"""
        if not text:
            return "english"
            
        # Count Arabic characters
        arabic_chars = len([c for c in text if '\u0600' <= c <= '\u06FF'])
        # Count French-specific characters
        french_chars = len([c for c in text if c in 'àáâäçèéêëìíîïñòóôöùúûüýÿ'])
        # Total alphabetic characters
        alpha_chars = len([c for c in text if c.isalpha()])
        
        if alpha_chars == 0:
            return "english"
            
        arabic_ratio = arabic_chars / alpha_chars
        french_ratio = french_chars / alpha_chars
        
        if arabic_ratio > 0.2:
            return "arabic"
        elif french_ratio > 0.05:
            return "french"
        else:
            return "english"

    def _clean_json_response(self, response: str, language: str = "english") -> str:
        """Clean JSON response while preserving multilingual content"""
        try:
            # Remove thinking tags more carefully
            response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL | re.IGNORECASE)
            response = re.sub(r'<thinking>.*?</thinking>', '', response, flags=re.DOTALL | re.IGNORECASE)
            
            # Remove markdown code blocks
            response = re.sub(r'```json\s*', '', response, flags=re.IGNORECASE)
            response = re.sub(r'```\s*$', '', response, flags=re.MULTILINE)
            
            # Only remove actual control characters, preserve all Unicode text
            response = ''.join(char for char in response if 
                             unicodedata.category(char)[0] != 'C' or char in '\n\r\t ')
            
            # Fix basic JSON syntax issues without affecting content
            response = re.sub(r',(\s*[}\]])', r'\1', response)  # Remove trailing commas
            response = re.sub(r'(["\'}])\s*\n\s*(["\'{])', r'\1,\2', response)  # Fix missing commas
            
            # Trim whitespace but preserve structure
            response = response.strip()
            
            # Ensure response starts with { and ends with }
            if not response.startswith('{'):
                brace_start = response.find('{')
                if brace_start != -1:
                    response = response[brace_start:]
                    
            if not response.endswith('}'):
                brace_end = response.rfind('}')
                if brace_end != -1:
                    response = response[:brace_end + 1]
            
            return response
            
        except Exception as e:
            logger.error(f"Error cleaning JSON response: {e}")
            return response

    def _extract_json_from_response(self, response: str) -> Optional[str]:
        """Extract JSON object from response text with improved detection"""
        try:
            # Find the first opening brace
            json_start = response.find('{')
            if json_start == -1:
                logger.error("No opening brace found in response")
                return None
            
            # Count braces to find matching closing brace
            brace_count = 0
            json_end = -1
            in_string = False
            escape_next = False
            
            for i, char in enumerate(response[json_start:], json_start):
                if escape_next:
                    escape_next = False
                    continue
                    
                if char == '\\':
                    escape_next = True
                    continue
                    
                if char == '"' and not escape_next:
                    in_string = not in_string
                    continue
                    
                if not in_string:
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
                
            json_content = response[json_start:json_end]
            logger.debug(f"Extracted JSON length: {len(json_content)}")
            return json_content
            
        except Exception as e:
            logger.error(f"Error extracting JSON: {e}")
            return None

    def _create_article_prompt(self, summary: Dict[str, Any], transcript: str) -> str:
        """Create multilingual prompt for long article generation"""
        
        # Detect language from transcript
        language = self._detect_language(transcript)
        
        # Language-specific instructions
        language_instructions = {
            "arabic": "اكتب المقال باللغة العربية بشكل كامل. استخدم اللغة العربية الفصحى والتعبيرات الطبيعية.",
            "french": "Rédigez l'article entièrement en français. Utilisez un français naturel et fluide.",
            "english": "Write the article in English using natural, fluent language."
        }
        
        language_instruction = language_instructions.get(language, language_instructions["english"])
        
        # Use more transcript content for better context
        try:
            transcript_clean = transcript[:5000] if transcript else ""
        except Exception:
            transcript_clean = str(transcript)[:5000] if transcript else ""
        
        try:
            summary_clean = json.dumps(summary, ensure_ascii=False) if summary else "{}"
        except Exception:
            summary_clean = str(summary) if summary else "{}"
        
        return f"""Create a comprehensive long-form article based on this content.

SUMMARY: {summary_clean}

TRANSCRIPT: {transcript_clean}

CRITICAL LANGUAGE REQUIREMENT: {language_instruction}
IMPORTANT: You MUST write the ENTIRE article in the detected language. Do not mix languages.

CRITICAL INSTRUCTIONS:
- Respond with ONLY a valid JSON object
- NO explanations, NO thinking tags, NO markdown
- Start immediately with {{ and end with }}
- Use proper Unicode characters for the detected language
- Ensure all quotes are properly escaped in JSON
- Write everything in the SAME language as the input transcript

Required JSON format:

{{
    "title": "Article title (under 70 characters)",
    "tldr": "One compelling sentence summary",
    "introduction": "Introduction paragraph (150-250 words)",
    "sections": [
        {{
            "heading": "Section 1 Title",
            "content": "Section content (200-400 words)",
            "case_study": "Real-world example",
            "key_quote": "Memorable quote",
            "highlights": ["Point 1", "Point 2", "Point 3"]
        }},
        {{
            "heading": "Section 2 Title", 
            "content": "Section content (200-400 words)",
            "case_study": "Real-world example",
            "key_quote": "Memorable quote",
            "highlights": ["Point 1", "Point 2", "Point 3"]
        }},
        {{
            "heading": "Section 3 Title",
            "content": "Section content (200-400 words)", 
            "case_study": "Real-world example",
            "key_quote": "Memorable quote",
            "highlights": ["Point 1", "Point 2", "Point 3"]
        }},
        {{
            "heading": "Section 4 Title",
            "content": "Section content (200-400 words)",
            "case_study": "Real-world example", 
            "key_quote": "Memorable quote",
            "highlights": ["Point 1", "Point 2", "Point 3"]
        }}
    ],
    "conclusion": "Conclusion paragraph (200-300 words)"
}}

REQUIREMENTS:
- Write in the same language as the input content
- Total: 1200-2500 words
- 4 sections minimum
- Valid JSON syntax only
- All text properly escaped for JSON"""

    def _call_groq_api(self, prompt: str, model: str, language: str = "english", retries: int = 0) -> Optional[str]:
        """Make API call to Groq with improved error handling"""
        try:
            logger.info(f"Calling Groq API with model {model} (attempt {retries + 1})")
            
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": f"You are a professional multilingual content writer. Detect the language from the input and write the ENTIRE article in that same language. ALWAYS respond with valid JSON format using proper Unicode characters. No explanations, no thinking tags, no markdown - ONLY the JSON object starting with {{ and ending with }}. Ensure all quotes inside JSON strings are properly escaped with backslashes."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.6,
                max_tokens=4096,
                top_p=0.8
            )
            
            content = response.choices[0].message.content.strip()
            
            # Log response info
            logger.debug(f"Response length: {len(content)}")
            logger.debug(f"Response preview: {content[:200]}...")
            
            # More flexible validation
            content_clean = self._clean_json_response(content)
            
            if not (content_clean.startswith('{') and content_clean.endswith('}')):
                logger.warning(f"Response format issue - cleaned: {content_clean[:100]}...")
                return None
                
            return content_clean
            
        except Exception as e:
            error_msg = str(e).lower()
            logger.error(f"Groq API call failed with model {model} (attempt {retries + 1}): {e}")
            
            # Handle different error types
            if "429" in error_msg or "rate limit" in error_msg:
                wait_time = 60 + (retries * 30)
                logger.warning(f"Rate limit detected, waiting {wait_time} seconds...")
                time.sleep(wait_time)
            elif "timeout" in error_msg:
                wait_time = 10 + (retries * 5)
                logger.warning(f"Timeout detected, waiting {wait_time} seconds...")
                time.sleep(wait_time)
            elif "context_length" in error_msg:
                logger.error("Context length exceeded - prompt too long")
                return None
            
            if retries < self.max_retries:
                wait_time = self.retry_delay * (2 ** retries)
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
                return self._call_groq_api(prompt, model, language, retries + 1)
            else:
                logger.error(f"Max retries ({self.max_retries}) exceeded for model {model}")
                return None

    def _call_groq_with_fallback(self, prompt: str, models: List[str], language: str = "english") -> Optional[str]:
        """Try multiple models in order until one succeeds"""
        for i, model in enumerate(models):
            logger.info(f"Trying model {i+1}/{len(models)}: {model}")
            response = self._call_groq_api(prompt, model, language)
            if response:
                logger.info(f"Model {model} succeeded")
                return response
            logger.warning(f"Model {model} failed, trying next fallback")
            
        logger.error("All models failed to generate response")
        return None

    def _parse_article_response(self, response: str, language: str = "english") -> Optional[Dict[str, Any]]:
        """Parse and validate the long article response with robust error handling"""
        try:
            # Clean response while preserving multilingual content
            cleaned_response = self._clean_json_response(response, language)
            logger.debug(f"Cleaned response length: {len(cleaned_response)}")
            
            # Extract JSON with improved method
            json_str = self._extract_json_from_response(cleaned_response)
            if not json_str:
                logger.error("No valid JSON found in article response")
                return None
            
            # Parse with multilingual support
            try:
                # Test JSON validity first
                article_content = json.loads(json_str)
                logger.info("Successfully parsed article JSON")
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON parse failed: {e}")
                logger.error(f"Failed JSON content: {json_str[:1000]}...")
                
                # Try to fix common JSON issues
                try:
                    # Fix unescaped quotes
                    fixed_json = re.sub(r'(?<!\\)"(?=[^,}\]:]*[^",}\]:]*")', '\\"', json_str)
                    article_content = json.loads(fixed_json)
                    logger.info("Successfully parsed JSON after fixing quotes")
                except:
                    logger.error("JSON repair failed")
                    return None
            
            # Validate and process content
            if self._validate_article_content(article_content):
                return self._post_process_content(article_content, language)
            else:
                logger.error("Article content validation failed")
                return None
            
        except Exception as e:
            logger.error(f"Error parsing article response: {e}")
            return None

    def _validate_article_content(self, content: Dict[str, Any]) -> bool:
        """Validate the structure of article content"""
        try:
            if not isinstance(content, dict):
                logger.error("Content is not a dictionary")
                return False
                
            required_fields = ['title', 'tldr', 'introduction', 'sections', 'conclusion']
            for field in required_fields:
                if field not in content:
                    logger.error(f"Missing required field: {field}")
                    return False
                    
            if not isinstance(content['sections'], list):
                logger.error("Sections is not a list")
                return False
                
            if len(content['sections']) < 2:
                logger.warning(f"Only {len(content['sections'])} sections found, minimum 2 required")
                # Don't fail, just warn
                
            # Validate each section
            for i, section in enumerate(content['sections']):
                if not isinstance(section, dict):
                    logger.error(f"Section {i} is not a dictionary")
                    return False
                    
                section_fields = ['heading', 'content']
                for field in section_fields:
                    if field not in section:
                        logger.warning(f"Section {i} missing field: {field} - will be filled with default")
                        # Don't fail, will be fixed in post-processing
                        
            logger.info("Article content validation passed")
            return True
            
        except Exception as e:
            logger.error(f"Error validating article content: {e}")
            return False

    def _post_process_content(self, content: Dict[str, Any], language: str = "english") -> Dict[str, Any]:
        """Post-process content ensuring multilingual support and fixing missing fields"""
        try:
            # Get language-specific defaults
            defaults = self._get_language_defaults(language)
            
            # Fix missing or empty fields with language-appropriate defaults
            if not content.get('title') or len(str(content.get('title', '')).strip()) == 0:
                content['title'] = defaults['title']
                logger.info("Applied default title")
                
            if not content.get('tldr') or len(str(content.get('tldr', '')).strip()) == 0:
                content['tldr'] = defaults['tldr']
                logger.info("Applied default tldr")
                
            if not content.get('introduction') or len(str(content.get('introduction', '')).strip()) == 0:
                content['introduction'] = defaults['introduction']
                logger.info("Applied default introduction")
                
            if not content.get('conclusion') or len(str(content.get('conclusion', '')).strip()) == 0:
                content['conclusion'] = defaults['conclusion']
                logger.info("Applied default conclusion")
            
            # Process sections
            sections = content.get('sections', [])
            processed_sections = []
            
            for i, section in enumerate(sections):
                if not isinstance(section, dict):
                    section = {}
                    
                # Ensure required section fields
                if not section.get('heading') or len(str(section.get('heading', '')).strip()) == 0:
                    section['heading'] = f"{defaults['section_prefix']} {i+1}"
                    
                if not section.get('content') or len(str(section.get('content', '')).strip()) == 0:
                    section['content'] = defaults['section_content']
                    
                # Ensure optional fields have defaults
                if not section.get('case_study'):
                    section['case_study'] = defaults['case_study']
                    
                if not section.get('key_quote'):
                    section['key_quote'] = defaults['key_quote']
                    
                if not isinstance(section.get('highlights'), list) or len(section.get('highlights', [])) == 0:
                    section['highlights'] = defaults['highlights']
                    
                processed_sections.append(section)
            
            # Ensure minimum sections
            while len(processed_sections) < 4:
                section_num = len(processed_sections) + 1
                processed_sections.append(self._create_default_section(section_num, language))
                logger.info(f"Added default section {section_num}")
                
            content['sections'] = processed_sections[:6]  # Limit maximum sections
            
            logger.info(f"Post-processed {language} article with {len(content['sections'])} sections")
            return content
            
        except Exception as e:
            logger.error(f"Error post-processing content: {e}")
            return self._create_fallback_content(language)

    def _get_language_defaults(self, language: str) -> Dict[str, Any]:
        """Get language-specific default content"""
        defaults = {
            "arabic": {
                "title": "دليل شامل للتميز الاستراتيجي والتنفيذ الفعال",
                "tldr": "إتقان التميز الاستراتيجي من خلال أطر عمل مثبتة ومنهجيات متقدمة لتحقيق النجاح المؤسسي المستدام.",
                "introduction": "في بيئة الأعمال المتطورة بسرعة اليوم، تُعتبر القدرة على تطوير وتنفيذ وتحسين المبادرات الاستراتيجية عاملاً حاسماً للنجاح المستدام.",
                "conclusion": "إن الأطر الاستراتيجية ومنهجيات التنفيذ المحددة في هذا التحليل الشامل توفر أساساً قوياً لتحقيق التميز المستدام.",
                "section_prefix": "القسم",
                "section_content": "تحليل شامل ورؤى استراتيجية للتطبيق العملي في بيئات معقدة.",
                "case_study": "دراسة حالة تطبيقية تُظهر تحسينات كبيرة في الفعالية التنظيمية.",
                "key_quote": "التميز في التنفيذ ينبع من التطبيق المنضبط للمبادئ المثبتة.",
                "highlights": ["رؤية أساسية 1", "رؤية أساسية 2", "رؤية أساسية 3"]
            },
            "french": {
                "title": "Guide Complet de l'Excellence Stratégique et de la Mise en Œuvre",
                "tldr": "Maîtrisez l'excellence stratégique grâce à des frameworks éprouvés et des méthodologies avancées pour un succès organisationnel durable.",
                "introduction": "Dans l'environnement commercial en évolution rapide d'aujourd'hui, la capacité à développer, mettre en œuvre et optimiser les initiatives stratégiques est devenue un différenciateur critique pour le succès durable.",
                "conclusion": "Les frameworks stratégiques et méthodologies de mise en œuvre décrits dans cette analyse complète fournissent une base solide pour atteindre l'excellence durable.",
                "section_prefix": "Section",
                "section_content": "Analyse complète et insights stratégiques pour une application pratique dans des environnements complexes.",
                "case_study": "Étude de cas d'application réelle démontrant des améliorations substantielles de l'efficacité organisationnelle.",
                "key_quote": "L'excellence dans l'exécution provient de l'application disciplinée de principes éprouvés.",
                "highlights": ["Insight clé 1", "Insight clé 2", "Insight clé 3"]
            },
            "english": {
                "title": "Comprehensive Guide to Strategic Excellence and Implementation",
                "tldr": "Master strategic excellence through proven frameworks and advanced methodologies for sustainable organizational success.",
                "introduction": "In today's rapidly evolving business environment, the ability to develop, implement, and optimize strategic initiatives has become a critical differentiator for sustained success.",
                "conclusion": "The strategic frameworks and implementation methodologies outlined in this comprehensive analysis provide a robust foundation for achieving sustainable excellence.",
                "section_prefix": "Section",
                "section_content": "Comprehensive analysis and strategic insights for practical application in complex environments.",
                "case_study": "Real-world application case study demonstrating substantial improvements in organizational effectiveness.",
                "key_quote": "Excellence in execution comes from disciplined application of proven principles.",
                "highlights": ["Key insight 1", "Key insight 2", "Key insight 3"]
            }
        }
        
        return defaults.get(language, defaults["english"])

    def _create_default_section(self, section_number: int, language: str = "english") -> Dict[str, Any]:
        """Create a default section with language-specific content"""
        defaults = self._get_language_defaults(language)
        
        section_topics = {
            "arabic": [
                ("الأساس الاستراتيجي", "بناء أسس قوية من خلال أطر العمل الاستراتيجية المثبتة"),
                ("طرق التنفيذ", "استراتيجيات التنفيذ العملية للنجاح المستدام"),
                ("التحسين المتقدم", "تقنيات متطورة لتحسين الأداء"),
                ("أنظمة القياس", "مناهج شاملة للقياس والتوسع"),
            ],
            "french": [
                ("Fondation Stratégique", "Construire des bases solides grâce à des frameworks stratégiques éprouvés"),
                ("Méthodes de Mise en Œuvre", "Stratégies de mise en œuvre pratiques pour un succès durable"),
                ("Optimisation Avancée", "Techniques sophistiquées pour l'amélioration des performances"),
                ("Systèmes de Mesure", "Approches complètes de mesure et de mise à l'échelle"),
            ],
            "english": [
                ("Strategic Foundation", "Building solid foundations through proven strategic frameworks"),
                ("Implementation Methods", "Practical implementation strategies for sustainable success"),
                ("Advanced Optimization", "Sophisticated techniques for performance enhancement"),
                ("Measurement Systems", "Comprehensive measurement and scaling approaches"),
            ]
        }
        
        topics = section_topics.get(language, section_topics["english"])
        topic, description = topics[min(section_number - 1, len(topics) - 1)]
        
        return {
            "heading": topic,
            "content": f"{description}. {defaults['section_content']}",
            "case_study": defaults['case_study'],
            "key_quote": defaults['key_quote'],
            "highlights": defaults['highlights']
        }

    def _create_fallback_content(self, language: str = "english") -> Dict[str, Any]:
        """Create comprehensive fallback content in the specified language"""
        logger.info(f"Creating fallback content in {language}")
        
        defaults = self._get_language_defaults(language)
        
        sections = []
        for i in range(4):
            sections.append(self._create_default_section(i + 1, language))
        
        return {
            "title": defaults['title'],
            "tldr": defaults['tldr'],
            "introduction": defaults['introduction'],
            "sections": sections,
            "conclusion": defaults['conclusion']
        }

    def generate(self, summary: Dict[str, Any], transcript: str) -> Optional[Dict[str, Any]]:
        """Generate long article from transcript summary and return as JSON"""
        try:
            logger.info("Generating long article...")
            
            # Detect language for proper handling
            language = self._detect_language(transcript)
            logger.info(f"Detected language: {language}")
            
            prompt = self._create_article_prompt(summary, transcript)
            
            # Try primary model first, then fallbacks
            models_to_try = [self.primary_model] + self.fallback_models
            response = self._call_groq_with_fallback(prompt, models_to_try, language)
            
            if not response:
                logger.error("Failed to get response from any model for long article")
                return self._create_fallback_content(language)
            
            article_data = self._parse_article_response(response, language)
            if not article_data:
                logger.error("Failed to parse long article response, using fallback")
                return self._create_fallback_content(language)
            
            logger.info(f"Successfully generated long article in {language}")
            return article_data
                
        except Exception as e:
            language = self._detect_language(transcript) if transcript else "english"
            logger.error(f"Long article generation failed: {e}")
            return self._create_fallback_content(language)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Test functionality for multilingual validation")
        # Add test code here if needed
    else:
        print("Usage: python long_article_generator.py test")
        print("Or import and use LongArticleGenerator class")