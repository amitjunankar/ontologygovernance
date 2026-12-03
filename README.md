# Ontology Governance & GitHub Sync API

FastAPI web application for validating, approving/rejecting, auditing, and automatically pushing ontology changes (Turtle, RDF/XML, JSON-LD, N-Triples) to a configurable GitHub repository.

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your GITHUB_TOKEN and GITHUB_REPO
   ```
3. Run the server:
   ```bash
   uvicorn app.main:app --reload
   ```
4. Open Swagger UI at `http://127.0.0.1:8000/docs`.
