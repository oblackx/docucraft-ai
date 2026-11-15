"""DocuCraft AI - AI-powered README generator for codebases."""

__version__ = "0.1.0"
__author__ = "Mohamed Amine ELBOUHALI"
__email__ = "mohamed.amine.elbouhali@emsi.ma"
__license__ = "MIT"

from docucraft.config import settings, Settings
from docucraft.scanner import scan_codebase, ScanResult
from docucraft.analyzer import analyze_codebase, AnalysisResult
from docucraft.generator import generate_readme
from docucraft.llm import get_provider, LLMProvider

__all__ = [
    "settings",
    "Settings",
    "scan_codebase",
    "ScanResult",
    "analyze_codebase",
    "AnalysisResult",
    "generate_readme",
    "get_provider",
    "LLMProvider",
]