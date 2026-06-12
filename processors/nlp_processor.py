import spacy
from typing import Dict, List
from dataclasses import dataclass, field


@dataclass
class ProcessedDocument:
    """Document apres traitement"""
    id: str
    original_id: str
    cleaned_text: str
    entities: List[Dict] = field(default_factory=list)
    word_count: int = 0
    quality_score: float = 0.0


class NLPProcessor:
    """Traite le texte avec spaCy"""
    
    # Dictionnaire de classe servant de cache global pour les modèles spaCy
    _models = {}
    
    def __init__(self, language: str = "fr"):
        self.language = language
        model_name = "fr_core_news_sm" if language == "fr" else "en_core_web_sm"
        
        # Charger le modèle uniquement s'il n'est pas déjà dans le cache global
        if model_name not in NLPProcessor._models:
            print(f"   [NLP] Chargement du modèle spaCy '{model_name}' (première fois)...")
            NLPProcessor._models[model_name] = spacy.load(model_name)
        else:
            print(f"   [NLP] Utilisation du modèle spaCy '{model_name}' en cache local...")
            
        self.nlp = NLPProcessor._models[model_name]
    
    def process(self, raw_doc) -> ProcessedDocument:
        cleaned = self._clean_text(raw_doc.content)
        doc = self.nlp(cleaned)
        
        entities = [
            {"text": ent.text, "label": ent.label_}
            for ent in doc.ents
        ]
        
        quality = self._calculate_quality(cleaned, entities)
        
        return ProcessedDocument(
            id=f"proc_{raw_doc.id}",
            original_id=raw_doc.id,
            cleaned_text=cleaned,
            entities=entities,
            word_count=len(cleaned.split()),
            quality_score=quality
        )
    
    def _clean_text(self, text: str) -> str:
        import re
        text = re.sub(r'http\S+', '', text)
        text = re.sub(r'\S+@\S+', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()
    
    def _calculate_quality(self, text: str, entities: List) -> float:
        if len(text.split()) < 20:
            return 0.1
        if len(text.split()) > 500:
            length_score = 1.0
        else:
            length_score = len(text.split()) / 500
        
        entity_score = min(len(entities) / 5, 1.0)
        
        return (length_score * 0.6 + entity_score * 0.4)