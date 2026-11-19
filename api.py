"""Optional local FastAPI interface. Run from this directory with uvicorn."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from lab import Search, workflow

app = FastAPI(title='AI Interview Lab', description='Local learning prototype; no authentication.')
search = Search()

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

@app.get('/health')
def health():
    return {'status': 'ok', 'chunks': len(search.chunks)}

@app.post('/ask')
def ask(body: Question):
    try:
        return workflow(body.question, search)
    except (ValueError, SyntaxError, ZeroDivisionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
