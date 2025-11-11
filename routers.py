from fastapi import APIRouter
from .embedding import chunk_text, embed_chunks
from .models import TextChunkInput

router = APIRouter()

@router.post('/chunk-embed/')
def chunk_embed(input: TextChunkInput):
    chunks = chunk_text(input.text)
    embeddings = embed_chunks(chunks)
    return {
        "num_chunks": len(chunks),
        "sample_embedding": embeddings[0] if embeddings else None
    }
