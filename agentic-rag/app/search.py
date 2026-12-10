import os

from opensearchpy import OpenSearch, helpers

from app import db, llm

INDEX = "chunks"
client = OpenSearch(os.getenv("OPENSEARCH_URL", "http://localhost:9200"))
HIDE_VECTOR = {"excludes": ["embedding"]}


def create_index():
    if client.indices.exists(index=INDEX):
        return
    client.indices.create(index=INDEX, body={
        "settings": {"index.knn": True, "number_of_replicas": 0},
        "mappings": {"properties": {
            "arxiv_id": {"type": "keyword"},
            "title": {"type": "text", "analyzer": "english"},
            "text": {"type": "text", "analyzer": "english"},
            "embedding": {"type": "knn_vector", "dimension": 1536, "space_type": "cosinesimil"},
        }},
    })


def split_into_chunks(text, size=300, overlap=50):
    words = text.split()
    step = size - overlap
    return [" ".join(words[start:start + size]) for start in range(0, len(words), step)]


def index_paper(paper):
    chunks = split_into_chunks(paper["text"])
    vectors = llm.embed(chunks)
    actions = [
        {"_index": INDEX, "_id": f"{paper['arxiv_id']}-{i}", "arxiv_id": paper["arxiv_id"], "title": paper["title"], "text": text, "embedding": vector}
        for i, (text, vector) in enumerate(zip(chunks, vectors))
    ]
    helpers.bulk(client, actions, refresh=True)
    return len(chunks)


def reindex():
    client.indices.delete(index=INDEX, ignore_unavailable=True)
    create_index()
    return {paper["arxiv_id"]: index_paper(paper) for paper in db.all_papers()}


def run_query(query, size):
    hits = client.search(index=INDEX, body={"size": size, "query": query, "_source": HIDE_VECTOR})["hits"]["hits"]
    return [hit["_source"] | {"id": hit["_id"], "score": hit["_score"]} for hit in hits]


def bm25(question, size=10):
    return run_query({"multi_match": {"query": question, "fields": ["title^2", "text"]}}, size)


def vector(question, size=10):
    return run_query({"knn": {"embedding": {"vector": llm.embed([question])[0], "k": size}}}, size)


def hybrid(question, size=5):
    scores, docs = {}, {}
    for results in (bm25(question, 20), vector(question, 20)):
        for rank, doc in enumerate(results, start=1):
            scores[doc["id"]] = scores.get(doc["id"], 0) + 1 / (60 + rank)
            docs[doc["id"]] = doc
    best = sorted(scores, key=scores.get, reverse=True)[:size]
    return [docs[chunk_id] | {"score": round(scores[chunk_id], 4)} for chunk_id in best]
