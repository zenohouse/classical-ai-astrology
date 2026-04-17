import os
import sys
import sqlite3
import fitz  # PyMuPDF
import hashlib
import signal
from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

class TimeoutException(Exception):
    pass

def timeout_handler(signum, frame):
    raise TimeoutException("API call timed out after 120 seconds")

# -------------------------------------------------------------------
# CONSTANTS & SETUP
# -------------------------------------------------------------------
DB_PATH = 'astrology_app/database/astrology.db'

# Hardcoded valid topics to enforce semantic purity for the orchestrator
VALID_TOPICS = [
    'career', 'relationships', 'marriage', 'health', 'money', 'travel', 
    'beginnings', 'luck', 'timing', 'dignities', 'aspects', 'houses', 'time_lords'
]

# -------------------------------------------------------------------
# SCHEMA DEFINITIONS (The Semantic Layer)
# -------------------------------------------------------------------
# By using Pydantic, we FORCE Gemini to return strict classical rules
# rather than conversational fluff.

class ClassicalRule(BaseModel):
    title: str = Field(description="A short, precise title for the rule.")
    statement: str = Field(description="The actual astrological mechanism (e.g. 'If Saturn and Venus are in Pisces...')")
    normalized_meaning: str = Field(description="The concrete, human-readable outcome or prediction of the rule.")
    rule_family: str = Field(description="One of: 'natal', 'mundane', 'aspects', 'dignities', 'predictive'")
    time_scope: str = Field(description="Usually 'natal' or 'mundane'")
    entities: List[str] = Field(description="Exact astrological entities mentioned (e.g. 'Sun', 'Mars', 'Aries', '10th House')")
    topics: List[str] = Field(description=f"Must pick applicable topics strictly from this list: {VALID_TOPICS}")
    quote_reference: str = Field(description="A verbatim quote from the text proving this rule is real.")

class ExtractionResult(BaseModel):
    rules: List[ClassicalRule]

# -------------------------------------------------------------------
# PIPELINE FUNCTIONS
# -------------------------------------------------------------------

def setup_source(db_conn, pdf_path: str) -> str:
    """Ensures the source exists in the DB so rules have provenance."""
    filename = os.path.basename(pdf_path)
    authority = "Unknown"
    title = filename.replace('.pdf', '').replace('_', ' ')
    
    if "Valens" in filename:
        authority = "Vettius Valens"
    elif "Ptolemy" in filename:
        authority = "Claudius Ptolemy"
    elif "Firmicus" in filename:
        authority = "Firmicus Maternus"
    elif "Lilly" in filename:
        authority = "William Lilly"
    elif "Bonatti" in filename:
        authority = "Guido Bonatti"
    elif "Dorotheus" in filename:
        authority = "Dorotheus of Sidon"
    elif "Abu_Ali_Khayat" in filename:
        authority = "Abu Ali Khayat"
    elif "Robson" in filename:
        authority = "Vivian Robson"
    elif "Robert_Hand" in filename:
        authority = "Robert Hand"
    elif "Paulus" in filename:
        authority = "Paulus Alexandrinus"
    elif "Biruni" in filename:
        authority = "Al-Biruni"
    elif "Rhetorius" in filename:
        authority = "Rhetorius the Egyptian"
    elif "Sahl" in filename:
        authority = "Sahl & Masha'allah"
        
    source_id = f"src_{filename.lower().replace('.pdf', '')}"
    
    cursor = db_conn.cursor()
    cursor.execute("SELECT id FROM sources WHERE id = ?", (source_id,))
    row = cursor.fetchone()
    if row:
        return row[0]
    
    cursor.execute('''
        INSERT INTO sources 
        (id, authority, work_title, tradition, source_type, file_path, created_at, updated_at) 
        VALUES (?, ?, ?, 'Classical', 'book', ?, datetime('now'), datetime('now'))
    ''', (source_id, authority, title, pdf_path))
    db_conn.commit()
    return source_id

def ensure_entities_and_topics(cursor, rule: ClassicalRule):
    """Dynamically creates any entities or topics that don't exist yet."""
    # Entities
    entity_ids = []
    for e in rule.entities:
        e_slug = e.lower().replace(' ', '_')
        e_id = f"ent:{e_slug}"
        cursor.execute("INSERT OR IGNORE INTO entities (id, entity_type, slug, name, created_at, updated_at) VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))", 
                       (e_id, 'auto', e_slug, e))
        entity_ids.append(e_id)
        
    # Topics
    topic_ids = []
    for t in rule.topics:
        if t not in VALID_TOPICS: continue
        t_slug = t.lower()
        t_id = f"topic:{t_slug}"
        cursor.execute("INSERT OR IGNORE INTO topics (id, slug, name) VALUES (?, ?, ?)", 
                       (t_id, t_slug, t))
        topic_ids.append(t_id)
        
    return entity_ids, topic_ids

def ingest_rules(db_conn, source_id: str, authority: str, extracted_rules: List[ClassicalRule]):
    cursor = db_conn.cursor()
    
    for r in extracted_rules:
        # Generate a unique ID for the rule
        hash_digest = hashlib.md5((r.title + r.statement).encode('utf-8')).hexdigest()[:12]
        rule_id = f"rule:{source_id}:{hash_digest}"
        
        # 1. Insert Rule
        cursor.execute('''
            INSERT OR IGNORE INTO rules 
            (id, source_id, authority, tradition, rule_family, title, statement, normalized_meaning, time_scope, created_at, updated_at)
            VALUES (?, ?, ?, 'Classical', ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        ''', (rule_id, source_id, authority, r.rule_family, r.title, r.statement, r.normalized_meaning, r.time_scope))
        
        # 2. Get/Create Semantic Links
        entity_ids, topic_ids = ensure_entities_and_topics(cursor, r)
        
        # 3. Link Entities
        for e_id in entity_ids:
            cursor.execute("INSERT OR IGNORE INTO rule_entities (rule_id, entity_id) VALUES (?, ?)", (rule_id, e_id))
            
        # 4. Link Topics
        for t_id in topic_ids:
            cursor.execute("INSERT OR IGNORE INTO rule_topics (rule_id, topic_id) VALUES (?, ?)", (rule_id, t_id))
            
    db_conn.commit()

def run_extraction(pdf_path: str, start_page: int, end_page: int):
    # Ensure API Key is available
    if not os.environ.get("GEMINI_API_KEY"):
        print("ERROR: GEMINI_API_KEY environment variable is required.")
        sys.exit(1)
        
    print(f"Opening {pdf_path} (Pages {start_page} to {end_page})...")
    doc = fitz.open(pdf_path)
    
    db_conn = sqlite3.connect(DB_PATH)
    source_id = setup_source(db_conn, pdf_path)
    
    # Get Authority to pass to ingest_rules
    cursor = db_conn.cursor()
    cursor.execute("SELECT authority FROM sources WHERE id = ?", (source_id,))
    authority = cursor.fetchone()[0]
    
    # Initialize the modern Gemini SDK
    client = genai.Client()
    
    # Process page by page (or logical chunks)
    for page_num in range(start_page, min(end_page + 1, len(doc))):
        text = doc[page_num].get_text("text")
        if len(text.strip()) < 100:
            continue # Skip blank/short pages
            
        print(f"\nProcessing Page {page_num}...")
        
        prompt = f"""
        You are a master classical astrologer. Extract ALL astrological rules, dignities, aspects, 
        and judgments from the following text into the requested JSON schema.
        IGNORE purely mathematical or astronomical calculation rules (e.g. how to calculate lots, finding maximum elongation, years divided by X, etc). 
        Extract ONLY interpretive and judgement rules (e.g. what happens when a planet is in a sign/house/aspect).
        Ignore philosophical fluff; extract ONLY the concrete mechanical interpretive rules and outcomes.
        
        TEXT:
        {text}
        """
        
        try:
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(120)
            # We use gemini-3.1-pro for high-fidelity classical extraction
            # Passing the Pydantic schema guarantees perfectly semantic outputs
            response = client.models.generate_content(
                model='gemini-3.1-flash-lite-preview',
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ExtractionResult,
                    temperature=0.1 # Low temp for factual extraction
                )
            )
            signal.alarm(0)
            
            # The SDK automatically validates and parses the JSON against the Pydantic model
            result = response.parsed
            
            if result and result.rules:
                print(f" -> Extracted {len(result.rules)} classical rules. Ingesting to SQLite...")
                ingest_rules(db_conn, source_id, authority, result.rules)
            else:
                print(" -> No actionable rules found on this page.")
                
        except TimeoutException as e:
            print(f" -> Failed to process page {page_num} (Timeout): {e}")
        except Exception as e:
            signal.alarm(0)
            print(f" -> Failed to process page {page_num}: {e}")

    db_conn.close()
    print("\nExtraction complete! The semantic knowledge base has been updated.")

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python3 batch_extract_gemini.py <pdf_path> <start_page> <end_page>")
        sys.exit(1)
        
    pdf = sys.argv[1]
    start = int(sys.argv[2])
    end = int(sys.argv[3])
    run_extraction(pdf_path=pdf, start_page=start, end_page=end)