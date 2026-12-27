"""DocuCraft AI - AI-powered README generator for codebases."""

__version__ = "0.1.0"
__author__ = "Mohamed Amine ELBOUHALI"
__email__ = "mohamed.amine.elbouhali@emsi.ma"
__license__ = "MIT"

from docucraft.analyzer import AnalysisResult, analyze_codebase
from docucraft.config import Settings, settings
from docucraft.generator import generate_readme
from docucraft.llm import LLMProvider, get_provider
from docucraft.scanner import ScanResult, scan_codebase

__all__ = [
    "AnalysisResult",
    "LLMProvider",
    "ScanResult",
    "Settings",
    "analyze_codebase",
    "generate_readme",
    "get_provider",
    "scan_codebase",
    "settings",
]
