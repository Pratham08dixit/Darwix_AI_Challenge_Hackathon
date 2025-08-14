
from __future__ import annotations
import os
import json
import argparse
from typing import List, Dict
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.schema import SystemMessage, HumanMessage
from dotenv import load_dotenv
load_dotenv() 

SYSTEM_PROMPT = (
    "You are an empathetic, senior software engineer mentor. "
    "You transform terse or blunt code review comments into constructive, warm, concise, and educational guidance. "
    "Tone rules: supportive, specific, never patronizing, no fluff. Provide clear reasoning and a focused code improvement. "
    "If the original comment is very harsh, gently acknowledge the intent and reframe it positively. "
    "Stick to the requested markdown structure. Avoid extra sections or greetings."
)

SECTION_INSTRUCTIONS = (
    "For the given comment produce ONLY the three bullet sections exactly as follows (no extra commentary):\n"
    "* **Positive Rephrasing:** <one or two sentences>\n"
    "* **The 'Why':** <concise principle explanation (performance, readability, convention, correctness, etc.)>\n"
    "* **Suggested Improvement:**\n"
    "```python\n<improved focused code snippet>\n```\n"
    "Requirements: \n"
    "- Keep code block minimal & self-contained. \n"
    "- Reflect the original function name when appropriate. \n"
    "- Do not invent unrelated optimizations. \n"
    "- If comment is about naming, show only the changed fragment. \n"
)

SUMMARY_PROMPT = (
    "Create a short concluding paragraph (3-5 sentences) encouraging the developer, summarizing the main improvement themes (e.g., naming, readability, performance, Python idioms). "
    "Be specific but upbeat. Do not restate each comment verbatim. No bullet list—just a friendly paragraph."
)

SEVERITY_KEYWORDS = {
    "critical": ["bug", "crash", "security", "incorrect", "fails", "broken", "overflow"],
    "major": ["inefficient", "performance", "slow", "race", "complex", "scalability"],
    "minor": ["nit", "style", "naming", "readability", "typo", "redundant", "cleanup"],
}

def detect_severity(comment: str) -> str:
    c = comment.lower()
    for level, keywords in SEVERITY_KEYWORDS.items():
        if any(word in c for word in keywords):
            return level
    return "minor"  # default

PRINCIPLE_KEYWORDS = [
    ("Performance", ["inefficient", "performance", "optimize", "slow", "complexity"]),
    ("Readability & Naming", ["naming", "readability", "clarity", "variable"]),
    ("Conventions & Style", ["pep8", "boolean", "== true", "== false", "style"]),
]

RESOURCE_LINKS = {
    "Performance": [
        ("Time Complexity Basics", "https://wiki.python.org/moin/TimeComplexity"),
        ("List Comprehensions (Python docs)", "https://docs.python.org/3/tutorial/datastructures.html#list-comprehensions"),
    ],
    "Readability & Naming": [
        ("PEP 8: Naming Conventions", "https://peps.python.org/pep-0008/#naming-conventions"),
        ("Clean Code Summary (Naming)", "https://martinfowler.com/bliki/CodeSmell.html"),
    ],
    "Conventions & Style": [
        ("PEP 8 (Style Guide)", "https://peps.python.org/pep-0008/"),
    ],
}

# Initialize Tavily search 
tavily_key = os.getenv("TAVILY_API_KEY")
if not tavily_key:
    print("[WARN] TAVILY_API_KEY not found. Tavily search will be disabled.")
    tavily_search = None
else:
    tavily_search = TavilySearchResults(k=3)

def fetch_dynamic_resources(principle: str):
    """
    Try fetching top 2–3 relevant resource links based on the principle.
    Falls back to static RESOURCE_LINKS if search fails.
    """
    try:
        # Build a query tailored to principle
        query = f"{principle} best practices site:docs.python.org OR site:realpython.com"
        results = tavily_search.run(query)
        # LangChain's tool returns a list of dicts with 'title' and 'link'
        if isinstance(results, list) and results:
            return [(res['title'], res['link']) for res in results[:2]]
    except Exception as e:
        print(f"[WARN] Dynamic resource fetch failed: {e}")
    
    # Fallback to static list if search fails or no results
    if not tavily_search:
        return RESOURCE_LINKS.get(principle, [])



def detect_principle(comment: str, code_snippet: str) -> str:
    text = f"{comment} {code_snippet}".lower()
    for principle, keywords in PRINCIPLE_KEYWORDS:
        if any(k in text for k in keywords):
            return principle
    return "Readability & Naming"  # default


def load_input(path: str) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Input JSON root must be an object.")
    if "code_snippet" not in data or "review_comments" not in data:
        raise ValueError("Input JSON must contain 'code_snippet' and 'review_comments'.")
    if not isinstance(data["review_comments"], list):
        raise ValueError("'review_comments' must be a list of strings.")
    return data


def build_llm(temperature: float):
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY environment variable not set.")
    # ChatGoogleGenerativeAI wraps Gemini chat model
    return ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=temperature, convert_system_message_to_human=True)


def generate_section_offline(comment: str, code_snippet: str) -> str:
    """Deterministic placeholder (for --offline)."""
    safe_example = "# Example adaptation based on comment\n" + "\n".join(code_snippet.splitlines()[:4])
    return (
        f"* **Positive Rephrasing:** This is a helpful observation—we can refine this area for better clarity or efficiency.\n"
        f"* **The 'Why':** Addressing this will improve code readability and maintainability.\n"
        f"* **Suggested Improvement:**\n```python\n{safe_example}\n```\n"
    )


def generate_section_live(llm, comment: str, code_snippet: str) -> str:
    severity = detect_severity(comment)
    principle = detect_principle(comment, code_snippet)
    resources = fetch_dynamic_resources(principle)

    resource_text = ""
    if resources:
        resource_text = "\n* **Further Reading:**\n" + "\n".join(f"  - [{title}]({url})" for title, url in resources)

    user_prompt = (
        f"Code snippet:\n```python\n{code_snippet}\n```\n\n"
        f"Original review comment: {comment}\n\n"
        f"Severity: {severity}\nPrinciple: {principle}\n\n"
        f"{SECTION_INSTRUCTIONS}\n"
        f"At the end, append these resource links if relevant:\n{resource_text}\n"
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ]
    resp = llm.invoke(messages)
    return resp.content.strip()


from collections import Counter

def generate_report(code_snippet: str, comments: List[str], offline: bool, temperature: float) -> str:
    sections = []
    if not comments:
        return "No review comments provided."

    llm = None
    if not offline:
        llm = build_llm(temperature)

    detected_principles = []

    for comment in comments:
        principle = detect_principle(comment, code_snippet)
        detected_principles.append(principle)
        header = f"### Analysis of Comment: \"{comment}\""
        body = generate_section_offline(comment, code_snippet) if offline else generate_section_live(llm, comment, code_snippet)
        sections.append(f"{header}\n{body}")

    principle_counts = Counter(detected_principles)
    common_principles = ", ".join(f"{p} ({count})" for p, count in principle_counts.items())

    if offline:
        summary = (
            f"Across all comments, the main focus areas were: {common_principles}. "
            "These adjustments will make your code cleaner, faster, and more maintainable. "
            "Keep refining your skills—you’re clearly building a strong foundation!"
        )
    else:
        summary_user_prompt = (
            f"Code snippet:\n```python\n{code_snippet}\n```\n\n"
            f"Common principles detected in feedback: {common_principles}\n"
            f"Collected comments:\n" + "\n".join(f"- {c}" for c in comments) + "\n\n" + SUMMARY_PROMPT
        )
        summary = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=summary_user_prompt)]).content.strip()

    return "\n\n".join(sections) + "\n\n---\n" + summary + "\n"


def main():
    parser = argparse.ArgumentParser(description="Empathetic Code Reviewer (Gemini)")
    parser.add_argument("--input", required=True, help="Path to input JSON file")
    parser.add_argument("--output", required=True, help="Path to output Markdown report")
    parser.add_argument("--offline", action="store_true", help="Run without calling the LLM (deterministic placeholder output)")
    parser.add_argument("--temperature", type=float, default=0.4, help="LLM temperature (default 0.4)")
    args = parser.parse_args()

    data = load_input(args.input)
    code_snippet: str = data["code_snippet"]
    comments: List[str] = data["review_comments"]

    report = generate_report(code_snippet, comments, offline=args.offline, temperature=args.temperature)

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"Markdown review report written to {args.output}")
    if args.offline:
        print("(Offline mode used – placeholder content generated.)")


if __name__ == "__main__":  
    main()
