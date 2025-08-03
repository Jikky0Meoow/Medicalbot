"""
AI-powered question generator using Google Gemini API
Generates medical quiz questions from document content
"""
import json
import logging
import os
import asyncio
from typing import List, Dict, Optional, Any

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

class QuestionGenerator:
    """Generates medical quiz questions using Google Gemini API"""
    
    def __init__(self):
        # Using Google Gemini 2.5 Flash - free with generous limits
        self.model = "gemini-2.5-flash"
        self.api_key = os.getenv("GEMINI_API_KEY", "your-api-key-here")
        self.client = genai.Client(api_key=self.api_key)
        
        # Rate limiting - Gemini free tier allows 1500 requests per day
        self.requests_per_day = 1500
        self.max_tokens_per_request = 8000
    
    async def generate_questions(self, content: str, num_questions: int) -> List[Dict[str, Any]]:
        """
        Generate medical quiz questions from content
        
        Args:
            content: Extracted text from document
            num_questions: Number of questions to generate
            
        Returns:
            List of question dictionaries with format:
            {
                'question': str,
                'options': List[str],
                'correct_answer': int,
                'explanation': str,
                'difficulty': str
            }
        """
        try:
            # Split into batches if needed (API token limits)
            batch_size = min(10, num_questions)  # Generate max 10 questions per request
            all_questions = []
            
            batches = (num_questions + batch_size - 1) // batch_size
            
            for batch_num in range(batches):
                start_idx = batch_num * batch_size
                end_idx = min(start_idx + batch_size, num_questions)
                batch_questions = end_idx - start_idx
                
                logger.info(f"Generating batch {batch_num + 1}/{batches}: {batch_questions} questions")
                
                # Generate questions for this batch
                batch_result = await self._generate_question_batch(content, batch_questions)
                
                if batch_result:
                    all_questions.extend(batch_result)
                
                # Add delay between batches to respect rate limits
                if batch_num < batches - 1:
                    await asyncio.sleep(1)
            
            # Ensure we have the requested number of questions and randomize
            if len(all_questions) < num_questions:
                logger.warning(f"Generated {len(all_questions)} questions, requested {num_questions}")
            
            # Randomize question order to mix content from different parts of document
            import random
            random.shuffle(all_questions)
            
            return all_questions[:num_questions]
            
        except Exception as e:
            logger.error(f"Error generating questions: {e}")
            return []
    
    async def _generate_question_batch(self, content: str, num_questions: int) -> List[Dict[str, Any]]:
        """Generate a batch of questions"""
        try:
            # Prepare the prompt
            prompt = self._build_prompt(content, num_questions)
            
            # Make API call using Gemini
            response = self.client.models.generate_content(
                model=self.model,
                contents=[
                    types.Content(role="user", parts=[types.Part(text=prompt)])
                ],
                config=types.GenerateContentConfig(
                    system_instruction="You are an expert medical educator who creates high-quality quiz questions for medical students. Generate questions based ONLY on the provided content, not general medical knowledge. Always respond with valid JSON format.",
                    response_mime_type="application/json",
                    max_output_tokens=self.max_tokens_per_request,
                    temperature=0.7
                )
            )
            
            # Parse response
            result_text = response.text
            if not result_text:
                logger.error("Empty response from Gemini API")
                return []
                
            result_data = json.loads(result_text)
            
            # Validate and format questions
            questions = self._validate_questions(result_data.get('questions', []))
            
            logger.info(f"Successfully generated {len(questions)} questions in batch")
            return questions
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Raw response: {result_text}")
            return []
        except Exception as e:
            logger.error(f"Error in question generation batch: {e}")
            return []
    
    def _build_prompt(self, content: str, num_questions: int) -> str:
        """Build the prompt for question generation"""
        # Truncate content if too long
        max_content_length = 15000  # Leave room for prompt
        if len(content) > max_content_length:
            content = content[:max_content_length] + "..."
        
        prompt = f"""
Based on the following medical document content, generate {num_questions} multiple-choice quiz questions in English. Create questions from DIFFERENT SECTIONS of the document to ensure variety.

The questions should be:
1. **Directly based on the content provided** - Do NOT create generic questions like "What type of document was analyzed?"
2. **Medical/clinical in nature** - Suitable for medical students  
3. **Varied in difficulty** - Mix of basic, intermediate, and advanced levels
4. **4 options each** - One correct answer and three plausible distractors
5. **Include explanations** - Brief explanation for the correct answer
6. **From different parts** - Sample content from beginning, middle, and end of document

**IMPORTANT RULES:**
- Questions must be derived from the actual content below, not general medical knowledge
- Avoid meta-questions about the document itself
- Focus on medical facts, concepts, procedures, diagnoses, treatments mentioned in the content
- Ensure distractors are medically plausible but clearly incorrect
- Create questions from various sections to cover the entire document scope

**Document Content:**
{content}

**Required JSON Format:**
{{
    "questions": [
        {{
            "question": "Question text here?",
            "options": ["Option A", "Option B", "Option C", "Option D"],
            "correct_answer": 0,
            "explanation": "Brief explanation of why this is correct",
            "difficulty": "basic|intermediate|advanced"
        }}
    ]
}}

Generate exactly {num_questions} questions sampling from different parts of this content.
"""
        return prompt
    
    def _validate_questions(self, questions: List[Dict]) -> List[Dict[str, Any]]:
        """Validate and format generated questions"""
        validated_questions = []
        
        for i, q in enumerate(questions):
            try:
                # Check required fields
                if not all(key in q for key in ['question', 'options', 'correct_answer']):
                    logger.warning(f"Question {i+1} missing required fields")
                    continue
                
                # Validate question text
                question_text = str(q['question']).strip()
                if len(question_text) < 10:
                    logger.warning(f"Question {i+1} too short")
                    continue
                
                # Validate options
                options = q['options']
                if not isinstance(options, list) or len(options) != 4:
                    logger.warning(f"Question {i+1} must have exactly 4 options")
                    continue
                
                # Ensure all options have content
                options = [str(opt).strip() for opt in options]
                if any(len(opt) < 1 for opt in options):
                    logger.warning(f"Question {i+1} has empty options")
                    continue
                
                # Validate correct answer index
                correct_answer = q['correct_answer']
                if not isinstance(correct_answer, int) or correct_answer < 0 or correct_answer >= 4:
                    logger.warning(f"Question {i+1} has invalid correct_answer index")
                    continue
                
                # Format the question
                formatted_question = {
                    'question': question_text,
                    'options': options,
                    'correct_answer': correct_answer,
                    'explanation': str(q.get('explanation', 'No explanation provided')).strip(),
                    'difficulty': q.get('difficulty', 'intermediate')
                }
                
                validated_questions.append(formatted_question)
                
            except Exception as e:
                logger.error(f"Error validating question {i+1}: {e}")
                continue
        
        logger.info(f"Validated {len(validated_questions)} out of {len(questions)} questions")
        return validated_questions
    
    def _filter_generic_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter out generic/meta questions about the document"""
        generic_keywords = [
            'document', 'file', 'text', 'content', 'analyzed', 'reviewed',
            'what type of', 'which format', 'how many pages', 'what is the main purpose'
        ]
        
        filtered_questions = []
        
        for q in questions:
            question_lower = q['question'].lower()
            
            # Check if question contains generic keywords
            is_generic = any(keyword in question_lower for keyword in generic_keywords)
            
            if not is_generic:
                filtered_questions.append(q)
            else:
                logger.warning(f"Filtered generic question: {q['question'][:50]}...")
        
        return filtered_questions
