import json
import pandas as pd
from datetime import datetime
from typing import List

from connectors.web_scraper import WebScraperConnector
from connectors.news_api_connector import NewsAPIConnector
from connectors.mock_connector import MockConnector
from processors.nlp_processor import NLPProcessor
from validators.quality_validator import QualityValidator
from enrichers.llm_enricher import LLMEnricher


class DatasetPipeline:
    def __init__(self, config, ai_provider: str = "none", ai_key: str = None, ai_model: str = None, max_enrich_docs: int = 10):
        self.config = config
        self.processor = NLPProcessor(language=config.language)
        self.validator = QualityValidator()
        self.ai_provider = ai_provider or "none"
        self.ai_key = ai_key
        self.ai_model = ai_model
        self.max_enrich_docs = max_enrich_docs
        self.enricher = None
        
        if self.ai_provider.lower() != "none":
            try:
                self.enricher = LLMEnricher(provider=self.ai_provider, api_key=self.ai_key, model=self.ai_model)
                print(f"   [V] Enrichisseur IA ({self.ai_provider}) initialisé")
            except Exception as e:
                print(f"   ! Impossible d'initialiser l'enrichisseur IA ({self.ai_provider}): {e}")
    
    def run(self, status_callback=None):
        print(f"\n{'='*50}")
        print(f"DEMARRAGE DU PIPELINE : {self.config.theme.upper()}")
        print(f"{'='*50}")
        
        # ETAPE 1 : Collecte
        msg_collecte = "\n[1/5] Collecte des donnees..."
        print(msg_collecte)
        if status_callback:
            status_callback(msg_collecte)
            
        raw_docs = self._collect_data()
        print(f"   -> {len(raw_docs)} documents bruts trouves")
        
        if len(raw_docs) < 5:
            print(f"\n   ! Seulement {len(raw_docs)} documents web")
            print("   ! Ajout des donnees de test...")
            mock = MockConnector(config=None)
            mock_docs = mock.fetch(self.config.keywords)
            raw_docs.extend(mock_docs)
            print(f"   -> Total: {len(raw_docs)} documents")
        
        # ETAPE 2 : Traitement NLP
        msg_nlp = "\n[2/5] Traitement NLP..."
        print(msg_nlp)
        if status_callback:
            status_callback(msg_nlp)
            
        processed_docs = self._process_documents(raw_docs)
        print(f"   -> {len(processed_docs)} documents traites")
        
        # ETAPE 3 : Validation
        msg_val = "\n[3/5] Validation qualite..."
        print(msg_val)
        if status_callback:
            status_callback(msg_val)
            
        is_valid, errors = self.validator.validate(processed_docs)
        
        if not is_valid:
            print("   ! Problemes detectes :")
            for error in errors:
                print(f"      - {error}")
            print("   ! Baisse du seuil de qualite...")
            self.config.min_quality = 0.1
            processed_docs = self._process_documents(raw_docs)
            is_valid, errors = self.validator.validate(processed_docs)
            
            if not is_valid:
                return None
        
        print("   -> Dataset valide !")
        
        # ETAPE 4 : Enrichissement IA (NOUVEAU !)
        if self.enricher and len(processed_docs) > 0:
            # Trier les documents par score de qualité décroissant pour enrichir en priorité les meilleurs
            sorted_docs = sorted(processed_docs, key=lambda d: d.quality_score, reverse=True)
            
            # Diviser en documents à enrichir avec IA et documents à ignorer (enrichissement par défaut)
            to_enrich = sorted_docs[:self.max_enrich_docs]
            skipped = sorted_docs[self.max_enrich_docs:]
            
            msg = f"\n[4/5] Enrichissement IA ({self.ai_provider.upper()}) sur les {len(to_enrich)} meilleurs documents (sur {len(processed_docs)} au total)..."
            print(msg)
            if status_callback:
                status_callback(msg)
                
            # Convertit en dict pour l'enrichisseur
            records = []
            for doc in to_enrich:
                records.append({
                    "id": doc.id,
                    "text": doc.cleaned_text,
                    "word_count": doc.word_count,
                    "entities": doc.entities,
                    "quality_score": doc.quality_score,
                    "theme": self.config.theme
                })
            
            enriched_records = self.enricher.enrich_batch(records, self.config.theme, status_callback=status_callback)
            print(f"   -> {len(enriched_records)} documents enrichis par l'IA")
            
            # Ajouter les documents sautés avec des valeurs par défaut
            for doc in skipped:
                enriched_records.append({
                    "id": doc.id,
                    "text": doc.cleaned_text,
                    "word_count": doc.word_count,
                    "entities": doc.entities,
                    "quality_score": doc.quality_score,
                    "theme": self.config.theme,
                    "summary": "Non enrichi (limite de documents atteinte)",
                    "category": "Non catégorisé",
                    "sentiment": "Neutre",
                    "keywords": [],
                    "qa_pairs": []
                })
        else:
            msg = "\n[4/5] Enrichissement IA (SKIP - pas de moteur ou pas de documents)"
            print(msg)
            if status_callback:
                status_callback(msg)
            enriched_records = []
            for doc in processed_docs:
                enriched_records.append({
                    "id": doc.id,
                    "text": doc.cleaned_text,
                    "word_count": doc.word_count,
                    "entities": doc.entities,
                    "quality_score": doc.quality_score,
                    "theme": self.config.theme,
                    "summary": "",
                    "category": "Non catégorisé",
                    "sentiment": "Neutre",
                    "keywords": [],
                    "qa_pairs": []
                })
        
        # ETAPE 5 : Export
        print("\n[5/5] Export...")
        output_path = self._export(enriched_records)
        print(f"   -> Sauvegarde dans : {output_path}")
        
        print(f"\n{'='*50}")
        print("[SUCCESS] PIPELINE TERMINE AVEC SUCCES !")
        print(f"{'='*50}")
        
        return output_path
    
    def _collect_data(self) -> List:
        all_docs = []
        
        for source_config in self.config.sources:
            
            if source_config['type'] == 'web':
                connector = WebScraperConnector(
                    config=type('Config', (), {
                        'url': source_config['url'],
                        'identifier': source_config['identifier'],
                        'rate_limit': 1
                    })()
                )
                
                if connector.connect():
                    docs = connector.fetch(self.config.keywords)
                    all_docs.extend(docs)
                    print(f"   [V] {source_config['identifier']} : {len(docs)} docs")
                else:
                    print(f"   [X] {source_config['identifier']} : inaccessible")
            
            elif source_config['type'] == 'api_news':
                connector = NewsAPIConnector(
                    config=type('Config', (), {
                        'url': source_config.get('url', ''),
                        'identifier': source_config['identifier'],
                        'api_key': source_config.get('api_key', ''),
                        'rate_limit': 1
                    })()
                )
                
                if connector.connect():
                    docs = connector.fetch(self.config.keywords)
                    all_docs.extend(docs)
                    print(f"   [V] {source_config['identifier']} : {len(docs)} docs")
                else:
                    print(f"   [X] {source_config['identifier']} : connexion impossible")
        
        return all_docs
    
    def _process_documents(self, raw_docs: List) -> List:
        processed = []
        for doc in raw_docs:
            try:
                proc = self.processor.process(doc)
                if proc.quality_score >= self.config.min_quality:
                    processed.append(proc)
            except Exception as e:
                print(f"   ! Erreur sur {doc.id}: {e}")
        return processed
    
    def _export(self, documents: List) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"data/dataset_{self.config.theme}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(documents, f, ensure_ascii=False, indent=2)
        
        # CSV aplatit les structures imbriquées
        csv_records = []
        for doc in documents:
            csv_doc = {
                "id": doc.get("id"),
                "text": doc.get("text", "")[:500] + "...",  # Tronque pour CSV
                "word_count": doc.get("word_count"),
                "quality_score": doc.get("quality_score"),
                "theme": doc.get("theme"),
                "summary": doc.get("summary", ""),
                "category": doc.get("category", ""),
                "sentiment": doc.get("sentiment", ""),
                "keywords": ", ".join(doc.get("keywords", [])),
                "qa_count": len(doc.get("qa_pairs", []))
            }
            csv_records.append(csv_doc)
        
        csv_filename = filename.replace('.json', '.csv')
        df = pd.DataFrame(csv_records)
        df.to_csv(csv_filename, index=False, encoding='utf-8')
        
        # Stats
        categories = {}
        sentiments = {}
        for doc in documents:
            cat = doc.get("category", "Non catégorisé")
            categories[cat] = categories.get(cat, 0) + 1
            sent = doc.get("sentiment", "Neutre")
            sentiments[sent] = sentiments.get(sent, 0) + 1
        
        print(f"\n   [STATS] APERCU DU DATASET :")
        print(f"      - {len(documents)} documents")
        print(f"      - Qualite moyenne: {sum(d.get('quality_score',0) for d in documents)/len(documents):.2f}")
        print(f"      - Categories: {categories}")
        print(f"      - Sentiments: {sentiments}")
        
        return filename