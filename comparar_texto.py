"""Comparación reproducible sobre los datos del avance 2, sin inventar muestras."""
import csv
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


def comparar(archivo, salida):
    with Path(archivo).open(encoding='utf-8-sig') as f:
        filas = list(csv.DictReader(f))
    print('Columnas:', list(filas[0]))
    textos = [r['texto'] for r in filas]
    etiquetas = [r['intencion'] for r in filas]
    resultados = {}
    # El vectorizador se ajusta dentro de cada fold para evitar fuga de datos.
    particiones = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    for nombre, modelo in [('Naive Bayes', MultinomialNB()), ('SVM lineal', LinearSVC(random_state=42))]:
        pipeline = Pipeline([('tfidf', TfidfVectorizer(strip_accents='unicode', ngram_range=(1, 2))), ('modelo', modelo)])
        scores = cross_validate(pipeline, textos, etiquetas, cv=particiones,
                                scoring=['accuracy', 'precision_macro', 'recall_macro', 'f1_macro'])
        resultados[nombre] = {k: {'media': float(v.mean()), 'desviacion': float(v.std()), 'folds': v.tolist()}
                               for k, v in scores.items() if k.startswith('test_')}
    informe = {'muestras': len(filas), 'metodo': 'Validación cruzada estratificada de 5 folds, semilla 42',
               'limitacion': 'Frases académicas pequeñas del avance 2; no representan clientes reales. No es una evaluación externa nueva.',
               'resultados': resultados}
    destino = Path(salida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('datos'); p.add_argument('--salida', default='evidencias/comparacion_inicial.json')
    a = p.parse_args()
    comparar(a.datos, a.salida)
