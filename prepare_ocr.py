from pathlib import Path
import os
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK']='True'
os.environ['PADDLE_PDX_MODEL_SOURCE']='BOS'
from paddleocr import PaddleOCR

models = Path(__file__).resolve().parent / 'models'
options = {}
for task, suffix in [('text_detection','det'), ('text_recognition','rec')]:
    name = 'PP-OCRv5_mobile_' + suffix
    options[task+'_model_name'] = name
    if (models/name).is_dir():
        options[task+'_model_dir'] = str(models/name)
model = PaddleOCR(**options, use_doc_orientation_classify=False, use_doc_unwarping=False,
                  use_textline_orientation=False, device='cpu', enable_mkldnn=True, cpu_threads=4)
