import csv
import json
from pathlib import Path
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.metrics.pairwise import cosine_similarity
from evaluate_text import dataset, split, pipeline

class IntentModel:
    def __init__(self):
        rows = dataset()
        train,_ = split(rows)
        rows = [rows[i] for i in train]
        report=Path(__file__).parent/'evidencias/evaluacion_texto_final_interna.json'
        selected=json.loads(report.read_text(encoding='utf-8'))['modelo_elegido']
        self.name=selected
        self.model = pipeline(selected)
        self.model.fit([r['texto'] for r in rows], [r['intencion'] for r in rows])
        self.examples = self.model['tfidf'].transform([r['texto'] for r in rows])

    def classify(self, text):
        vector = self.model['tfidf'].transform([text])
        score = float(cosine_similarity(vector, self.examples).max())
        # Similitud es una heurística de rechazo, NO probabilidad calibrada ni detector OOD validado.
        if score < .18:
            return 'desconocido', score
        return str(self.model.predict([text])[0]), score
