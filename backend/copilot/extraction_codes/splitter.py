from langchain_text_splitters import RecursiveCharacterTextSplitter


class DocumentSplitter:

    def __init__(self):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=700,
            chunk_overlap=150,
            separators=[
                "\n\n",
                "\n",
                ". ",
                " ",
                ""
            ]
        )

    def split(self, documents):

        chunks = []

        for doc in documents:

            texts = self.splitter.split_text(doc["text"])

            for i, chunk in enumerate(texts):

                chunks.append(
                    {
                        "id": f"{doc['id']}_chunk_{i}",
                        "source": doc["source"],
                        "page": doc["page"],
                        "chunk": chunk
                    }
                )

        return chunks