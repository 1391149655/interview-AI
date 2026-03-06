"""
统一文档解析器
支持 PDF / DOCX / TXT / URL / Markdown，自动提取元数据。
实现父子文档索引：大 chunk 作为父文档，小 chunk 作为子文档。
"""
import os
import uuid
import hashlib
from typing import List, Tuple
from datetime import datetime

from langchain_core.documents import Document
from langchain_community.document_loaders import (
    PyPDFLoader, TextLoader, Docx2txtLoader, WebBaseLoader,
    UnstructuredMarkdownLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter


# ========== 文档加载 ==========

def load_file(file_path: str) -> List[Document]:
    """根据文件类型自动选择 Loader，返回 Document 列表"""
    ext = os.path.splitext(file_path)[1].lower()
    loaders = {
        ".pdf": lambda: PyPDFLoader(file_path),
        ".docx": lambda: Docx2txtLoader(file_path),
        ".doc": lambda: Docx2txtLoader(file_path),
        ".txt": lambda: TextLoader(file_path, encoding="utf-8"),
        ".md": lambda: UnstructuredMarkdownLoader(file_path),
    }
    loader_factory = loaders.get(ext)
    if not loader_factory:
        raise ValueError(f"不支持的文件格式: {ext}. 支持: {list(loaders.keys())}")

    docs = loader_factory().load()

    # 增强元数据
    for doc in docs:
        doc.metadata.update({
            "source": os.path.basename(file_path),
            "file_type": ext,
            "ingestion_time": datetime.now().isoformat(),
        })
    return docs


def load_url(url: str) -> List[Document]:
    """从 URL 加载文档"""
    docs = WebBaseLoader(url).load()
    for doc in docs:
        doc.metadata.update({
            "source": url,
            "file_type": "url",
            "ingestion_time": datetime.now().isoformat(),
        })
    return docs


# ========== 父子文档切分 ==========

def create_parent_child_chunks(
    docs: List[Document],
    parent_chunk_size: int = 2000,
    parent_chunk_overlap: int = 200,
    child_chunk_size: int = 400,
    child_chunk_overlap: int = 80,
) -> Tuple[List[Document], List[Document]]:
    """
    父子文档索引：
    - 父文档：大 chunk，保留完整上下文
    - 子文档：小 chunk，用于精确检索，带 parent_id 引用

    返回 (parent_docs, child_docs)
    """
    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=parent_chunk_size,
        chunk_overlap=parent_chunk_overlap,
        separators=["\n\n", "\n", "。", ".", " ", ""],
    )
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=child_chunk_size,
        chunk_overlap=child_chunk_overlap,
        separators=["\n\n", "\n", "。", ".", " ", ""],
    )

    parent_docs = parent_splitter.split_documents(docs)
    child_docs = []

    for parent in parent_docs:
        parent_id = hashlib.md5(parent.page_content[:200].encode()).hexdigest()
        parent.metadata["doc_id"] = parent_id
        parent.metadata["doc_type"] = "parent"

        children = child_splitter.split_documents([parent])
        for i, child in enumerate(children):
            child.metadata["parent_id"] = parent_id
            child.metadata["doc_type"] = "child"
            child.metadata["child_index"] = i

        child_docs.extend(children)

    return parent_docs, child_docs


def simple_chunk_documents(
    docs: List[Document],
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> List[Document]:
    """简单切分（向下兼容）"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", ".", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    for chunk in chunks:
        chunk.metadata["doc_type"] = "flat"
    return chunks
