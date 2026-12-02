"""Selecciona con validación cruzada de entrenamiento; prueba solo al final."""
import csv
import json
import platform
from pathlib import Path
import numpy as np
import sklearn
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.metrics import classification_report, confusion_matrix
from nlp import preprocess

ROOT=Path(__file__).parent

def dataset():
    rows=[]
    for name,source in [('datos_texto_avance2.csv','ejemplos_avance2'),('frases_adicionales.csv','ejemplos_academicos_redactados_para_final')]:
        with (ROOT/'data'/name).open(encoding='utf-8-sig') as f:
            rows.extend(dict(r,origen=source) for r in csv.DictReader(f))
    assert len(set(r['texto'].strip().lower() for r in rows))==len(rows), 'Frases exactamente duplicadas'
    return rows

def split(rows):
    indices=np.arange(len(rows))
    train,test=train_test_split(indices,test_size=.2,random_state=42,stratify=[r['intencion'] for r in rows])
    return train,test

def pipeline(name):
    model=MultinomialNB() if name=='Naive Bayes' else LinearSVC(random_state=42)
    return Pipeline([('tfidf',TfidfVectorizer(preprocessor=preprocess,ngram_range=(1,2))),('modelo',model)])

def evaluate():
    rows=dataset();train,test=split(rows)
    x=[rows[i]['texto'] for i in train];y=[rows[i]['intencion'] for i in train]
    cv=StratifiedKFold(5,shuffle=True,random_state=42)
    scores={}
    for name in ['Naive Bayes','SVM lineal']:
        values=cross_val_score(pipeline(name),x,y,cv=cv,scoring='f1_macro')
        scores[name]={'f1_macro_media':float(values.mean()),'desviacion':float(values.std()),'folds':values.tolist()}
    selected=max(scores,key=lambda k:scores[k]['f1_macro_media'])
    model=pipeline(selected).fit(x,y)
    xt=[rows[i]['texto'] for i in test];yt=[rows[i]['intencion'] for i in test]
    predictions=model.predict(xt)
    labels=sorted(set(yt))
    result={'muestras':len(rows),'entrenamiento':len(train),'prueba':len(test),'semilla':42,
        'seleccion':'F1 macro de validación cruzada de 5 folds solo en entrenamiento',
        'comparacion_cv':scores,'modelo_elegido':selected,
        'reporte_prueba':classification_report(yt,predictions,output_dict=True,zero_division=0),
        'orden_clases':labels,'matriz_confusion':confusion_matrix(yt,predictions,labels=labels).tolist(),
        'versiones':{'python':platform.python_version(),'sklearn':sklearn.__version__},
        'limitaciones':'200 frases académicas redactadas, no conversaciones de clientes. Posibles similitudes entre formulaciones. Holdout interno no equivale a validación externa ni mide el chatbot completo.'}
    target=ROOT/'evidencias';target.mkdir(exist_ok=True)
    (target/'evaluacion_texto_final_interna.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with (target/'particiones_texto.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['texto','intencion','origen','particion']);writer.writeheader()
        for i,r in enumerate(rows):writer.writerow(dict(r,particion='entrenamiento' if i in train else 'prueba'))
    with (target/'predicciones_texto_final.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f);writer.writerow(['texto','real','prediccion'])
        writer.writerows(zip(xt,yt,predictions))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':evaluate()
