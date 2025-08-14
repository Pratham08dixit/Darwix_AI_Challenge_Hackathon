## Empathetic Code Reviewer (app.py)

Transforms blunt / terse code review comments into constructive, empathetic, educational feedback using Gemini + small LangChain helpers.

### Core Features
- JSON input (code snippet + list of review comments).
- Per‑comment analysis block:
  - Positive Rephrasing
  - The 'Why' (principle explanation)
  - Suggested Improvement (focused Python snippet)
  - Optional Further Reading (static or dynamic links)
- Holistic concluding summary (aggregated themes).
- Severity detection (critical / major / minor) via simple keyword heuristics.
- Principle classification (Performance, Readability & Naming, Conventions & Style).
- Optional dynamic resource search via Tavily (`TAVILY_API_KEY`).
- Offline mode (deterministic placeholders) when no network or key present.
- Single self‑contained CLI (`src/app.py`).

### Quick Start
1. Create & activate a virtual environment (recommended).
2. Install dependencies from `requirements.txt`.
3. Set your Google API key environment variable.
4. Run the reviewer.

#### Example (Windows CMD)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
set GOOGLE_API_KEY=your_key_here
:: (optional) set TAVILY_API_KEY=your_tavily_key
python -m src.app --input sample_input.json --output review_report.md
```

#### Offline mode (no network / no API key needed)
```
python -m src.app --input sample_input.json --output test_report.md --offline
```

Adjust creativity (lower = more deterministic, higher = more varied):
```
python -m src.app --input sample_input.json --output test_report.md --temperature 0.2
python -m src.app --input sample_input.json --output test_report_varied.md --temperature 0.7
```

### Input JSON Schema
```
{
  "code_snippet": "<python code string>",
  "review_comments": ["comment1", "comment2", ...]
}
```

### Output Structure
Produces a Markdown file (e.g. `review_report.md`) containing blocks like:
```
### Analysis of Comment: "<original comment>"
* **Positive Rephrasing:** ...
* **The 'Why':** ...
* **Suggested Improvement:**
```python
<focused code>
```
* **Further Reading:**
  - [Title](URL)
```
(Further Reading appears only if links are available.) A final summary paragraph closes the report.

### Approach / Design
Goal: Convert blunt review comments into supportive, instructive guidance with transparent, easily extensible code.

Key choices:
1. Strong structured prompts enforce consistent markup.
2. Stateless per-comment generation prevents tone drift.
3. Keyword heuristics (severity / principle) keep logic explainable & fast.
4. Offline deterministic mode reduces external dependencies for tests & demos.
5. Optional Tavily enrichment gracefully degrades if key missing.
6. Minimal dependency surface: no agents, retrievers, or vector stores for hackathon scope.

Error handling:
- Early JSON schema validation.
- Clear RuntimeError when `GOOGLE_API_KEY` absent in live mode.
- Soft warning if `TAVILY_API_KEY` missing (feature disabled, continues).
- Offline path avoids importing Gemini client.

Trade-offs:
- No caching (simplicity > token optimization).
- Serial generation (deterministic ordering > throughput).
- Heuristic classification (fast, but may miss nuanced intent) vs ML (future).

### Testing the Application
Test across validation, offline determinism, live richness, and variability.

1. Input Validation:
  - Remove or rename `review_comments` in `sample_input.json` -> expect ValueError.

2. Offline Deterministic Test:
```
python -m src.app --input sample_input.json --output test_report.md --offline
```
  - Confirm each block has 3 bullets + summary.

3. Live LLM Test:
```
set GOOGLE_API_KEY=your_key_here
python -m src.app --input sample_input.json --output review_report.md
```
  - Expect richer, context-specific code suggestions & nuanced tone.


Future tests could mock the LLM call & assert Markdown schema conformity.

### API Keys & Security
- Required: `GOOGLE_API_KEY` (Gemini model `gemini-2.5-flash`).
- Optional: `TAVILY_API_KEY` (dynamic resource search). Without it, only static or no links.
- Set (Windows CMD):
  - `set GOOGLE_API_KEY=your_key_here`
  - `set TAVILY_API_KEY=your_tavily_key` (optional)
- Never commit `.env` with secrets; `.gitignore` shields common patterns.
- Failure modes:
  - Missing Gemini key: RuntimeError.
  - Bad key / quota: Upstream client error surfaced.
  - Missing Tavily key: Graceful warning; script continues.
- Mitigation: Use `--offline` for demos if keys unavailable.

### Troubleshooting
| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| RuntimeError: GOOGLE_API_KEY not set | Key not exported | Set key or use `--offline` |
| ImportError langchain_google_genai | Dependency missing | `pip install -r requirements.txt` |
| Empty / malformed Markdown | Input JSON invalid | Fix JSON schema |
| Repetitive generic output | Temperature too low | Raise `--temperature` (e.g. 0.6) |
| No resource links | Missing Tavily key or no results | Set `TAVILY_API_KEY` or ignore |
| All severity = minor | Keywords not matching | Extend `SEVERITY_KEYWORDS` in code |

### Contributing / Future Enhancements
Potential next steps:
- ML classifier for severity instead of heuristics.
- Multi-language support & framework-specific principles.
- Inline patch/diff suggestions.
- Parallel generation with rate-limit backoff.
- Output schema validator + unit tests.
- Caching identical comments to lower cost.


### Environment Variables Summary
| Name | Required | Purpose |
|------|----------|---------|
| GOOGLE_API_KEY | Yes (live mode) | Access Gemini model |
| TAVILY_API_KEY | No | Enable dynamic resource link search |

### Project Layout
```
src/sample_input.json        # Sample input
review_report.md         # Generated output (after running live/offline)
src/app.py               # Main CLI script
requirements.txt         # Minimal dependencies
```

### Extend Later (Idea Bank)
- Add structured JSON output mode.
- Add HTML export with styling.
- Severity coloring in terminal output.

### License
Internal hackathon prototype – adapt as needed.

Happy empathetic reviewing!
