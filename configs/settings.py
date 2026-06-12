from dataclasses import dataclass, field
from typing import List


@dataclass
class PipelineConfig:
    theme: str
    keywords: List[str]
    sources: List[dict] = field(default_factory=list)
    language: str = "fr"
    min_quality: float = 0.15
    output_format: str = "json"


SANTE_CONFIG = PipelineConfig(
    theme="sante",
    keywords=["vaccin", "immunite", "virus", "maladie", "traitement"],
    sources=[
        {
            "type": "web",
            "identifier": "wiki_vaccin",
            "url": "https://fr.wikipedia.org/wiki/Vaccin"
        },
        {
            "type": "api_news",
            "identifier": "newsapi_sante",
            "api_key": "f67e60cd399d42c3b331f9c7618f0e5f",
            "url": "https://newsapi.org/v2/everything"
        }
    ]
)