import os
import tempfile
import shutil
from enum import Enum
import pandas as pd
import markdown
import markdownify
from bs4 import BeautifulSoup
from docx import Document
from fpdf import FPDF
import ebooklib
from ebooklib import epub
import mammoth
import logging
import pathlib
import base64
import mimetypes
from urllib.parse import unquote
import re
import io

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =============================================================================
# FONT REGISTRATION FOR PDF CHINESE SUPPORT (ReportLab)
# =============================================================================
def _register_chinese_fonts():
    """Register Chinese fonts with ReportLab."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    
    font_paths = [
        os.path.join(os.path.dirname(__file__), 'fonts', 'simhei.ttf'),
        "C:\\Windows\\Fonts\\simhei.ttf",
        "C:\\Windows\\Fonts\\msyh.ttf",
        "C:\\Windows\\Fonts\\simsun.ttc",
    ]
    
    font_path = None
    for path in font_paths:
        if os.path.exists(path):
            font_path = path
            break
    
    if not font_path:
        logger.warning("No Chinese font found")
        return None
    
    try:
        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
        logger.info(f"Registered Chinese font: {font_path}")
        return 'ChineseFont'
    except Exception as e:
        logger.warning(f"Failed to register Chinese font: {e}")
        return None

_chinese_font_name = _register_chinese_fonts()

class Format(str, Enum):
    MD = "md"
    MARKDOWN = "markdown"
    HTML = "html"
    HTM = "htm"
    CSV = "csv"
    TXT = "txt"
    DOCX = "docx"
    XLSX = "xlsx"
    XLS = "xls"
    PDF = "pdf"
    EPUB = "epub"

class ConversionError(Exception):
    pass

class Converter:
    def __init__(self):
        pass

    def _read_text(self, path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            try:
                with open(path, 'r', encoding='gbk') as f:
                    return f.read()
            except UnicodeDecodeError:
                 # Last resort, try latin-1 or ignore errors
                with open(path, 'r', encoding='latin-1') as f:
                    return f.read()

    def convert(self, input_path: str, output_format: str) -> str:
        """
        Converts the input file to the output format.
        Returns the path to the generated file.
        """
        input_ext = os.path.splitext(input_path)[1].lower().replace('.', '')
        output_ext = output_format.lower()

        if input_ext == output_ext:
            return input_path

        # Create a temporary output file
        fd, output_path = tempfile.mkstemp(suffix=f'.{output_ext}')
        os.close(fd)

        try:
            # Dispatch based on input type
            if input_ext in ['csv', 'xlsx', 'xls']:
                self._convert_tabular(input_path, input_ext, output_path, output_ext)
            elif input_ext in ['md', 'markdown', 'html', 'htm', 'txt', 'docx', 'epub']:
                self._convert_document(input_path, input_ext, output_path, output_ext)
            else:
                raise ConversionError(f"Unsupported input format: {input_ext}")
            
            return output_path
        except Exception as e:
            logger.error(f"Conversion failed: {e}", exc_info=True)
            if os.path.exists(output_path):
                try:
                    os.remove(output_path)
                except:
                    pass
            raise e

    def _convert_tabular(self, input_path, input_ext, output_path, output_ext):
        # Load data
        if input_ext == 'csv':
            try:
                df = pd.read_csv(input_path, encoding='utf-8')
            except UnicodeDecodeError:
                df = pd.read_csv(input_path, encoding='gbk')
        elif input_ext in ['xlsx', 'xls']:
            df = pd.read_excel(input_path)
        else:
            raise ConversionError(f"Unknown tabular format: {input_ext}")

        # Save data
        if output_ext == 'csv':
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        elif output_ext == 'xlsx':
            df.to_excel(output_path, index=False)
        elif output_ext == 'html':
            df.to_html(output_path, index=False, encoding='utf-8')
        elif output_ext == 'md' or output_ext == 'markdown':
            df.to_markdown(output_path, index=False)
        elif output_ext == 'txt':
            df.to_string(output_path, index=False)
        elif output_ext == 'json':
            df.to_json(output_path, orient='records', force_ascii=False)
        else:
            raise ConversionError(f"Cannot convert tabular data to {output_ext}")

    def _convert_document(self, input_path, input_ext, output_path, output_ext):
        # Strategy: Convert everything to HTML first (Intermediate), then to Target
        # Exception: If target is MD and source is HTML, direct.
        
        # Use a temporary directory for extracting resources (images) if needed
        with tempfile.TemporaryDirectory() as temp_dir:
            html_content = ""
            
            # Step 1: To Intermediate (HTML)
            if input_ext in ['md', 'markdown']:
                text = self._read_text(input_path)
                html_content = markdown.markdown(text)
            elif input_ext in ['html', 'htm']:
                html_content = self._read_text(input_path)
            elif input_ext == 'txt':
                text = self._read_text(input_path)
                # Simple text to html
                html_content = f"<pre>{text}</pre>"
            elif input_ext == 'docx':
                # Use mammoth for better DOCX to HTML conversion (preserves images/styles)
                with open(input_path, "rb") as docx_file:
                    result = mammoth.convert_to_html(docx_file)
                    html_content = result.value
            elif input_ext == 'epub':
                book = epub.read_epub(input_path)
                
                # Extract all items to temp_dir to handle images
                for item in book.get_items():
                    # item.get_name() returns path inside epub, e.g. "OEBPS/images/cover.jpg"
                    item_rel_path = item.get_name()
                    item_abs_path = os.path.join(temp_dir, item_rel_path)
                    
                    # Ensure directory exists
                    os.makedirs(os.path.dirname(item_abs_path), exist_ok=True)
                    
                    # Write content
                    with open(item_abs_path, 'wb') as f:
                        f.write(item.get_content())
                
                # Extract CSS styles from EPUB
                epub_css = ""
                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_STYLE:
                        try:
                            css_content = item.get_content().decode('utf-8', errors='ignore')
                            # Remove font-family declarations to let our font take over
                            import re
                            css_content = re.sub(r'font-family\s*:[^;]+;?', '', css_content)
                            epub_css += css_content + "\n"
                        except:
                            pass
                
                if epub_css:
                    html_content = f"<style>\n{epub_css}\n</style>\n"
                    logger.info("Extracted CSS styles from EPUB")

                # Iterate through items in spine order to maintain correct reading order
                for item_id in book.spine:
                    item = book.get_item_with_id(item_id[0])
                    if item and item.get_type() == ebooklib.ITEM_DOCUMENT:
                        soup_item = BeautifulSoup(item.get_content(), 'html.parser')
                        
                        # Fix image paths to point to extracted files in temp_dir
                        for img in soup_item.find_all('img'):
                            src = img.get('src')
                            if src:
                                # src is relative to the current html file inside epub
                                # e.g. html is "OEBPS/text/chap1.html", src is "../images/img1.jpg"
                                # We need to resolve this to absolute path on disk
                                
                                html_item_dir = os.path.dirname(item.get_name())
                                # Normalize src for OS
                                src_norm = src.replace('/', os.sep)
                                
                                # Resolve relative path
                                abs_path_in_epub = os.path.normpath(os.path.join(html_item_dir, src_norm))
                                
                                # Full path on disk
                                real_path = os.path.join(temp_dir, abs_path_in_epub)
                                
                                # Update src to absolute path for xhtml2pdf
                                # Use file URI to avoid ambiguity on Windows
                                img['src'] = pathlib.Path(real_path).as_uri()

                        body = soup_item.find('body')
                        if body:
                            # Extract the inner HTML of the body
                            html_content += "".join([str(c) for c in body.contents])
                        else:
                            html_content += str(soup_item)
            else:
                raise ConversionError(f"Unsupported document input: {input_ext}")

            # Step 2: From Intermediate (HTML) to Target
            
            # Common step: Embed images as Base64 for HTML and PDF outputs
            # This ensures images work even if temp files are deleted or paths are tricky
            if output_ext in ['html', 'htm', 'pdf']:
                soup_embed = BeautifulSoup(html_content, 'html.parser')
                for img in soup_embed.find_all('img'):
                    src = img.get('src')
                    if src:
                        local_path = None
                        # Handle file:// URIs if present
                        if src.startswith('file:///'):
                            path_part = src[8:]
                            # Unquote URL-encoded characters (e.g. %20 -> space)
                            path_part = unquote(path_part)
                            if os.name == 'nt':
                                path_part = path_part.replace('/', '\\')
                            local_path = path_part
                            logger.info(f"Processing file URI: {src} -> {local_path}")
                        # Handle absolute paths
                        elif os.path.isabs(src) or os.path.exists(src):
                            local_path = src
                            logger.info(f"Processing absolute path: {src}")
                        # Handle relative paths (relative to temp_dir)
                        elif temp_dir:
                            potential_path = os.path.join(temp_dir, src.replace('/', os.sep))
                            if os.path.exists(potential_path):
                                local_path = potential_path
                                logger.info(f"Processing relative path: {src} -> {local_path}")
                        
                        if local_path:
                            if os.path.exists(local_path):
                                try:
                                    mime_type, _ = mimetypes.guess_type(local_path)
                                    if not mime_type:
                                        mime_type = 'image/jpeg'
                                    
                                    with open(local_path, "rb") as img_f:
                                        img_b64 = base64.b64encode(img_f.read()).decode('utf-8')
                                        img['src'] = f"data:{mime_type};base64,{img_b64}"
                                    logger.info(f"Successfully embedded image: {local_path}")
                                except Exception as e:
                                    logger.warning(f"Failed to embed image {local_path}: {e}")
                            else:
                                logger.warning(f"Image file not found: {local_path}")
                        else:
                            logger.warning(f"Could not resolve image path: {src}")
                
                # Update html_content with embedded images
                html_content = str(soup_embed)

            if output_ext in ['html', 'htm']:
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)
            elif output_ext in ['md', 'markdown']:
                md_text = markdownify.markdownify(html_content)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(md_text)
            elif output_ext == 'txt':
                soup = BeautifulSoup(html_content, 'html.parser')
                text = soup.get_text()
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(text)
            elif output_ext == 'docx':
                # Basic HTML to DOCX (Text only for MVP)
                doc = Document()
                soup = BeautifulSoup(html_content, 'html.parser')
                # Very basic: just take paragraphs
                for p in soup.find_all(['p', 'h1', 'h2', 'h3', 'div']):
                    doc.add_paragraph(p.get_text())
                if not soup.find_all(['p', 'h1', 'h2', 'h3', 'div']):
                    # Fallback if no tags found
                    doc.add_paragraph(soup.get_text())
                doc.save(output_path)
            elif output_ext == 'pdf':
                # Use ReportLab Platypus for PDF generation
                # This has good CJK support with proper text wrapping
                from reportlab.lib.pagesizes import A4
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib.units import cm
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
                from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
                
                # Parse HTML
                soup_pdf = BeautifulSoup(html_content, 'html.parser')
                
                # Create PDF document
                pdf_doc = SimpleDocTemplate(
                    output_path,
                    pagesize=A4,
                    rightMargin=2*cm,
                    leftMargin=2*cm,
                    topMargin=2*cm,
                    bottomMargin=2*cm
                )
                
                # Setup styles
                styles = getSampleStyleSheet()
                
                # Font to use
                font_name = _chinese_font_name if _chinese_font_name else 'Helvetica'
                
                # Create custom styles with Chinese font
                normal_style = ParagraphStyle(
                    'ChineseNormal',
                    parent=styles['Normal'],
                    fontName=font_name,
                    fontSize=12,
                    leading=20,
                    alignment=TA_JUSTIFY,
                    wordWrap='CJK',  # Enable CJK word wrapping
                )
                
                heading1_style = ParagraphStyle(
                    'ChineseH1',
                    parent=styles['Heading1'],
                    fontName=font_name,
                    fontSize=18,
                    leading=24,
                    spaceAfter=12,
                    wordWrap='CJK',
                )
                
                heading2_style = ParagraphStyle(
                    'ChineseH2',
                    parent=styles['Heading2'],
                    fontName=font_name,
                    fontSize=16,
                    leading=22,
                    spaceAfter=10,
                    wordWrap='CJK',
                )
                
                heading3_style = ParagraphStyle(
                    'ChineseH3',
                    parent=styles['Heading3'],
                    fontName=font_name,
                    fontSize=14,
                    leading=20,
                    spaceAfter=8,
                    wordWrap='CJK',
                )
                
                # Build story (content)
                story = []
                
                # Process each element
                for element in soup_pdf.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'img']):
                    if element.name == 'img':
                        # Handle images
                        src = element.get('src', '')
                        if src.startswith('data:'):
                            # Base64 image
                            try:
                                # Extract base64 data
                                header, data = src.split(',', 1)
                                img_data = base64.b64decode(data)
                                img_buffer = io.BytesIO(img_data)
                                
                                # Create ReportLab image
                                img = RLImage(img_buffer)
                                
                                # Scale to fit page width
                                max_width = A4[0] - 4*cm  # Page width minus margins
                                max_height = A4[1] - 6*cm  # Leave room for text
                                
                                # Calculate scale
                                if img.drawWidth > max_width:
                                    scale = max_width / img.drawWidth
                                    img.drawWidth = max_width
                                    img.drawHeight *= scale
                                
                                if img.drawHeight > max_height:
                                    scale = max_height / img.drawHeight
                                    img.drawHeight = max_height
                                    img.drawWidth *= scale
                                
                                story.append(img)
                                story.append(Spacer(1, 0.5*cm))
                            except Exception as e:
                                logger.warning(f"Failed to process image: {e}")
                    elif element.name == 'h1':
                        text = element.get_text().strip()
                        if text:
                            story.append(Paragraph(text, heading1_style))
                            story.append(Spacer(1, 0.3*cm))
                    elif element.name == 'h2':
                        text = element.get_text().strip()
                        if text:
                            story.append(Paragraph(text, heading2_style))
                            story.append(Spacer(1, 0.2*cm))
                    elif element.name in ['h3', 'h4', 'h5', 'h6']:
                        text = element.get_text().strip()
                        if text:
                            story.append(Paragraph(text, heading3_style))
                            story.append(Spacer(1, 0.2*cm))
                    elif element.name in ['p', 'div']:
                        text = element.get_text().strip()
                        if text:
                            # Escape special XML characters for ReportLab
                            text = text.replace('&', '&amp;')
                            text = text.replace('<', '&lt;')
                            text = text.replace('>', '&gt;')
                            story.append(Paragraph(text, normal_style))
                            story.append(Spacer(1, 0.2*cm))
                
                # If no content found, try getting all text
                if not story:
                    text = soup_pdf.get_text().strip()
                    if text:
                        text = text.replace('&', '&amp;')
                        text = text.replace('<', '&lt;')
                        text = text.replace('>', '&gt;')
                        story.append(Paragraph(text, normal_style))
                
                # Build PDF
                if story:
                    pdf_doc.build(story)
                    logger.info("PDF generated successfully with ReportLab")
                else:
                    raise ConversionError("No content to convert to PDF")
                    
            elif output_ext == 'epub':
                book = epub.EpubBook()
                book.set_identifier('id123456')
                book.set_title('Converted Document')
                book.set_language('en')
                
                c1 = epub.EpubHtml(title='Content', file_name='content.xhtml', lang='en')
                c1.content = html_content
                book.add_item(c1)
                
                book.add_item(epub.EpubNcx())
                book.add_item(epub.EpubNav())
                
                book.spine = ['nav', c1]
                
                epub.write_epub(output_path, book, {})
            else:
                raise ConversionError(f"Cannot convert document to {output_ext}")

