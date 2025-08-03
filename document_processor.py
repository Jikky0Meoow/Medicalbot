"""
Document processor for PDF, PPT, and PPTX files
Extracts text content for question generation
"""
import os
import logging
import asyncio
from typing import Optional

# Document processing libraries
try:
    import PyPDF2
    import pdfplumber
except ImportError:
    PyPDF2 = None
    pdfplumber = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

try:
    import docx
except ImportError:
    docx = None

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """Handles extraction of text from various document formats"""
    
    def __init__(self):
        self.max_content_length = 50000  # Limit content length for API
    
    async def process_file(self, file_path: str) -> Optional[str]:
        """
        Process a document file and extract text content
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Extracted text content or None if processing fails
        """
        try:
            file_extension = os.path.splitext(file_path)[1].lower()
            
            if file_extension == '.pdf':
                return await self._process_pdf(file_path)
            elif file_extension in ['.ppt', '.pptx']:
                return await self._process_powerpoint(file_path)
            elif file_extension in ['.doc', '.docx']:
                return await self._process_word(file_path)
            else:
                logger.error(f"Unsupported file format: {file_extension}")
                return None
                
        except Exception as e:
            logger.error(f"Error processing file {file_path}: {e}")
            return None
    
    async def _process_pdf(self, file_path: str) -> Optional[str]:
        """Extract text from PDF file"""
        text_content = ""
        
        try:
            # Try with pdfplumber first (better text extraction)
            if pdfplumber:
                with pdfplumber.open(file_path) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text_content += page_text + "\n"
            
            # Fallback to PyPDF2 if pdfplumber fails or unavailable
            elif PyPDF2:
                with open(file_path, 'rb') as file:
                    pdf_reader = PyPDF2.PdfReader(file)
                    for page in pdf_reader.pages:
                        text_content += page.extract_text() + "\n"
            
            else:
                logger.error("No PDF processing library available")
                return None
            
            # Clean and validate content
            text_content = self._clean_text(text_content)
            
            if len(text_content.strip()) < 100:
                logger.warning("PDF content too short or empty")
                return None
            
            return text_content[:self.max_content_length]
            
        except Exception as e:
            logger.error(f"Error processing PDF: {e}")
            return None
    
    async def _process_powerpoint(self, file_path: str) -> Optional[str]:
        """Extract text from PowerPoint file"""
        if not Presentation:
            logger.error("python-pptx library not available")
            return None
        
        try:
            text_content = ""
            presentation = Presentation(file_path)
            
            for slide_num, slide in enumerate(presentation.slides, 1):
                slide_text = f"Slide {slide_num}:\n"
                
                # Extract text from shapes
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text += shape.text + "\n"
                    
                    # Handle tables
                    if shape.shape_type == 19:  # Table type
                        try:
                            table = shape.table
                            for row in table.rows:
                                row_text = []
                                for cell in row.cells:
                                    if cell.text.strip():
                                        row_text.append(cell.text.strip())
                                if row_text:
                                    slide_text += " | ".join(row_text) + "\n"
                        except:
                            pass
                
                text_content += slide_text + "\n---\n"
            
            # Clean and validate content
            text_content = self._clean_text(text_content)
            
            if len(text_content.strip()) < 100:
                logger.warning("PowerPoint content too short or empty")
                return None
            
            return text_content[:self.max_content_length]
            
        except Exception as e:
            logger.error(f"Error processing PowerPoint: {e}")
            return None
    
    async def _process_word(self, file_path: str) -> Optional[str]:
        """Extract text from Word document"""
        if not docx:
            logger.error("python-docx library not available")
            return None
        
        try:
            doc = docx.Document(file_path)
            text_content = ""
            
            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content += paragraph.text + "\n"
            
            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_content += " | ".join(row_text) + "\n"
            
            # Clean and validate content
            text_content = self._clean_text(text_content)
            
            if len(text_content.strip()) < 100:
                logger.warning("Word document content too short or empty")
                return None
            
            return text_content[:self.max_content_length]
            
        except Exception as e:
            logger.error(f"Error processing Word document: {e}")
            return None
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        lines = [line.strip() for line in text.split('\n')]
        lines = [line for line in lines if line]  # Remove empty lines
        
        # Join with single newlines
        cleaned_text = '\n'.join(lines)
        
        # Remove excessive spaces
        import re
        cleaned_text = re.sub(r' +', ' ', cleaned_text)
        
        # Remove special characters that might cause issues
        cleaned_text = re.sub(r'[^\w\s\-.,;:()!?\n]', ' ', cleaned_text)
        
        return cleaned_text.strip()
    
    def get_content_stats(self, content: str) -> dict:
        """Get statistics about the extracted content"""
        if not content:
            return {"words": 0, "characters": 0, "lines": 0}
        
        words = len(content.split())
        characters = len(content)
        lines = len(content.split('\n'))
        
        return {
            "words": words,
            "characters": characters,
            "lines": lines
        }
