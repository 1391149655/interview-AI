"""
BM25 + 向量混合检索器
实现 Reciprocal Rank Fusion (RRF) 算法，融合关键词检索与语义检索结果。
支持父子文档回溯：检索子文档后，自动获取父文档上下文。
"""
import re
import jieba
from typing import List, Optional
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from rank_bm25 import BM25Okapi


class HybridRetriever:
    """
    混合检索器：BM25 关键词检索 + 向量语义检索，使用 RRF 融合。
    """

    def __init__(self, qdrant_client, collection_name: str, embeddings, top_k: int = 10):
        self.client = qdrant_client
        self.collection_name = collection_name
        self.embeddings = embeddings
        self.top_k = top_k

        # 向量检索器
        self.vector_store = QdrantVectorStore(
            client=self.client,
            collection_name=self.collection_name,
            embedding=self.embeddings,
        )

        # BM25 索引（延迟构建）
        self._bm25_index: Optional[BM25Okapi] = None
        self._bm25_docs: List[Document] = []

    def _tokenize(self, text: str) -> List[str]:
        """中文分词 + 英文分词"""
        # jieba 分词处理中文，空格分割处理英文
        tokens = list(jieba.cut(text))
        # 过滤空白和标点
        tokens = [t.strip().lower() for t in tokens if t.strip() and len(t.strip()) > 1]
        return tokens

    def _build_bm25_index(self):
        """从 Qdrant 加载所有文档，构建 BM25 索引"""
        all_docs = []
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            if not points:
                break
            for point in points:
                payload = point.payload or {}
                content = payload.get("page_content", "")
                metadata = payload.get("metadata", {})
                metadata["point_id"] = point.id
                all_docs.append(Document(page_content=content, metadata=metadata))
            if offset is None:
                break

        if not all_docs:
            self._bm25_index = None
            self._bm25_docs = []
            return

        tokenized_corpus = [self._tokenize(doc.page_content) for doc in all_docs]
        self._bm25_index = BM25Okapi(tokenized_corpus)
        self._bm25_docs = all_docs

    def _bm25_search(self, query: str, top_k: int) -> List[Document]:
        """BM25 关键词检索"""
        if self._bm25_index is None or len(self._bm25_docs) == 0:
            self._build_bm25_index()

        if self._bm25_index is None:
            return []

        tokenized_query = self._tokenize(query)
        scores = self._bm25_index.get_scores(tokenized_query)

        # 按分数排序，取 top_k
        scored_docs = sorted(
            zip(self._bm25_docs, scores),
            key=lambda x: x[1],
            reverse=True,
        )
        return [doc for doc, score in scored_docs[:top_k] if score > 0]

    def _vector_search(self, query: str, top_k: int) -> List[Document]:
        """向量语义检索"""
        retriever = self.vector_store.as_retriever(
            search_type="mmr",
            search_kwargs={"k": top_k, "fetch_k": top_k * 3},
        )
        return retriever.invoke(query)

    def _reciprocal_rank_fusion(
        self,
        result_lists: List[List[Document]],
        k: int = 60,
    ) -> List[Document]:
        """
        Reciprocal Rank Fusion (RRF) 算法
        将多路检索结果合并为统一排序。
        RRF score = sum(1 / (k + rank_i)) for each result list
        """
        doc_scores = {}  # content_hash -> (score, doc)

        for results in result_lists:
            for rank, doc in enumerate(results):
                content_key = hash(doc.page_content[:200])
                current_score = doc_scores.get(content_key, (0.0, doc))[0]
                rrf_score = 1.0 / (k + rank + 1)
                doc_scores[content_key] = (current_score + rrf_score, doc)

        # 按融合分数排序
        sorted_docs = sorted(doc_scores.values(), key=lambda x: x[0], reverse=True)
        return [doc for _, doc in sorted_docs]

    def _retrieve_parent_docs(self, child_docs: List[Document]) -> List[Document]:
        """
        父子文档回溯：如果检索到子文档，自动获取其父文档以提供更完整的上下文。
        """
        parent_ids = set()
        non_child_docs = []

        for doc in child_docs:
            parent_id = doc.metadata.get("parent_id")
            if parent_id:
                parent_ids.add(parent_id)
            else:
                non_child_docs.append(doc)

        if not parent_ids:
            return child_docs

        # 从 Qdrant 中查找父文档
        parent_docs = []
        all_points, _ = self.client.scroll(
            collection_name=self.collection_name,
            limit=500,
            with_payload=True,
            with_vectors=False,
        )
        for point in all_points:
            payload = point.payload or {}
            metadata = payload.get("metadata", {})
            if metadata.get("doc_id") in parent_ids:
                content = payload.get("page_content", "")
                parent_docs.append(Document(page_content=content, metadata=metadata))

        # 合并：父文档（完整上下文）+ 非子文档
        return parent_docs + non_child_docs

    def retrieve(self, query: str, use_parent_child: bool = True) -> List[Document]:
        """
        混合检索主方法：
        1. BM25 关键词检索
        2. 向量语义检索
        3. RRF 融合
        4. 可选：父子文档回溯
        """
        bm25_results = self._bm25_search(query, self.top_k)
        vector_results = self._vector_search(query, self.top_k)

        # RRF 融合
        fused_results = self._reciprocal_rank_fusion([bm25_results, vector_results])

        # 截取 top_k
        top_results = fused_results[: self.top_k]

        # 父子文档回溯
        if use_parent_child:
            top_results = self._retrieve_parent_docs(top_results)

        return top_results

    def refresh_bm25_index(self):
        """手动刷新 BM25 索引（新增文档后调用）"""
        self._build_bm25_index()
