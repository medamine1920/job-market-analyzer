from src.database import create_tables
from src.pipeline import JobPipeline

create_tables()
p = JobPipeline(use_mock=False)

queries = [
    'machine learning engineer',
    'data scientist',
    'AI engineer',
    'NLP engineer',
    'MLOps engineer',
]

total_new = 0
for q in queries:
    result = p.run(q, '')
    total_new += result['inserted']
    print(f"{q} -> {result['inserted']} new, {result['skills_extracted']} skills")

print(f"\nTotal new real jobs: {total_new}")