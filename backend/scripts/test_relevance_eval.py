import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.services.evidence_relevance import EpistemicRelevanceEvaluator

test_articles = [
    {
        "title": "Tejashwi Yadav demands special package for Bihar flood victims , alleges Centre discrimination | India News",
        "url": "https://timesofindia.indiatimes.com/india/tejashwi-yadav/articleshow/134125432.cms",
        "domain": "timesofindia.indiatimes.com"
    },
    {
        "title": "Formulated 10 - year master plan to save wildlife : Delhi Environment Minister outlines blueprint for ecological conservation",
        "url": "https://aninews.in/news/national/formulated-10-year-master-plan/20260820121002/",
        "domain": "aninews.in"
    },
    {
        "title": "Ganga rises above highest flood mark in Patna ; several low - lying areas face inundation risk",
        "url": "https://timesofindia.indiatimes.com/india/ganga-rises-patna/articleshow/133789994.cms",
        "domain": "timesofindia.indiatimes.com"
    },
    {
        "title": "Bihar CM Choudhary in Delhi for key meetings with HM Shah , Jal Shakti Minister Patil",
        "url": "https://www.prokerala.com/news/articles/a1806687.html",
        "domain": "prokerala.com"
    },
    {
        "title": "Schools Closed In Uttarakhand & Bihar ; Heavy Rain Hits Madhya Pradesh",
        "url": "https://divyamarathi.bhaskar.com/national/news/uttarakhand-bihar-schools-closed/138904883.html",
        "domain": "divyamarathi.bhaskar.com"
    },
    {
        "title": "Yamuna water level rises above danger mark in Delhi following heavy rain",
        "url": "https://hindustantimes.com/delhi/yamuna-rises/articleshow/123.cms",
        "domain": "hindustantimes.com"
    },
    {
        "title": "Around 35 , 000 people clean 70 Yamuna ghats in Delhi ; Amit Shah to launch projects",
        "url": "https://aninews.in/1.html",
        "domain": "aninews.in"
    },
    {
        "title": "Around 35 , 000 people clean 70 Yamuna ghats in Delhi ; Amit Shah to launch projects",
        "url": "https://news.webindia123.com/2.html",
        "domain": "news.webindia123.com"
    }
]

res = EpistemicRelevanceEvaluator.evaluate_article_batch(test_articles, target_location="Delhi", target_river_or_system="Yamuna")
for a in res:
    status = a["relevance_status"]
    admitted = a["admitted_to_claims"]
    dup = a["is_syndicated_duplicate"]
    title = a["title"][:50]
    reason = a["relevance_reason"]
    print(f"[{status}] (Admitted={admitted}, Dup={dup}) {title}... -> {reason}")
