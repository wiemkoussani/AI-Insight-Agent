#!/usr/bin/env python3
"""
Transcript Summarizer using Groq API with specified models
Extracts key points and creates structured summaries for content generation
"""

import json
import logging
import time
from typing import Dict, Any, Optional, List
from groq import Groq

logger = logging.getLogger(__name__)

class TranscriptSummarizer:
    def __init__(self, config: Dict[str, Any] , language: str = None):
        """Initialize the summarizer with Groq configuration"""
        self.config = config
        self.client = Groq(api_key=config['groq']['api_key'])
        
        self.max_retries = config['processing']['max_retries']
        self.retry_delay = config['processing']['retry_delay']
        if language == "arabic" and "arabic" in config:
         self.primary_model = config['arabic']['models']['summarization']
         self.fallback_models = config['arabic']['fallback_models']['summarization']
        else:
         self.primary_model = config['groq']['models']['summarization']
         self.fallback_models = config['groq']['fallback_models']['summarization']
        
    def _chunk_transcript(self, content: str, max_chunk_size: int = 6000) -> List[str]:
        """Split large transcripts into manageable chunks"""
        if len(content) <= max_chunk_size:
            return [content]
            
        chunks = []
        current_chunk = ""
        
        # Split by sentences/paragraphs to maintain context
        sentences = content.replace('\n\n', ' [PARAGRAPH] ').split('. ')
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # Check if adding this sentence would exceed chunk size
            test_chunk = current_chunk + ". " + sentence if current_chunk else sentence
            
            if len(test_chunk) > max_chunk_size and current_chunk:
                # Save current chunk and start new one
                chunks.append(current_chunk.strip())
                current_chunk = sentence
            else:
                current_chunk = test_chunk
                
        # Add final chunk if not empty
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
            
        return chunks
        
    def _create_summary_prompt(self, content: str, chunk_num: int = 0, total_chunks: int = 1) -> str:
        """Create a structured prompt for transcript summarization"""
        chunk_info = f" (Part {chunk_num + 1} of {total_chunks})" if total_chunks > 1 else ""
        language_instruction = "Respond in the same language as the input transcript."
        
        return f"""You are an expert content summarizer. Please analyze this transcript{chunk_info} and extract key information.
        
LANGUAGE: {language_instruction}
TRANSCRIPT:
{content}

Please provide a structured summary in the following JSON format:

{{
    "main_topics": ["topic1", "topic2", "topic3"],
    "key_points": [
        "First important point discussed",
        "Second important point discussed",
        "Third important point discussed"
    ],
    "tone_and_style": "Description of the speaker's tone, style, and approach",
    "target_audience": "Who this content seems intended for",
    "actionable_insights": [
        "Practical takeaway or advice mentioned",
        "Another actionable insight"
    ],
    "quotable_moments": [
        "Memorable or impactful quote from the transcript",
        "Another quotable moment"
    ],
    "content_themes": ["theme1", "theme2", "theme3"],
    "emotional_elements": "Any emotional aspects, stories, or personal anecdotes",
    "call_to_action": "Any explicit or implicit calls to action mentioned"
}}

Focus on extracting information that would be valuable for creating engaging social media content across YouTube, Twitter, and Telegram platforms. Be concise but comprehensive."""

    def _call_groq_api(self, prompt: str, model: str, retries: int = 0) -> Optional[str]:
        """Make API call to Groq with retry logic"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert content analyst. Always respond with valid JSON format as requested."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2048,
                top_p=0.9
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Groq API call failed with model {model} (attempt {retries + 1}): {e}")
            
            if retries < self.max_retries:
                wait_time = self.retry_delay * (2 ** retries)  # Exponential backoff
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
                
    def _parse_summary_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse and validate the JSON response from Groq"""
        try:
            # Extract JSON from response (handle potential markdown formatting)
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                logger.error("No JSON found in response")
                return None
                
            json_str = response[json_start:json_end]
            summary = json.loads(json_str)
            
            # Validate required fields
            required_fields = [
                'main_topics', 'key_points', 'tone_and_style',
                'target_audience', 'actionable_insights', 'quotable_moments',
                'content_themes'
            ]
            
            for field in required_fields:
                if field not in summary:
                    logger.warning(f"Missing required field: {field}")
                    summary[field] = []
                    
            logger.info("Successfully parsed summary response")
            return summary
            
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in response: {e}")
            logger.debug(f"Response content: {response}")
            return None
        except Exception as e:
            logger.error(f"Error parsing summary response: {e}")
            return None
            
    def _merge_chunk_summaries(self, chunk_summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge summaries from multiple chunks into a cohesive summary"""
        if len(chunk_summaries) == 1:
            return chunk_summaries[0]
            
        try:
            # Combine all topics and points
            all_topics = []
            all_key_points = []
            all_insights = []
            all_quotes = []
            all_themes = []
            
            tones = []
            audiences = []
            emotions = []
            ctas = []
            
            for summary in chunk_summaries:
                all_topics.extend(summary.get('main_topics', []))
                all_key_points.extend(summary.get('key_points', []))
                all_insights.extend(summary.get('actionable_insights', []))
                all_quotes.extend(summary.get('quotable_moments', []))
                all_themes.extend(summary.get('content_themes', []))
                
                if summary.get('tone_and_style'):
                    tones.append(summary['tone_and_style'])
                if summary.get('target_audience'):
                    audiences.append(summary['target_audience'])
                if summary.get('emotional_elements'):
                    emotions.append(summary['emotional_elements'])
                if summary.get('call_to_action'):
                    ctas.append(summary['call_to_action'])
                    
            # Remove duplicates while preserving order
            def dedupe_list(items: List[str]) -> List[str]:
                seen = set()
                result = []
                for item in items:
                    if item.lower() not in seen:
                        seen.add(item.lower())
                        result.append(item)
                return result
                
            merged_summary = {
                'main_topics': dedupe_list(all_topics)[:10],  # Top 10 topics
                'key_points': dedupe_list(all_key_points)[:15],  # Top 15 key points
                'tone_and_style': '; '.join(set(tones)) if tones else "Informative and engaging",
                'target_audience': '; '.join(set(audiences)) if audiences else "General audience",
                'actionable_insights': dedupe_list(all_insights)[:10],
                'quotable_moments': dedupe_list(all_quotes)[:8],
                'content_themes': dedupe_list(all_themes)[:8],
                'emotional_elements': '; '.join(set(emotions)) if emotions else "None specified",
                'call_to_action': '; '.join(set(ctas)) if ctas else "None specified"
            }
            
            logger.info("Successfully merged chunk summaries")
            return merged_summary
            
        except Exception as e:
            logger.error(f"Failed to merge chunk summaries: {e}")
            # Return the first summary as fallback
            return chunk_summaries[0] if chunk_summaries else {}
            
    def _enhance_summary_with_metadata(self, summary: Dict[str, Any], 
                                     original_length: int, chunk_count: int) -> Dict[str, Any]:
        """Add metadata and processing information to the summary"""
        summary['metadata'] = {
            'original_length_chars': original_length,
            'chunk_count': chunk_count,
            'processing_timestamp': time.time(),
            'model_used': self.primary_model,
            'summary_length': len(str(summary))
        }
        
        # Calculate content density metrics
        if original_length > 0:
            summary['metadata']['compression_ratio'] = len(str(summary)) / original_length
            summary['metadata']['topics_per_1000_chars'] = len(summary.get('main_topics', [])) * 1000 / original_length
            
        return summary
        
    def summarize(self, transcript_content: str) -> Optional[Dict[str, Any]]:
        """Main method to summarize transcript content"""
        try:
            if not transcript_content or not transcript_content.strip():
                logger.error("Empty transcript content provided")
                return None
                
            original_length = len(transcript_content)
            logger.info(f"Starting summarization of {original_length} character transcript")
            
            # Clean and prepare content
            cleaned_content = transcript_content.strip()
            
            # Split into chunks if necessary
            chunks = self._chunk_transcript(cleaned_content)
            logger.info(f"Split transcript into {len(chunks)} chunks")
            
            chunk_summaries = []
            
            # Process each chunk
            for i, chunk in enumerate(chunks):
                logger.info(f"Processing chunk {i + 1}/{len(chunks)}")
                
                prompt = self._create_summary_prompt(chunk, i, len(chunks))
                
                # Try primary model first, then fallbacks
                models_to_try = [self.primary_model] + self.fallback_models
                response = self._call_groq_with_fallback(prompt, models_to_try)
                
                if not response:
                    logger.error(f"Failed to get response for chunk {i + 1}")
                    continue
                    
                summary = self._parse_summary_response(response)
                if summary:
                    chunk_summaries.append(summary)
                else:
                    logger.error(f"Failed to parse summary for chunk {i + 1}")
                    
            if not chunk_summaries:
                logger.error("No valid summaries generated from any chunks")
                return None
                
            # Merge chunk summaries
            final_summary = self._merge_chunk_summaries(chunk_summaries)
            
            # Add metadata
            final_summary = self._enhance_summary_with_metadata(
                final_summary, original_length, len(chunks)
            )
            
            logger.info("Summarization completed successfully")
            logger.debug(f"Generated summary with {len(final_summary.get('main_topics', []))} topics")
            
            return final_summary
            
        except Exception as e:
            logger.error(f"Summarization failed: {e}")
            return None
            
    def validate_summary_quality(self, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and score the quality of generated summary"""
        quality_score = 0
        issues = []
        
        try:
            # Check completeness
            required_fields = ['main_topics', 'key_points', 'tone_and_style', 'target_audience']
            missing_fields = [field for field in required_fields if not summary.get(field)]
            
            if missing_fields:
                issues.append(f"Missing fields: {', '.join(missing_fields)}")
            else:
                quality_score += 25
                
            # Check content richness
            if len(summary.get('main_topics', [])) >= 3:
                quality_score += 20
            elif len(summary.get('main_topics', [])) >= 1:
                quality_score += 10
            else:
                issues.append("Insufficient main topics identified")
                
            if len(summary.get('key_points', [])) >= 5:
                quality_score += 20
            elif len(summary.get('key_points', [])) >= 3:
                quality_score += 10
            else:
                issues.append("Insufficient key points extracted")
                
            # Check for actionable content
            if summary.get('actionable_insights') and len(summary['actionable_insights']) > 0:
                quality_score += 15
            else:
                issues.append("No actionable insights identified")
                
            # Check for quotable content
            if summary.get('quotable_moments') and len(summary['quotable_moments']) > 0:
                quality_score += 10
            else:
                issues.append("No quotable moments identified")
                
            # Check metadata presence
            if summary.get('metadata'):
                quality_score += 10
                
            quality_rating = "excellent" if quality_score >= 85 else \
                           "good" if quality_score >= 70 else \
                           "fair" if quality_score >= 50 else "poor"
                           
            validation_result = {
                'quality_score': quality_score,
                'quality_rating': quality_rating,
                'issues': issues,
                'is_usable': quality_score >= 50,
                'recommendations': self._get_quality_recommendations(quality_score, issues)
            }
            
            logger.info(f"Summary quality validation: {quality_rating} ({quality_score}/100)")
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Summary validation failed: {e}")
            return {
                'quality_score': 0,
                'quality_rating': 'error',
                'issues': [f"Validation error: {str(e)}"],
                'is_usable': False,
                'recommendations': ["Re-process the transcript"]
            }
            
    def _get_quality_recommendations(self, score: int, issues: List[str]) -> List[str]:
        """Generate recommendations based on quality score and issues"""
        recommendations = []
        
        if score < 50:
            recommendations.append("Consider re-processing with a different model")
            recommendations.append("Check if transcript quality is sufficient")
            
        if "Insufficient main topics" in str(issues):
            recommendations.append("Transcript may be too short or lacks clear structure")
            
        if "No actionable insights" in str(issues):
            recommendations.append("Content may be more informational than instructional")
            
        if "No quotable moments" in str(issues):
            recommendations.append("Consider highlighting memorable phrases or statements")
            
        if not recommendations:
            recommendations.append("Summary quality is good for content generation")
            
        return recommendations