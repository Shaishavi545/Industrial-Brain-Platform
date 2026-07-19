from pathlib import Path
import fitz  # PyMuPDF


class PDFLoader:

    def __init__(self, folder):
        self.folder = Path(folder)

    def load_documents(self):
        documents = []

        pdf_files = list(self.folder.rglob("*.pdf"))

        for pdf_path in pdf_files:

            doc = fitz.open(pdf_path)

            for page_num in range(len(doc)):

                page = doc.load_page(page_num)

                text = page.get_text("text")

                documents.append(
                    {
                        "id": f"{pdf_path.stem}_page_{page_num + 1}",
                        "source": pdf_path.name,
                        "path": str(pdf_path),
                        "page": page_num + 1,
                        "text": text.strip(),
                        "char_count": len(text),
                        "word_count": len(text.split())
                    }
                )

            doc.close()

        return documents