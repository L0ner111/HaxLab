from src.recognition.loading import identify


def test_loading():
    directory = {'1':('安妮','黑暗之女'),'2':('派克','血港鬼影')}
    lines = [(.2,.3,'安妮',.99),(.4,.3,'源计划 派克',.99),(.4,.34,'我的名字',.99)]
    assert identify(lines,directory)==(['1','2'],None)
    assert identify(lines,directory,'我的名字')==(['1','2'],'2')
    assert identify(lines+[(.4,.28,'安妮',.99)],directory,'我的名字')[1] is None
    assert identify(lines,directory,'其他人')[1] is None


def test_loading_images():
    import os,pytest,cv2,json,numpy as np
    from pathlib import Path
    from src.recognition.loading import recognize_loading,clean
    from src.recognition.ocr import AugmentRecognizer
    files = sorted(Path('..').glob('加载界面*.png'))
    if not os.getenv('RUN_OCR') or len(files)!=3:
        pytest.skip('requires three local loading images')
    heroes=json.loads(Path('data/aramhex/heroes.json').read_bytes())
    directory={i:(clean(h['name']),clean(h['title'])) for i,h in heroes.items()}
    engine=AugmentRecognizer()
    for path,name in zip(files,['贾克斯','佛耶戈','卢锡安']):
        frame=cv2.imdecode(np.fromfile(path,np.uint8),1)
        _,cid=recognize_loading(engine,frame,directory,'')
        assert cid and heroes[cid]['name']==name
