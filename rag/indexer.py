"""
文档索引器
封装 文档解析 → 切分 → 嵌入 → 写入 Qdrant 的完整流程。
消除原 server.py 中 add_urls / add_pdfs / add_texts 的重复代码。
"""
from typing import List, Optional
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import models

from rag.document_parser import (
    load_file,
    load_url,
    create_parent_child_chunks,
    simple_chunk_documents,
)
from app.core import config


def ensure_collection(client, collection_name: str, vector_size: int = 1024):
    """确保 Qdrant 集合存在，不存在则创建"""
    if not client.collection_exists(collection_name):
        print(f"集合 {collection_name} 不存在，正在创建...")
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )


def index_documents(
    client,
    collection_name: str,
    documents: List[Document],
    use_parent_child: bool = True,
):
    """
    将文档切分并写入 Qdrant。

    参数:
        client: Qdrant 客户端
        collection_name: 集合名
        documents: 原始 Document 列表
        use_parent_child: 是否使用父子文档索引
    """
    ensure_collection(client, collection_name)
    embeddings = config.get_embeddings()

    if use_parent_child:
        parent_docs, child_docs = create_parent_child_chunks(documents)
        all_chunks = parent_docs + child_docs
        print(f"父子索引：父文档 {len(parent_docs)} 个，子文档 {len(child_docs)} 个")
    else:
        all_chunks = simple_chunk_documents(documents)
        print(f"平面索引：{len(all_chunks)} 个 chunk")

    if not all_chunks:
        print("警告：没有可索引的文档片段")
        return 0

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
    )
    vector_store.add_documents(all_chunks)
    print(f"成功写入 {len(all_chunks)} 个文档片段到 {collection_name}")
    return len(all_chunks)


def index_file(
    client,
    file_path: str,
    collection_name: Optional[str] = None,
    use_parent_child: bool = True,
) -> int:
    """从文件路径索引文档"""
    collection_name = collection_name or config.QDRANT_COLLECTION
    docs = load_file(file_path)
    return index_documents(client, collection_name, docs, use_parent_child)


def index_url(
    client,
    url: str,
    collection_name: Optional[str] = None,
    use_parent_child: bool = True,
) -> int:
    """从 URL 索引文档"""
    collection_name = collection_name or config.QDRANT_COLLECTION
    docs = load_url(url)
    return index_documents(client, collection_name, docs, use_parent_child)
