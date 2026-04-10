import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from loguru import logger
from src.database import create_tables
from src.pipeline import JobPipeline
from src.analyzer import JobAnalyzer
from src.database import get_db

def main():
    logger.info("=== Job Market Analyzer — Quick Start ===")
    create_tables()
    pipeline = JobPipeline(use_mock=True)
    for query in ["Machine Learning Engineer", "AI Engineer", "NLP Engineer"]:
        for location in ["Remote", "New York"]:
            metrics = pipeline.run(query, location)
            logger.info(f"  {query}/{location}: {metrics['inserted']} new, {metrics['updated']} updated")
    with get_db() as db:
        analyzer = JobAnalyzer(db)
        overview = analyzer.get_overview()
        top_skills = analyzer.get_top_skills(top_n=10)
    print("\n" + "="*50)
    print(f"Total jobs: {overview['total_jobs']} | Skills: {overview['total_skills']} | Remote: {overview['remote_pct']}%")
    print("\nTOP SKILLS:")
    if not top_skills.empty:
        for _, row in top_skills.iterrows():
            bar = "█" * int(row['pct_of_jobs'] / 5)
            print(f"  {row['skill']:<20} {bar:<20} {row['pct_of_jobs']}%")
    print("\n✅ Done! Now run:")
    print("  uvicorn api.main:app --reload")
    print("  streamlit run app/dashboard.py")

if __name__ == "__main__":
    main()
