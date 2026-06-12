import requests
import hashlib
from datetime import datetime
from typing import List

from .base import BaseSourceConnector, DataSourceConfig, RawDocument


class NewsAPIConnector(BaseSourceConnector):
    """Connecteur pour NewsAPI - actualites en temps reel"""
    
    BASE_URL = "https://newsapi.org/v2/everything"
    
    def __init__(self, config: DataSourceConfig):
        super().__init__(config)
        self.api_key = config.api_key
    
    def connect(self) -> bool:
        """Teste la connexion avec un appel simple"""
        if not self.api_key:
            print("   ! Cle API manquante")
            return False
        
        try:
            params = {
                'q': 'test',
                'pageSize': 1,
                'apiKey': self.api_key
            }
            response = requests.get(self.BASE_URL, params=params, timeout=10)
            data = response.json()
            
            if data.get('status') == 'ok':
                return True
            else:
                print(f"   ! Erreur API: {data.get('message', 'Inconnue')}")
                return False
                
        except Exception as e:
            print(f"   ! Erreur connexion: {e}")
            return False
    
    def fetch(self, keywords: List[str]) -> List[RawDocument]:
        """Recupere les actualites selon les mots-cles"""
        documents = []
        
        query = " OR ".join(keywords)
        
        params = {
            'q': query,
            'language': 'fr',
            'pageSize': 50,
            'sortBy': 'relevancy',
            'apiKey': self.api_key
        }
        
        try:
            print(f"   Recherche: '{query}'")
            response = requests.get(self.BASE_URL, params=params, timeout=30)
            data = response.json()
            
            if data.get('status') != 'ok':
                print(f"   ! Erreur: {data.get('message', 'Inconnue')}")
                return documents
            
            articles = data.get('articles', [])
            print(f"   Articles trouves: {len(articles)}")
            
            for article in articles:
                content_parts = [
                    article.get('title', ''),
                    article.get('description', ''),
                    article.get('content', '')
                ]
                text = " ".join(p for p in content_parts if p)
                
                if len(text) < 50:
                    continue
                
                doc_id = hashlib.md5(article.get('url', '').encode()).hexdigest()[:12]
                
                documents.append(RawDocument(
                    id=f"news_{doc_id}",
                    source="newsapi",
                    content=text,
                    metadata={
                        'url': article.get('url'),
                        'title': article.get('title'),
                        'author': article.get('author'),
                        'published_at': article.get('publishedAt'),
                        'source_name': article.get('source', {}).get('name'),
                        'word_count': len(text.split())
                    }
                ))
            
        except Exception as e:
            print(f"   ! Erreur requete: {e}")
        
        return documents