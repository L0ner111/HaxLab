import cv2
import numpy as np
from src.recognition.ocr import clean


def identify(lines, directory, player=''):
    """Match name/title on a loading card, not the first champion in screen order."""
    player = player.strip().casefold()
    owners, candidates = [], []
    for x,y,text,p in lines:
        if p < .87:
            continue
        if player and text.strip().casefold()==player:
            owners.append((x,y))
            continue
        key = clean(text)
        matches = {cid for cid,terms in directory.items() for term in terms
                   if term and (key==term or (len(term)>=2 and key.endswith(term)))}
        if len(matches)==1:
            candidates.append((x,y,matches.pop()))
    auto = None
    if len(owners)==1:
        px,py = owners[0]
        nearby = {cid for x,y,cid in candidates if abs(px-x)<.065 and abs(py-y)<.13}
        if len(nearby)==1:
            auto = nearby.pop()
    return list(dict.fromkeys(cid for _,_,cid in candidates)),auto


def recognize_title(engine, title, directory):
    if engine.model is None:
        from prepare_ocr import model
        engine.model = model
    result = next(iter(engine.model.predict(title)))
    name = clean(''.join(t for t,p in zip(result['rec_texts'],result['rec_scores']) if p>=.83))
    matches = [cid for cid,terms in directory.items() if any(
        term and (term==name or (len(term)>=2 and term in name)) for term in terms)]
    if len(matches)==1:
        return matches,matches[0]
    return [], None


def recognize_loading(engine,frame,directory,player):
    if engine.model is None:
        from prepare_ocr import model
        engine.model = model
    if not player:
        title = highlighted_title(frame)
        if title is not None:
            ids, selected = recognize_title(engine, title, directory)
            if selected:
                return ids, selected
    h,w = frame.shape[:2]
    result = next(iter(engine.model.predict(frame,text_det_limit_side_len=2304,text_det_limit_type='max')))
    lines = [((l+r)/(2*w),(t+b)/(2*h),text,p) for (l,t,r,b),text,p in
             zip(result['rec_boxes'],result['rec_texts'],result['rec_scores'])]
    return identify(lines,directory,player)


def highlighted_title(frame):
    """Only examine the ten nickname bands on the calibrated 16:9 loading layout."""
    h,w = frame.shape[:2]
    if abs(w/h-16/9)>.04:
        return None
    image = cv2.resize(frame,(2559,1440))
    candidates = []
    for row in (233,478):
        for col in (171,310,449,587,726):
            x,y = round(col*2559/900),round(row*1440/506)
            band = image[y-11:y+11,x-120:x+120]
            mask = cv2.inRange(band,(0,141,186),(109,255,255))
            if np.count_nonzero(mask)>75 and np.count_nonzero(mask[:,85:155])>25:
                candidates.append((x,y))
    if len(candidates)!=1:
        return None
    x,y = candidates[0]
    return cv2.resize(image[y-122:y-85,x-165:x+165],None,fx=3,fy=3)
