"""Preprocesamiento español reproducible, sin descargas de corpus."""
import re
import unicodedata
from nltk.stem.snowball import SpanishStemmer

# Lista académica explícita; se conservan no, nunca y sin.
STOPWORDS = set('el la los las un una unos unas de del al a en y o que es por para con me mi mis tu sus su se lo le les este esta esto eso hay como'.split())
STEMMER = SpanishStemmer()

def preprocess(text):
    normalized = ''.join(c for c in unicodedata.normalize('NFD',text.lower()) if unicodedata.category(c) != 'Mn')
    tokens = re.findall(r'[a-z0-9]+', normalized)
    return ' '.join(STEMMER.stem(t) for t in tokens if t not in STOPWORDS)
