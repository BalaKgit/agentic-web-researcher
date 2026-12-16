"""Agentic web researcher — multi-stage pipeline for cited intelligence briefs."""

__version__ = "0.1.0"

from agentic_web_researcher.models import CompanyBrief, IntelligenceReport
from agentic_web_researcher.pipeline import ResearchPipeline

__all__ = [
    "CompanyBrief",
    "IntelligenceReport",
    "ResearchPipeline",
    "__version__",
]