from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Chunk, Document
from app.services import ingest, retrieval

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("")
async def upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    pieces = ingest.chunk_pages(ingest.extract_pages(await file.read(), file.filename or ""))
    if not pieces:
        raise HTTPException(422, "No extractable text (scanned PDFs are not supported)")
    doc = Document(filename=file.filename, chunks=[Chunk(page=p, text=t) for p, t in pieces])
    db.add(doc)
    db.commit()
    retrieval.index_chunks(doc.chunks)
    return {"id": doc.id, "filename": doc.filename, "chunks": len(doc.chunks)}


@router.get("")
def list_documents(db: Session = Depends(get_db)):
    return [{"id": d.id, "filename": d.filename, "chunks": len(d.chunks)} for d in db.query(Document)]


@router.get("/{document_id}/search")
def search(document_id: int, q: str, k: int = 5, db: Session = Depends(get_db)):
    hits = retrieval.retrieve(q, document_id, k)
    texts = {c.id: c for c in db.query(Chunk).filter(Chunk.id.in_([i for i, _ in hits]))}
    return [{"chunk_id": i, "score": s, "page": texts[i].page, "text": texts[i].text} for i, s in hits]
