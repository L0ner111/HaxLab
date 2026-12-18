from src.recognition.ocr import locate, AugmentRecognizer
from PIL import Image,ImageFont,ImageDraw
import numpy as np
import time, os, pytest

catalog = {a:('测试样本'+b,'测试') for a,b in zip('ABC','甲乙丙')}


def test_order():
    lines = [(.73,.4,'测试样本甲',.95),(.27,.4,'测试样本丙',.99),(.5,.4,'测试样本乙',.5)]
    a,b,c = locate(lines,catalog)
    assert a.aid=='C' and b is None and c.aid=='A'
    assert not any(locate([],catalog))


@pytest.mark.skipif(not os.getenv('RUN_OCR'),reason='需要预下载模型')
def test_offline():
    engine = AugmentRecognizer()
    for w in (1600,1920,1280):
        h = w*9//16
        im = Image.new('RGB',(w,h),'#0c1224')
        draw = ImageDraw.Draw(im)
        font = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',w//44)
        for i,(text,_) in enumerate(catalog.values()):
            x = w*(i+1)//4
            draw.rectangle((x-w//10,h//4,x+w//10,h*3//4),fill='#1d2843',outline='#a3854c',width=2)
            draw.text((x,h*.42),text,fill='#fff4da',font=font,anchor='mm')
        if w==1600 and os.getenv('MAKE_SAMPLE'):
            im.save('assets/sample.png')
        frame = np.array(im)[:,:,::-1].copy()
        start = time.perf_counter()
        hits = engine.recognize(frame,catalog)
        print(w,time.perf_counter()-start,hits)
        assert [r.aid if r else None for r in hits]==list('ABC')
