"""Carga la cabeza entrenada del avance 2 sobre EfficientNet B0 ImageNet."""
import io
import threading
from pathlib import Path
from PIL import Image, ImageOps

class VisionModel:
    def __init__(self):
        self.model = None
        self.lock = threading.Lock()

    def load(self):
        if self.model is not None:
            return
        import torch
        from torchvision import models, transforms
        path = Path(__file__).parent / 'models/capa_entrenada.pt'
        checkpoint = torch.load(path, map_location='cpu', weights_only=True)
        self.classes = checkpoint['clases']
        model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
        model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(self.classes))
        model.classifier.load_state_dict(checkpoint['classifier'])
        self.model = model.eval()
        self.transform = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize([.485,.456,.406],[.229,.224,.225])])

    def predict(self, data):
        import torch
        if len(data) > 5 * 1024 * 1024:
            raise ValueError('La imagen supera 5 MB.')
        with Image.open(io.BytesIO(data)) as original:
            if original.width * original.height > 20_000_000:
                raise ValueError('La imagen supera 20 millones de píxeles.')
            image = ImageOps.exif_transpose(original).convert('RGB')
            image = ImageOps.pad(image, (224,224), method=Image.Resampling.BILINEAR, color='white')
        with self.lock:
            self.load()
            with torch.inference_mode():
                scores = self.model(self.transform(image).unsqueeze(0)).softmax(1)[0].tolist()
        index = max(range(len(scores)), key=scores.__getitem__)
        return {'categoria': self.classes[index], 'puntuacion': scores[index],
                'puntuaciones': dict(zip(self.classes,scores)), 'modelo': 'EfficientNet-B0 avance 2',
                'advertencia': 'Clasificación experimental entre tres categorías; no identifica de forma fiable objetos fuera de ellas. La puntuación no es certeza.',
                'requiere_confirmacion': True}
