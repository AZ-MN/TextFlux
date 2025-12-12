
import os
import logging
from xhtml2pdf import pisa
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_pdf_generation():
    output_filename = "test_output.pdf"
    
    # Mock font path - assuming simhei.ttf exists in backend/fonts
    # You might need to adjust this if the file doesn't exist yet
    font_dir = os.path.join(os.path.dirname(__file__), 'fonts')
    font_name = 'simhei.ttf'
    font_path = os.path.join(font_dir, font_name)
    
    if not os.path.exists(font_path):
        print(f"Font not found at {font_path}")
        return

    print(f"Using font: {font_path}")

    # HTML Content
    html_content = """
    <html>
    <head>
        <style>
            @font-face {
                font-family: 'ChineseFont';
                src: url('simhei.ttf');
            }
            body {
                font-family: 'ChineseFont', sans-serif;
            }
        </style>
    </head>
    <body>
        <p>Hello World</p>
        <p>你好，世界</p>
    </body>
    </html>
    """

    def link_callback(uri, rel):
        print(f"Link callback: uri={uri}, rel={rel}")
        if 'simhei.ttf' in uri:
            import pathlib
            return pathlib.Path(font_path).as_uri()
        return uri

    with open(output_filename, "wb") as pdf_file:
        pisa_status = pisa.CreatePDF(
            html_content, 
            dest=pdf_file,
            encoding='utf-8',
            link_callback=link_callback
        )

    if pisa_status.err:
        print("PDF generation failed")
    else:
        print(f"PDF generated successfully: {output_filename}")

if __name__ == "__main__":
    test_pdf_generation()
