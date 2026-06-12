import requests
import hashlib
import time
import re
from bs4 import BeautifulSoup
from typing import List

from .base import BaseSourceConnector, DataSourceConfig, RawDocument


class WebScraperConnector(BaseSourceConnector):
    """Scraper web ameliore pour Wikipedie et sites standards"""
    
    def connect(self) -> bool:
        try:
            response = requests.head(
                self.config.url, 
                timeout=10,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            )
            return response.status_code == 200
        except Exception as e:
            print(f"   Erreur connexion: {e}")
            return False
    
    def fetch(self, keywords: List[str]) -> List[RawDocument]:
        import os
        import json
        from datetime import datetime
        
        # 1. Vérification et chargement du cache local
        os.makedirs("data/cache", exist_ok=True)
        cache_key = hashlib.md5((self.config.url + "_" + ",".join(keywords)).encode()).hexdigest()
        cache_file = f"data/cache/scraper_{cache_key}.json"
        
        if os.path.exists(cache_file):
            try:
                print(f"   [Cache] Chargement des données scrapées depuis le cache local...")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)
                documents = []
                for doc in cached_data:
                    documents.append(RawDocument(
                        id=doc['id'],
                        source=doc['source'],
                        content=doc['content'],
                        metadata=doc.get('metadata', {}),
                        collected_at=datetime.fromisoformat(doc['collected_at']) if 'collected_at' in doc else datetime.now()
                    ))
                return documents
            except Exception as e:
                print(f"   ! Erreur chargement cache: {e}, reprise du scraping...")
        
        # 2. Exécution du Scraping classique si pas de cache
        documents = []
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'fr-FR,fr;q=0.9'
        }
        
        try:
            response = requests.get(
                self.config.url, 
                headers=headers, 
                timeout=30,
                allow_redirects=True
            )
            response.raise_for_status()
        except Exception as e:
            print(f"   Erreur requete: {e}")
            return documents
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        content_div = soup.find('div', {'id': 'mw-content-text'})
        if content_div:
            paragraphs = content_div.find_all('p', recursive=True)
        else:
            paragraphs = soup.find_all('p')
        
        print(f"   Paragraphes trouves: {len(paragraphs)}")
        
        for i, element in enumerate(paragraphs):
            text = element.get_text(strip=True)
            
            if len(text) < 50:
                continue
            
            if any(bad in text.lower() for bad in ['modifier le code', 'voir aussi', 'references', 'article connexe']):
                continue
            
            if self._is_relevant(text, keywords):
                doc_id = hashlib.md5(text.encode()).hexdigest()[:12]
                
                documents.append(RawDocument(
                    id=f"{self.config.identifier}_{doc_id}",
                    source=self.config.identifier,
                    content=text,
                    metadata={
                        'url': self.config.url,
                        'word_count': len(text.split()),
                        'paragraph_index': i
                    }
                ))
                
                if len(documents) >= 50:
                    break
        
        # 3. Sauvegarde dans le cache local
        if documents:
            try:
                cache_docs = []
                for doc in documents:
                    cache_docs.append({
                        'id': doc.id,
                        'source': doc.source,
                        'content': doc.content,
                        'metadata': doc.metadata,
                        'collected_at': doc.collected_at.isoformat()
                    })
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache_docs, f, ensure_ascii=False, indent=2)
                print(f"   [Cache] {len(documents)} documents scrapés sauvegardés dans le cache local.")
            except Exception as e:
                print(f"   ! Erreur écriture cache: {e}")
                
        return documents
    
    def _is_relevant(self, text: str, keywords: List[str]) -> bool:
        """Verifie si le texte contient au moins un mot-cle"""
        text_lower = text.lower()
        # Accepte le texte s'il contient AU MOINS un mot-cle
        return any(kw.lower() in text_lower for kw in keywords)