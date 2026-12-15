from firstpr.ingestion.github_client import run_query

data = run_query("query { viewer { login } rateLimit { cost remaining resetAt } }")
print(data)