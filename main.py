# Study Notes API: save notes and ask a local AI questions about them
import os
import re
import sqlite3
from contextlib import closing

import httpx
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "data.db"))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")


def query(sql, params=()):
    """Run one statement and return (rows, last_id, affected_count)."""
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        rows = [dict(r) for r in cur.fetchall()]
        return rows, cur.lastrowid, cur.rowcount


query("""CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""")

# AI answers are kept separately from the notes
query("""CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""")

app = FastAPI(title="Study Notes API")


class NoteIn(BaseModel):
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)


class Question(BaseModel):
    question: str = Field(min_length=1)


def find_note(note_id: int):
    rows, _, _ = query("SELECT * FROM notes WHERE id = ?", (note_id,))
    if not rows:
        raise HTTPException(404, "Note not found")
    return rows[0]


@app.get("/notes")
def list_notes():
    return query("SELECT * FROM notes ORDER BY id")[0]


@app.get("/notes/{note_id}")
def get_note(note_id: int):
    return find_note(note_id)


@app.post("/notes", status_code=201)
def create_note(note: NoteIn):
    _, new_id, _ = query("INSERT INTO notes (title, content) VALUES (?, ?)",
                         (note.title, note.content))
    return find_note(new_id)


@app.put("/notes/{note_id}")
def update_note(note_id: int, note: NoteIn):
    find_note(note_id)
    query("UPDATE notes SET title = ?, content = ? WHERE id = ?",
          (note.title, note.content, note_id))
    return find_note(note_id)


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    find_note(note_id)
    query("DELETE FROM notes WHERE id = ?", (note_id,))
    return Response(status_code=204)


def related_notes(question):
    # simple keyword match: notes sharing the most words come first
    words = {w for w in re.findall(r"\w+", question.lower()) if len(w) > 3}
    scored = []
    for note in list_notes():
        text = f"{note['title']} {note['content']}".lower()
        score = len(words & set(re.findall(r"\w+", text)))
        if score:
            scored.append((score, note))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [note for _, note in scored[:3]]


@app.post("/ai/ask", status_code=201)
def ask_ai(q: Question):
    notes = related_notes(q.question)
    prompt = q.question
    if notes:
        context = "\n".join(f"- {n['title']}: {n['content']}" for n in notes)
        prompt = f"Use these notes if they help.\n{context}\n\nQuestion: {q.question}"

    try:
        r = httpx.post(f"{OLLAMA_URL}/api/generate",
                       json={"model": MODEL, "prompt": prompt, "stream": False},
                       timeout=300)
        r.raise_for_status()
        answer = r.json()["response"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        print(f"Ollama error: {e}", flush=True)
        raise HTTPException(503, "Local model unavailable. Check Ollama and the model name.")

    query("INSERT INTO history (question, answer) VALUES (?, ?)", (q.question, answer))
    return {"question": q.question, "answer": answer,
            "notes_used": [n["id"] for n in notes]}


@app.get("/history")
def history():
    return query("SELECT * FROM history ORDER BY id DESC")[0]
