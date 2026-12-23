from typing import Any

PROFILE: dict[str, Any] = {
    "hq_country": "US",
    "markets_served": ["US"],
    "founded_year": 2024,
    "one_liner": "Sells anvils online",
    "problem": "Anvils are hard to find",
    "customer": "B2B, blacksmiths",
    "vertical": "retail_ecommerce",
    "business_model": "Transactional",
    "pricing": None,
    "distribution": "SEO",
    "enabler": None,
    "incubator": "YC F26",
    "funding_stage": "seed",
    "total_raised": 1_000_000,
    "total_raised_currency": "USD",
    "last_funded_at": "2026-05-01",
    "revenue_stage": "unknown",
}

IDEA: dict[str, Any] = {
    "title": "Anvil rental for French blacksmiths",
    "pitch": "Rents anvils by the week",
    "what_changed": "Rental instead of sale",
    "problem": "Anvils are expensive",
    "customer": "Independent blacksmiths",
    "business_model": "Rental, 50 euros a week",
    "distribution": "Trade fairs",
    "enabler": "New craft subsidies",
}

REPORT: dict[str, Any] = {
    "competition": {
        "rating": "weak",
        "summary": "One small company",
        "companies": [
            {"name": "Rival", "description": "Rents anvils", "stage": "Seed", "pages": [1]}
        ],
    },
    "blockers": [{"text": "Anvils are regulated", "pages": [2]}],
    "enablers": [],
    "market": {
        "estimate": "€1–5M a year",
        "reasoning": [{"text": "Assuming 1,000 blacksmiths", "pages": []}],
    },
    "risks": [{"text": "Rival may lower its prices", "pages": [1]}],
    "verdict": "uncertain",
    "confidence": "medium",
    "rationale": "The market is small but open.",
}
