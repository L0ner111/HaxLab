from dataclasses import dataclass
import re
import cv2
import numpy as np
from rapidfuzz import process, fuzz


@dataclass(frozen=True)
class Hit:
    position: int
    aid: str | None
    name: str
    rarity: str
    confidence: float
    tags: str = ''
    effect: str = ''
    quality: float = 0.


def clean(s):
    s = s.translate(str.maketrans('詠脈黃','咏脉黄'))
    return re.sub(r'[^\w]', '', s).lower()


def locate(lines, catalog):
    names = {i:clean(a[0]) for i,a in catalog.items()}
    hits = [None]*3
    candidates = []
    for x,y,text,prob in lines:
        matches = process.extract(clean(text),names,scorer=fuzz.ratio,limit=2)
        if not matches or matches[0][1]<84 or prob<.78:
            continue
        if len(matches)>1 and matches[0][1]-matches[1][1]<7:
            continue
        _,sim,aid = matches[0]
        candidates.append((x,y,aid,prob*sim/100))
    # Prefer a common title row; never shift a missing card into its neighbour.
    if not candidates:
        return hits
    rows = [[c for c in candidates if abs(c[1]-y)<.055] for _,y,_,_ in candidates]
    row = max(rows,key=lambda r:(len(set(c[2] for c in r)),sum(c[3] for c in r)))
    if len(row)==3 and len(set(c[2] for c in row))==3:
        row.sort()
        if min(row[1][0]-row[0][0],row[2][0]-row[1][0])>.10:
            return [Hit(i,a,*catalog[a],p) for i,(_,_,a,p) in enumerate(row)]
    for i in range(3):
        group = [(a,p) for x,y,a,p in row if (.39<=x<=.61 if i==1 else x<.39 if i==0 else x>.61)]
        if len(group)==1:
            a,p = group[0]
            if sum(c[2]==a for c in row)==1:
                hits[i] = Hit(i,a,*catalog[a],p)
    return hits


class AugmentRecognizer:
    model = None

    def recognize(self, frame, catalog):
        if self.model is None:
            from prepare_ocr import model
            self.model = model
        h,w = frame.shape[:2]
        # Search the title band only. Reject smaller tags and player names.
        band = frame[int(.36*h):int(.43*h),int(.13*w):int(.87*w),:3]
        roi = cv2.resize(band,(2600,140))
        result = next(iter(self.model.predict(roi,text_det_limit_side_len=2600,text_det_limit_type='max')))
        lines = []
        for box,text,p in zip(result['rec_boxes'],result['rec_texts'],result['rec_scores']):
            l,t,r,b = map(int,box)
            if (t+b)/2 < 105 and b-t >= 32 and len(clean(text))>=2 and p>=.78:
                lines.append(((l+r)/5200,(b+t)/280,text,float(p)))
        hits = title_slots(lines,catalog)
        if hits is not None:
            return details(self.model,frame,hits,lines)
        return self.general(frame,catalog)

    def general(self,frame,catalog):
        h,w = frame.shape[:2]
        roi = frame[int(.15*h):int(.79*h),:,:3]
        scale = min(1.5,1080/w)
        roi = cv2.resize(roi,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
        result = next(iter(self.model.predict(roi)))
        lines = []
        for box,text,p in zip(result['rec_polys'],result['rec_texts'],result['rec_scores']):
            x,y = np.mean(box,axis=0)
            lines.append((x/roi.shape[1],y/roi.shape[0],text,float(p)))
        return locate(lines,catalog)


def title_slots(lines,catalog):
    # Centres expressed relative to the cropped band. Keep missing slots empty.
    index = {clean(name):aid for aid,(name,_) in catalog.items()}
    for centres in ((.115,.372,.628,.885),(.25,.5,.75)):
        slots = [None]*len(centres)
        ys = []
        for x,y,text,p in lines:
            i = min(range(len(centres)),key=lambda j:abs(centres[j]-x))
            if abs(centres[i]-x)>.052:
                continue
            if slots[i] is not None:
                break
            ys.append(y)
            aid = index.get(clean(text))
            name,rarity = catalog[aid] if aid else (text.translate(str.maketrans('詠脈黃','咏脉黄')),'未入库')
            slots[i] = Hit(i,aid,name,rarity,p)
        else:
            if len(ys)>=len(centres)-1 and max(ys)-min(ys)<.10:
                return slots
    return None



def details(model,frame,hits,lines,compact=False):
    from dataclasses import replace
    h,w = frame.shape[:2]
    count = len(hits)
    gap = (.191 if count==4 else .185)*w
    y = int(h*(.36+.07*np.median([line[1] for line in lines])))
    unit = h/1152
    for i,hit in enumerate(hits):
        if not hit:
            continue
        x = round(w/2+(i-(count-1)/2)*gap)
        half = round(gap*.37)
        crop = frame[y+round(16*unit):y+round(250*unit),x-half:x+half,:3]
        if not crop.size:
            continue
        roi = cv2.resize(crop,(411,351) if compact else (822,702),interpolation=cv2.INTER_CUBIC)
        result = next(iter(model.predict(roi)))
        tags, body, scores = [], [], []
        for box,text,p in zip(result['rec_boxes'],result['rec_texts'],result['rec_scores']):
            l,t,r,b = map(int,box)
            if compact:
                l,t,r,b = (2*v for v in (l,t,r,b))
            if p < .65:
                continue
            if (t+b)/2 < 95:
                tags.extend(re.findall('伤害|速度|复原力|功能|综合|防御|生存|经济|攻击|法术',text))
            elif t>100:
                body.append((round((t+b)/80),l,text.strip()))
                scores.append(p)
        effect = ''.join(text for _,_,text in sorted(body))
        rarity = hit.rarity
        if not hit.aid:
            border = frame[max(0,y-round(264*unit)):y-round(254*unit),x-half:x+half,:3]
            if border.size:
                b,g,r = np.median(border,axis=(0,1)).astype(float)
                if r-b>20 and g>155:
                    rarity = '黄金'
                elif min(b,g,r)>175 and max(b,g,r)-min(b,g,r)<14:
                    rarity = '白银'
        hits[i] = replace(hit,rarity=rarity,tags=' · '.join(dict.fromkeys(tags)),
                          effect=effect,quality=float(np.mean(scores)) if scores else 0.)
    return hits
