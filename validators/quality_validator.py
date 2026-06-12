from typing import Tuple, List


class QualityValidator:
    """Verifie que le dataset est bon"""
    
    def __init__(self):
        self.rules = {
            'min_documents': 1,
            'min_quality_score': 0.0,
            'min_avg_length': 1
        }
    
    def validate(self, documents: List) -> Tuple[bool, List[str]]:
        errors = []
        
        if len(documents) < self.rules['min_documents']:
            errors.append(f"Trop peu de documents: {len(documents)} < {self.rules['min_documents']}")
        
        if documents:
            avg_quality = sum(d.quality_score for d in documents) / len(documents)
            if avg_quality < self.rules['min_quality_score']:
                errors.append(f"Qualite trop faible: {avg_quality:.2f}")
        
        if documents:
            avg_length = sum(d.word_count for d in documents) / len(documents)
            if avg_length < self.rules['min_avg_length']:
                errors.append(f"Textes trop courts: {avg_length:.0f} mots en moyenne")
        
        is_valid = len(errors) == 0
        return is_valid, errors