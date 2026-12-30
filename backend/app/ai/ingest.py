import os

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


class UnsupportedFileError(ValueError):
    pass


def load_document(file_path):
    extension = os.path.splitext(file_path)[1].lower()
    if extension == ".pdf":
        loader = PyPDFLoader(file_path)
    elif extension == ".docx":
        loader = Docx2txtLoader(file_path)
    elif extension == ".txt":
        # autodetect avoids crashes on text files saved in non-UTF-8 encodings
        loader = TextLoader(file_path, autodetect_encoding=True)
    elif extension == ".md":
        loader = TextLoader(file_path, autodetect_encoding=True)
    else:
        raise UnsupportedFileError("Unsupported file type. Use PDF, DOCX, MD or TXT.")
    return loader.load()


def split_documents(documents):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        add_start_index=True,
    )
    chunks = splitter.split_documents(documents)
    # drop chunks that are only whitespace
    return [chunk for chunk in chunks if chunk.page_content.strip()]
