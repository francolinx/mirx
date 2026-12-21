"""Practice Office checker header token, defined once for the server and the eval suite.

Kept in its own module with no third-party imports so `mirx.evals.suite` can import it without
the optional `server` extra (fastapi/uvicorn).
"""

CHECKER_TOKEN = "practice-office-checker"
