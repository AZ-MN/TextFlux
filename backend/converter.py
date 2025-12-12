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
from xhtml2pdf import pisa
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import logging
import pathlib

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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
                                # Use absolute path with forward slashes for compatibility
                                img['src'] = real_path.replace('\\', '/')

                        body = soup_item.find('body')
                        if body:
                            # Extract the inner HTML of the body
                            html_content += "".join([str(c) for c in body.contents])
                        else:
                            html_content += str(soup_item)
            else:
                raise ConversionError(f"Unsupported document input: {input_ext}")

            # Step 2: From Intermediate (HTML) to Target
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
                # Use xhtml2pdf for better HTML to PDF conversion (supports CSS, images)
                
                windows_font_dir = os.path.join(os.environ.get('WINDIR', 'C:\\Windows'), 'Fonts')
                # Try multiple common Chinese fonts
                possible_fonts = ['simhei.ttf', 'simfang.ttf', 'simkai.ttf', 'msyh.ttf']
                font_path = None
                
                for font_name in possible_fonts:
                    src_path = os.path.join(windows_font_dir, font_name)
                    if os.path.exists(src_path):
                        # Copy font to temp dir to avoid permission issues and ensure access
                        try:
                            # Use a local fonts directory instead of temp to avoid permission issues
                            local_font_dir = os.path.join(os.path.dirname(__file__), 'fonts')
                            os.makedirs(local_font_dir, exist_ok=True)
                            dest_path = os.path.join(local_font_dir, font_name)
                            
                            # Only copy if not exists or size differs (simple cache)
                            if not os.path.exists(dest_path) or os.path.getsize(src_path) != os.path.getsize(dest_path):
                                shutil.copy2(src_path, dest_path)
                            font_path = dest_path
                            logger.info(f"Using font: {font_path}")
                            break
                        except Exception as e:
                            logger.warning(f"Failed to copy font {font_name}: {e}")
                            # Fallback to source path
                            font_path = src_path
                            break
                
                font_css = ""
                if font_path:
                    try:
                        # Use a simple filename in CSS and resolve it via link_callback
                        # This is the most robust way to handle fonts in xhtml2pdf on Windows
                        font_filename = os.path.basename(font_path)
                        
                        font_css = f"""
                            @font-face {{
                                font-family: 'ChineseFont';
                                src: url('{font_filename}');
                            }}
                            html, body, div, p, span, h1, h2, h3, h4, h5, h6, li, td, th, a {{
                                font-family: 'ChineseFont', sans-serif;
                            }}
                        """
                        logger.info(f"Configured CSS for font: {font_filename}")
                    except Exception as e:
                        logger.error(f"Failed to configure font {font_path}: {e}")

                else:
                    logger.warning("No suitable Chinese font found. PDF may contain garbled text.")
                
                # Clean up HTML to ensure our font is used and remove conflicting styles
                soup_pdf = BeautifulSoup(html_content, 'html.parser')
                for tag in soup_pdf.find_all(True):
                    if tag.has_attr('style'):
                        styles = tag['style'].split(';')
                        # Remove font-family to let our CSS take precedence
                        new_styles = [s for s in styles if 'font-family' not in s.lower()]
                        tag['style'] = ';'.join(new_styles)
                
                html_content_clean = str(soup_pdf)

                full_html = f"""
                <html>
                <head>
                    <meta charset="utf-8">
                    <style>
                        {font_css}
                        img {{ max-width: 100%; height: auto; }}
                        body {{ font-size: 12pt; }}
                    </style>
                </head>
                <body>
                    {html_content_clean}
                </body>
                </html>
                """
                
                def link_callback(uri, rel):
                    # Handle font loading
                    if font_path and os.path.basename(font_path) in uri:
                        return pathlib.Path(font_path).as_uri()
                    
                    # Handle absolute paths (images)
                    # If uri is already a file:// URI, xhtml2pdf might have parsed it.
                    # But if it's a Windows path, we need to convert it to URI.
                    if os.path.exists(uri):
                        return pathlib.Path(uri).as_uri()
                        
                    return uri
                
                with open(output_path, "wb") as pdf_file:
                    pisa_status = pisa.CreatePDF(
                        full_html, 
                        dest=pdf_file,
                        encoding='utf-8',
                        link_callback=link_callback
                    )
                    
                if pisa_status.err:
                    raise ConversionError("PDF generation failed")
                    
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

